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

print("✅ BACKEND GOOGLE_CLIENT_ID =", GOOGLE_CLIENT_ID)


def verify_google_token(
    creds: HTTPAuthorizationCredentials = Depends(security),
):
    """
    Verifies Google ID token from:
    Authorization: Bearer <token>

    Returns:
        dict(user_id, email, name) OR None (if unauthenticated)
    """

    # --------------------------------------------------
    # No credentials → anonymous (allowed)
    # --------------------------------------------------
    if not creds:
        return None

    token = creds.credentials

    try:
        # --------------------------------------------------
        # Verify token with Google
        # --------------------------------------------------
        info = id_token.verify_oauth2_token(
            token,
            requests.Request(),
            GOOGLE_CLIENT_ID,
        )

        # --------------------------------------------------
        # Success
        # --------------------------------------------------
        return {
            "user_id": info["sub"],      # stable Google user ID
            "email": info.get("email"),
            "name": info.get("name"),
        }

    except Exception as e:
        # --------------------------------------------------
        # CRITICAL: log REAL reason
        # --------------------------------------------------
        print("❌ GOOGLE TOKEN VERIFICATION FAILED")
        print("❌ ERROR TYPE:", type(e))
        print("❌ ERROR:", repr(e))

        raise HTTPException(
            status_code=401,
            detail="Invalid Google token",
        )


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
