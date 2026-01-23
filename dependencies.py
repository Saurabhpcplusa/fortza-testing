from fastapi import Header, HTTPException, Depends
from typing import Optional
from jose import jwt, JWTError
from env import FORTZA_JWT_SECRET, AUTH0_DOMAIN, API_AUDIENCE
import requests
from urllib.request import urlopen
import json
import sentry_sdk

ALGORITHMS = ["RS256"]
SENTRY_ENABLED = True

class AuthError(Exception):
    def __init__(self, error, status_code):
        self.error = error
        self.status_code = status_code

async def get_salesforce_auth(authorization: Optional[str] = Header(None)):
    """
    FastAPI dependency for Salesforce authentication.
    Validates JWT token and extracts org_id.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error": "Missing token"})
    
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(
            token,
            FORTZA_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_exp": True}
        )
    except Exception as e:
        if SENTRY_ENABLED:
            sentry_sdk.capture_exception(e)
        raise HTTPException(status_code=401, detail={"error": "Invalid Fortza token"})
    
    if "org_id" not in payload:
        raise HTTPException(status_code=401, detail={"error": "Token missing org_id"})
    
    return payload

async def get_auth0_token(authorization: Optional[str] = Header(None)) -> str:
    """
    Extract and validate Bearer token from Authorization header.
    """
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "authorization_header_missing",
                "description": "Authorization header is expected",
            }
        )

    parts = authorization.split()

    if parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invalid_header",
                "description": "Authorization header must start with Bearer",
            }
        )
    elif len(parts) == 1:
        raise HTTPException(
            status_code=401,
            detail={"code": "invalid_header", "description": "Token not found"}
        )
    elif len(parts) > 2:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invalid_header",
                "description": "Authorization header must be Bearer token",
            }
        )

    token = parts[1]
    return token

async def verify_auth0_token(token: str = Depends(get_auth0_token)):
    """
    FastAPI dependency for Auth0 authentication.
    Validates JWT token against Auth0 JWKS.
    """
    try:
        jsonurl = urlopen("https://" + AUTH0_DOMAIN + "/.well-known/jwks.json")
        jwks = json.loads(jsonurl.read())
        unverified_header = jwt.get_unverified_header(token)
        rsa_key = {}
        
        for key in jwks["keys"]:
            if key["kid"] == unverified_header["kid"]:
                rsa_key = {
                    "kty": key["kty"],
                    "kid": key["kid"],
                    "use": key["use"],
                    "n": key["n"],
                    "e": key["e"],
                }
        
        if rsa_key:
            try:
                payload = jwt.decode(
                    token,
                    rsa_key,
                    algorithms=ALGORITHMS,
                    audience=API_AUDIENCE,
                    issuer="https://" + AUTH0_DOMAIN + "/",
                )
                return payload
            except jwt.ExpiredSignatureError as e:
                if SENTRY_ENABLED:
                    sentry_sdk.capture_exception(e)
                raise HTTPException(
                    status_code=401,
                    detail={"code": "token_expired", "description": "token is expired"}
                )
            except jwt.JWTClaimsError as e:
                if SENTRY_ENABLED:
                    sentry_sdk.capture_exception(e)
                raise HTTPException(
                    status_code=401,
                    detail={
                        "code": "invalid_claims",
                        "description": "incorrect claims, please check the audience and issuer",
                    }
                )
            except Exception as e:
                if SENTRY_ENABLED:
                    sentry_sdk.capture_exception(e)
                raise HTTPException(
                    status_code=401,
                    detail={
                        "code": "invalid_header",
                        "description": "Unable to parse authentication token.",
                    }
                )
        
        raise HTTPException(
            status_code=401,
            detail={"code": "invalid_header", "description": "Unable to find appropriate key"}
        )
    except Exception as e:
        if SENTRY_ENABLED:
            sentry_sdk.capture_exception(e)
        raise HTTPException(
            status_code=401,
            detail={"code": "authentication_failed", "description": "Authentication failed"}
        )

async def optional_auth0_token(authorization: Optional[str] = Header(None)):
    """
    FastAPI dependency for optional Auth0 authentication.
    If token is present, validates it. If not present or invalid, continues without auth.
    """
    if not authorization:
        return None
    
    try:
        return await verify_auth0_token(authorization.split(" ")[1] if " " in authorization else authorization)
    except HTTPException:
        return None
