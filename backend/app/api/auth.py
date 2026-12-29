"""app/api/auth.py"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta

from app.core.security import authenticate_user, create_access_token, get_current_user
from app.core.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    token = create_access_token(
        data={"sub": user["username"], "roles": user["roles"]},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user["username"],
        "roles": user["roles"],
    }


from pydantic import BaseModel
from typing import Optional

class WindowsLoginRequest(BaseModel):
    username: str
    encrypted_password: Optional[str] = None
    key_id: Optional[str] = None
    domain: str = "CPPA"


@router.get("/public-key")
async def get_auth_public_key(response: Response):
    """Return the RSA public key used by the frontend to encrypt login passwords."""
    from app.core.payload_crypto import get_public_key_info
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    return get_public_key_info()


@router.post("/windows-login")
async def windows_login(req: WindowsLoginRequest):
    from app.core.payload_crypto import decrypt_password, get_current_key_id
    from app.core.security import verify_windows_credentials_with_error
    from app.db.auth_db import upsert_db_user

    raw_username = (req.username or "").strip()
    if not raw_username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect Windows username or password",
        )

    if not req.domain or req.domain.strip().upper() != "CPPA":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CPPA domain is allowed.",
        )

    if "\\" in raw_username and raw_username.split("\\", 1)[0].strip().upper() != "CPPA":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CPPA domain is allowed.",
        )

    if not req.encrypted_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Encrypted password payload is required.",
        )

    if req.key_id and req.key_id != get_current_key_id():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Encryption key expired. Please retry login.",
        )

    try:
        plain_password = decrypt_password(req.encrypted_password)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Invalid encrypted password payload. Please retry login.",
        )

    if not plain_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect Windows username or password",
        )

    auth_info, win_error = verify_windows_credentials_with_error(
        raw_username, plain_password, "CPPA"
    )

    if not auth_info:
        if win_error == 1909:
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Your Windows account is locked out. Please wait or contact IT.",
            )
        if win_error == 1330:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Your Windows password has expired.",
            )
        if win_error == 1327:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your Windows account has a logon restriction.",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect Windows username or password",
        )

    clean_username = auth_info["username"].strip().lower()
    db_user = upsert_db_user(clean_username, auth_info["domain"], auth_info["roles"])
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error saving user credentials to database",
        )

    token = create_access_token(
        data={"sub": db_user["username"], "roles": db_user["roles"]},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "username": db_user["username"],
        "roles": db_user["roles"],
    }

@router.get("/sso")
async def sso_login(request: Request, response: Response):
    """
    Silent SSO endpoint using Windows Negotiate (Kerberos / 2-leg NTLM).
    Returns JWT token and user info with Cache-Control: no-store header.
    """
    from app.core.sspi_auth import process_sso_handshake
    from app.db.auth_db import upsert_db_user

    # Add no-cache headers to prevent proxy/browser caching of Negotiate challenges
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"

    auth_header = request.headers.get("Authorization", "")
    session_id = request.cookies.get("sso_session")

    # Step 1: Initial request (no Negotiate header yet) -> Challenge with 401 Negotiate
    if not auth_header.startswith("Negotiate "):
        response.status_code = status.HTTP_401_UNAUTHORIZED
        response.headers["WWW-Authenticate"] = "Negotiate"
        return {"detail": "Negotiate authentication required"}

    # Extract base64 token
    negotiate_b64 = auth_header[len("Negotiate "):].strip()

    # Step 2: Process Negotiate token via SSPI (supports 1-leg Kerberos & 2-leg NTLM)
    status_code, challenge_b64, user_info, new_session_id = process_sso_handshake(
        negotiate_b64, session_id
    )

    # Always set/refresh sso_session cookie
    if new_session_id:
        is_https = (
            request.url.scheme == "https"
            or request.headers.get("x-forwarded-proto", "").lower() == "https"
        )
        response.set_cookie(
            key="sso_session",
            value=new_session_id,
            max_age=30,
            httponly=True,
            secure=is_https,
            samesite="lax",
            path="/api/auth/sso",
        )

    # Handshake requires Step 2 (NTLM Type 2 Challenge)
    if status_code == "CONTINUE":
        response.status_code = status.HTTP_401_UNAUTHORIZED
        response.headers["WWW-Authenticate"] = f"Negotiate {challenge_b64}"
        return {"detail": "NTLM challenge response required"}

    # Handshake Failed
    if status_code == "FAILED" or not user_info:
        response.status_code = status.HTTP_401_UNAUTHORIZED
        response.headers["WWW-Authenticate"] = "Negotiate"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="SSO authentication failed",
            headers={"WWW-Authenticate": "Negotiate"},
        )

    # Handshake Complete -> Enforce CPPA domain, save/update in PostgreSQL DB & return JWT Token
    resolved_domain = (user_info.get("domain") or "").strip().upper()
    if resolved_domain != "CPPA":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only CPPA domain accounts are allowed.",
        )

    clean_username = user_info["username"].strip().lower()
    if "\\" in clean_username:
        _, clean_username = clean_username.split("\\", 1)

    db_user = upsert_db_user(clean_username, user_info["domain"], user_info["roles"])
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error saving SSO user to database",
        )

    token = create_access_token(
        data={"sub": db_user["username"], "roles": db_user["roles"]},
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "username": db_user["username"],
        "roles": db_user["roles"],
        "sso": True,
    }


@router.get("/me")
async def me(current_user: dict = Depends(get_current_user)):
    return {"username": current_user["username"], "roles": current_user["roles"]}


@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_user)):
    from app.db.auth_db import record_user_logout
    record_user_logout(current_user["username"])
    return {"message": "Logged out successfully"}