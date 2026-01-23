from sqlalchemy import text
from db import Session
from env import SCHEMA_NAME, FORTZA_JWT_SECRET
from cryptography.x509 import load_pem_x509_certificate, load_der_x509_certificate
from cryptography.hazmat.primitives import serialization
from jose import jwt
from datetime import datetime, timedelta, timezone
from services import subscriptionService
import sentry_sdk


def _get_org_connection(session, org_id: str):
    """Always compare using first 15 chars of org_id (works for both 15 & 18 char Salesforce IDs)."""
    oid15 = org_id.strip()[:15]
    select_sql = text(f"""
        SELECT org_id, app_user_id, cert_ui_name, cert_updated_at, cert_public_key_pem
        FROM {SCHEMA_NAME}.org_connections
        WHERE LEFT(org_id, 15) = :oid15
    """)
    result = session.execute(select_sql, {'oid15': oid15}).mappings().fetchone()
    return dict(result) if result else None


def _extract_public_key_pem_from_cert(cert_bytes: bytes) -> str:
    """Extract public key PEM from certificate bytes."""
    try:
        cert_obj = load_pem_x509_certificate(cert_bytes)
    except Exception:
        cert_obj = load_der_x509_certificate(cert_bytes)
    public_key = cert_obj.public_key()

    pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return pem.decode("utf-8")


def exchangeSalesforceJwt(assertion: str):
    """Exchange a Salesforce JWT for a Fortza JWT token."""
    session = Session()
    try:
        unverified = jwt.get_unverified_claims(assertion)
        org_id = unverified.get("Organization-Id")
        
        if not org_id:
            return {"error": "Missing org_id in JWT"}, 400
        
        org_conn = _get_org_connection(session, org_id)
        if not org_conn:
            return {"error": "Org connection not found"}, 404
        
        sf_pubkey_pem = org_conn.get("cert_public_key_pem")
        if not sf_pubkey_pem:
            return {"error": "No Salesforce public key stored for org"}, 401
        
        public_key = serialization.load_pem_public_key(sf_pubkey_pem.encode("utf-8"))
        
        # Verify the JWT signature (without issuer validation since we removed issuer_id)
        jwt.decode(
            assertion,
            public_key,
            algorithms=["RS256"],
            audience="aud",
            options={"verify_exp": True, "verify_nbf": True, "verify_iss": False, "leeway": 60}
        )
        
        exp_seconds = 3600
        exp_time = datetime.now(timezone.utc) + timedelta(seconds=exp_seconds)
        fortza_token = jwt.encode(
            {
                "org_id": org_id,
                "exp": exp_time,
                "iat": datetime.now(timezone.utc)
            },
            FORTZA_JWT_SECRET,
            algorithm="HS256"
        )
        return {
            "access_token": fortza_token,
            "token_type": "Bearer",
            "expires_in": exp_seconds
        }, 200
    finally:
        session.close()


def uploadSalesforceCert(userAuth0Id, cache, org_id: str, cert_ui_name: str, cert_file):
    """Upload or update a Salesforce certificate (creates org connection if needed)."""
    result, status = subscriptionService.getUserSubscription_factory(userAuth0Id, cache)
    appUserId = result.get_json()["user_id"]
    
    # Validate inputs
    if not org_id:
        return {"error": "Missing orgId"}, 400
    if not cert_ui_name:
        return {"error": "Missing certUiName"}, 400
    if len(org_id) not in [15, 18]:
        return {"error": "Org ID must be either 15 or 18 characters long"}, 400

    if not cert_file:
        return {"error": "Missing certFile"}, 400
    if not cert_file.filename.endswith('.crt'):
        return {"error": "Certificate file must have .crt extension"}, 400

    cert_bytes = cert_file.read()
    public_key_pem = _extract_public_key_pem_from_cert(cert_bytes)
    session = Session()
    try:
        upsert_sql = text(f"""
            INSERT INTO {SCHEMA_NAME}.org_connections 
                (org_id, app_user_id, cert_ui_name, cert_public_key_pem, cert_updated_at)
            VALUES 
                (:org_id, :app_user_id, :cert_ui_name, :cert_public_key_pem, :cert_updated_at)
            ON CONFLICT (org_id) 
            DO UPDATE SET
                app_user_id = EXCLUDED.app_user_id,
                cert_ui_name = EXCLUDED.cert_ui_name,
                cert_public_key_pem = EXCLUDED.cert_public_key_pem,
                cert_updated_at = EXCLUDED.cert_updated_at
        """)
        session.execute(upsert_sql, {
            "org_id": org_id,
            "app_user_id": appUserId,
            "cert_ui_name": cert_ui_name,
            "cert_public_key_pem": public_key_pem,
            "cert_updated_at": datetime.now(timezone.utc)
        })
        session.commit()
    except Exception as db_e:
        session.rollback()
        raise db_e
    finally:
        session.close()
    return {
        "message": "Certificate uploaded successfully",
        "orgId": org_id,
        "certUiName": cert_ui_name,
        "publicKeyPem": public_key_pem
    }, 200


def updateSalesforceCert(userAuth0Id, cache, org_id: str, cert_ui_name: str, cert_file):
    """Alias for uploadSalesforceCert (both create/update)."""
    return uploadSalesforceCert(userAuth0Id, cache, org_id, cert_ui_name, cert_file)


def getSalesforceCert(userAuth0Id, cache):
    result,status = subscriptionService.getUserSubscription_factory(userAuth0Id, cache)
    appUserId = result.get_json()["user_id"]
    
    session = Session()
    try:
        select_sql = text(f"""
            SELECT org_id, cert_ui_name, cert_public_key_pem, cert_updated_at
            FROM {SCHEMA_NAME}.org_connections
            WHERE app_user_id = :app_user_id AND cert_public_key_pem IS NOT NULL
            ORDER BY cert_updated_at DESC
        """)
        rows = session.execute(select_sql, {"app_user_id": appUserId}).mappings().fetchall()
        items = [
            {
                "orgId": r["org_id"],
                "certUiName": r["cert_ui_name"],
                "publicKeyPem": r.get("cert_public_key_pem"),
                "certUpdatedAt": r.get("cert_updated_at").isoformat() if r.get("cert_updated_at") else None
            }
            for r in rows
        ]
        return {
            "count": len(items),
            "items": items
        }, 200
    except Exception as db_e:
        session.rollback()
        raise db_e
    finally:
        session.close()


def deleteSalesforceCert(userAuth0Id, cache, org_id: str):
    """Delete a Salesforce certificate and org connection."""
    result, status = subscriptionService.getUserSubscription_factory(userAuth0Id, cache)
    appUserId = result.get_json()["user_id"]
    
    if not org_id:
        return {"error": "Missing orgId"}, 400
    if len(org_id) not in [15, 18]:
        return {"error": "Org ID must be either 15 or 18 characters long"}, 400

    session = Session()
    try:
        # Delete the org connection entirely
        if len(org_id) == 18:
            delete_sql = text(f"""
                DELETE FROM {SCHEMA_NAME}.org_connections
                WHERE org_id = :org_id AND app_user_id = :app_user_id
            """)
            params = {"org_id": org_id, "app_user_id": appUserId}
        else:  # 15-char case
            delete_sql = text(f"""
                DELETE FROM {SCHEMA_NAME}.org_connections
                WHERE LEFT(org_id, 15) = :org_id15 AND app_user_id = :app_user_id
            """)
            params = {"org_id15": org_id, "app_user_id": appUserId}
        
        res = session.execute(delete_sql, params)
        session.commit()
        if res.rowcount == 0:
            return {"error": "No matching certificate found for this user and org_id"}, 404
    except Exception as db_e:
        session.rollback()
        raise db_e
    finally:
        session.close()

    return {
        "message": "Certificate deleted successfully",
        "orgId": org_id
    }, 200


def addAppUserIdToBuild(buildId, orgId):
    """Link a build to an app user via org connection."""
    session = Session()
    try:
        org_conn = _get_org_connection(session, orgId)
        
        if not org_conn or not org_conn.get("app_user_id"):
            return

        update_sql = text(f"""
            UPDATE {SCHEMA_NAME}.builds
            SET app_user_id = :app_user_id
            WHERE id = :build_id
        """)
        result = session.execute(update_sql, {
            "app_user_id": org_conn["app_user_id"], 
            "build_id": buildId
        })
        session.commit()
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()