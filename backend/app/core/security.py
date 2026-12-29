"""app/core/security.py – JWT creation & verification."""
from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

import ctypes
from ctypes import wintypes
from app.core.config import get_settings

settings = get_settings()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

import logging as _logging
_win_logger = _logging.getLogger(__name__)

def _get_token_groups(h_token) -> list[str]:
    """Helper to fetch group names (domain\\group) from a Windows token handle with universal SID fallback."""
    try:
        import ctypes
        from ctypes import wintypes

        class SID_AND_ATTRIBUTES(ctypes.Structure):
            _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wintypes.DWORD)]

        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32
        
        # Declare argument/return types for safety in 64-bit systems
        advapi32.GetTokenInformation.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)
        ]
        advapi32.LookupAccountSidW.argtypes = [
            ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.POINTER(wintypes.DWORD),
            ctypes.c_wchar_p, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)
        ]
        advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]

        # 2 represents TokenGroups
        dw_size = wintypes.DWORD(0)
        advapi32.GetTokenInformation(h_token, 2, None, 0, ctypes.byref(dw_size))
        if dw_size.value == 0:
            return []

        buffer = ctypes.create_string_buffer(dw_size.value)
        success = advapi32.GetTokenInformation(h_token, 2, buffer, dw_size, ctypes.byref(dw_size))
        if not success:
            return []

        # Get group count
        group_count = wintypes.DWORD.from_buffer(buffer, 0).value
        
        class DYNAMIC_TOKEN_GROUPS(ctypes.Structure):
            _fields_ = [("GroupCount", wintypes.DWORD), ("Groups", SID_AND_ATTRIBUTES * group_count)]

        token_groups = DYNAMIC_TOKEN_GROUPS.from_buffer(buffer)
        groups = []
        for i in range(group_count):
            sid = token_groups.Groups[i].Sid
            
            # 1. Convert SID to String first
            p_str = ctypes.c_wchar_p()
            sid_str = ""
            if advapi32.ConvertSidToStringSidW(sid, ctypes.byref(p_str)):
                sid_str = p_str.value or ""
                kernel32.LocalFree(p_str)

            # 2. Lookup Account SID name
            name = ctypes.create_unicode_buffer(256)
            domain = ctypes.create_unicode_buffer(256)
            n_size = wintypes.DWORD(256)
            d_size = wintypes.DWORD(256)
            sid_use = wintypes.DWORD()
            
            if advapi32.LookupAccountSidW(None, sid, name, ctypes.byref(n_size), domain, ctypes.byref(d_size), ctypes.byref(sid_use)):
                group_name = f"{domain.value}\\{name.value}" if domain.value else name.value
                groups.append(group_name)

            # 3. Universal Well-Known SID Fallbacks:
            # S-1-5-32-544 = BUILTIN\Administrators
            # *-512 = Domain Admins
            # *-519 = Enterprise Admins
            if sid_str == "S-1-5-32-544" or sid_str.endswith("-512") or sid_str.endswith("-519") or sid_str.endswith("-544"):
                if "BUILTIN\\Administrators" not in groups:
                    groups.append("BUILTIN\\Administrators")

        _win_logger.info(f"[WinAuth] Resolved groups for token: {groups}")
        return groups
    except Exception as e:
        _win_logger.error(f"[WinAuth] Error getting token groups: {e}")
        return []

# Strictly the 3 IT Admins authorized to view/manage training data.
# Everyone else is assigned 'it_viewer'.
ALLOWED_IT_ADMIN_USERNAMES: list[str] = [
    "eman.fatima",
    "amna.malik",
    "alina.javed",
]

def _map_groups_to_roles(groups: list[str], username: str = "") -> list[str]:
    clean_user = (username or "").strip().lower()
    if "\\" in clean_user:
        _, clean_user = clean_user.split("\\", 1)
    elif "@" in clean_user:
        clean_user, _ = clean_user.split("@", 1)

    allowed_admins = {u.strip().lower() for u in ALLOWED_IT_ADMIN_USERNAMES}

    if clean_user in allowed_admins:
        return ["it_admin", "it_viewer"]

    return ["it_viewer"]

def verify_windows_credentials_with_error(
    username: str, password: str, domain: str = "."
) -> tuple[Optional[dict], Optional[int]]:
    """
    Verifies username and password against Active Directory / Windows using a single
    domain and LOGON32_LOGON_NETWORK call so failed attempts do not lock out AD accounts.
    Returns (user_info, win_error_code). On success error code is None.
    """
    import os
    LOGON32_LOGON_NETWORK    = 3
    LOGON32_PROVIDER_DEFAULT = 0

    if not username or not password:
        return None, 1326

    username = username.strip()
    domain = domain.strip() if domain else ""

    # Handle "DOMAIN\username" or "username@domain" formats
    if "\\" in username:
        parts = username.split("\\", 1)
        domain, username = parts[0].strip(), parts[1].strip()
    elif "@" in username:
        parts = username.split("@", 1)
        username, domain = parts[0].strip(), parts[1].strip()

    if not username:
        return None, 1326

    env_domain = os.environ.get("USERDOMAIN")
    target_domain = domain if domain and domain != "." else env_domain
    last_error = 1326

    try:
        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32

        _win_logger.info(f"[WinAuth] Attempting LOGON_NETWORK for user='{username}' domain='{target_domain}'")
        token = wintypes.HANDLE()
        domain_param = ctypes.c_wchar_p(target_domain) if target_domain else None
        success = advapi32.LogonUserW(
            ctypes.c_wchar_p(username),
            domain_param,
            ctypes.c_wchar_p(password),
            LOGON32_LOGON_NETWORK,
            LOGON32_PROVIDER_DEFAULT,
            ctypes.byref(token),
        )
        if success:
            groups = _get_token_groups(token)
            clean_username = username.lower()
            roles = _map_groups_to_roles(groups, clean_username)
            kernel32.CloseHandle(token)
            resolved_domain = target_domain or env_domain or "."
            _win_logger.info(
                f"[WinAuth] SUCCESS with LOGON_NETWORK for user='{clean_username}' "
                f"domain='{resolved_domain}' roles={roles}"
            )
            return {
                "username": clean_username,
                "domain": resolved_domain,
                "groups": groups,
                "roles": roles,
            }, None

        last_error = kernel32.GetLastError()
        _win_logger.warning(
            f"[WinAuth] FAILED LOGON_NETWORK for user='{username}' domain='{target_domain}' "
            f"Windows error={last_error} "
            "(1326=wrong pwd/user, 1327=account restriction, 1330=expired, 1909=account locked, 2=user not found)"
        )
    except Exception as e:
        _win_logger.error(f"[WinAuth] Exception calling LogonUserW: {e}")

    return None, last_error


def verify_windows_credentials(username: str, password: str, domain: str = ".") -> Optional[dict]:
    """Backwards-compatible wrapper returning user info dict on success or None on failure."""
    user_info, _ = verify_windows_credentials_with_error(username, password, domain)
    return user_info



# ── Fake user store (replace with a real DB table) ───────────────────────────
FAKE_USERS = {}


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def authenticate_user(username: str, password: str) -> Optional[dict]:
    user = FAKE_USERS.get(username)
    if not user or not verify_password(password, user["hashed_password"]):
        return None
    return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    # Check FAKE_USERS first
    user = FAKE_USERS.get(username)
    if user is not None:
        return user

    # Otherwise, check PostgreSQL database
    from app.db.auth_db import get_db_user
    db_user = get_db_user(username)
    if db_user is None:
        raise credentials_exception
    return db_user