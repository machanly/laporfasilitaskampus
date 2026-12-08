"""Autentikasi (JWT) dan otorisasi per peran untuk ticket-service."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.problems import ProblemError

ALGORITHM = "HS256"
bearer_scheme = HTTPBearer(auto_error=False)


def jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET belum diatur. Isi di berkas .env (lihat .env.example).")
    return secret


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, _, _ = stored.partition("$")
    return hmac.compare_digest(hash_password(password, salt), stored)


def create_token(username: str, role: str) -> tuple[str, int]:
    minutes = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "role": role, "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, jwt_secret(), algorithm=ALGORITHM), minutes * 60


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    challenge = {"WWW-Authenticate": "Bearer"}
    if creds is None:
        raise ProblemError(401, "ERR-AUTH-001", "Token tidak valid atau tidak ada",
                           "Sertakan header Authorization: Bearer <token>.", challenge)
    try:
        payload = jwt.decode(creds.credentials, jwt_secret(), algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise ProblemError(401, "ERR-AUTH-001", "Token tidak valid atau tidak ada",
                           "Token rusak atau sudah kedaluwarsa. Silakan login ulang.", challenge)
    return {"username": payload["sub"], "role": payload["role"]}


def require_role(*roles: str):
    def checker(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise ProblemError(403, "ERR-AUTH-003", "Peran tidak diizinkan",
                               f"Endpoint ini hanya untuk peran: {', '.join(roles)}.")
        return user

    return checker
