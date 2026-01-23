from functools import wraps
from fastapi import HTTPException, Header, Depends
from jose import jwt
from env import FORTZA_JWT_SECRET, AUTH0_DOMAIN, API_AUDIENCE
import requests
import json
from urllib.request import urlopen
import sentry_sdk
from typing import Optional

ALGORITHMS = ["RS256"]
JWKS = requests.get(f"https://{AUTH0_DOMAIN}/.well-known/jwks.json").json()

class AuthError(Exception):
    def __init__(self, error, status_code):
        self.error = error
        self.status_code = status_code


def verify_salesforce_token(authorization: Optional[str] = Header(None)):
    """FastAPI dependency to verify Salesforce JWT token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing token")
    
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(
            token,
            FORTZA_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_exp": True}
        )
    except Exception as e:
        sentry_sdk.capture_exception(e)
        raise HTTPException(status_code=401, detail="Invalid Fortza token")
    
    if "org_id" not in payload:
        raise HTTPException(status_code=401, detail="Token missing org_id")
    
    return payload["org_id"]

def get_token_auth_header(authorization: Optional[str] = Header(None)):
    """Extract token from Authorization header."""
    if not authorization:
        raise AuthError(
            {
                "code": "authorization_header_missing",
                "description": "Authorization header is expected",
            },
            401,
        )

    parts = authorization.split()

    if parts[0].lower() != "bearer":
        raise AuthError(
            {
                "code": "invalid_header",
                "description": "Authorization header must start with Bearer",
            },
            401,
        )
    elif len(parts) == 1:
        raise AuthError(
            {"code": "invalid_header", "description": "Token not found"}, 401
        )
    elif len(parts) > 2:
        raise AuthError(
            {
                "code": "invalid_header",
                "description": "Authorization header must be Bearer token",
            },
            401,
        )

    token = parts[1]
    return token

def verify_auth0_token(authorization: Optional[str] = Header(None)):
    """FastAPI dependency to verify Auth0 JWT token."""
    if not authorization:
        raise AuthError(
            {
                "code": "authorization_header_missing",
                "description": "Authorization header is expected",
            },
            401,
        )
    
    parts = authorization.split()
    if parts[0].lower() != "bearer":
        raise AuthError(
            {
                "code": "invalid_header",
                "description": "Authorization header must start with Bearer",
            },
            401,
        )
    elif len(parts) == 1:
        raise AuthError(
            {"code": "invalid_header", "description": "Token not found"}, 401
        )
    elif len(parts) > 2:
        raise AuthError(
            {
                "code": "invalid_header",
                "description": "Authorization header must be Bearer token",
            },
            401,
        )
    
    token = parts[1]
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
            sentry_sdk.capture_exception(e)
            raise AuthError(
                {"code": "token_expired", "description": "token is expired"}, 401
            )
        except jwt.JWTClaimsError as e:
            sentry_sdk.capture_exception(e)
            raise AuthError(
                {
                    "code": "invalid_claims",
                    "description": "incorrect claims, please check the audience and issuer",
                },
                401,
            )
        except Exception as e:
            sentry_sdk.capture_exception(e)
            raise AuthError(
                {
                    "code": "invalid_header",
                    "description": "Unable to parse authentication token.",
                },
                401,
            )
    raise AuthError(
        {"code": "invalid_header", "description": "Unable to find appropriate key"},
        401,
    )