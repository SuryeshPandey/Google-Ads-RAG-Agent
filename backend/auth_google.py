# backend/auth_google.py

import os
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from google.oauth2 import id_token
from google.auth.transport import requests

router = APIRouter(prefix="/api/auth", tags=["auth"])

security = HTTPBearer(auto_error=False)

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")

if not GOOGLE_CLIENT_ID:
    raise RuntimeError("GOOGLE_CLIENT_ID environment variable is required")


def verify_google_token(
    creds: HTTPAuthorizationCredentials = Depends(security),
):
    """
    Verifies Google ID token from Authorization: Bearer <token>
    Returns a stable user identity dict.
    """
    if not creds:
        return None  # allow anonymous for now (VERY IMPORTANT)

    token = creds.credentials
    try:
        info = id_token.verify_oauth2_token(
            token,
            requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid Google token")

    return {
        "user_id": info["sub"],       # stable, unique
        "email": info.get("email"),
        "name": info.get("name"),
    }


@router.get("/me")
def who_am_i(user=Depends(verify_google_token)):
    """
    Debug endpoint: tells frontend who it is.
    """
    if not user:
        return {"authenticated": False}

    return {
        "authenticated": True,
        "user": user,
    }
