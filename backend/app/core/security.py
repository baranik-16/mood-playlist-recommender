from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.core.config import settings

_password_hash = PasswordHasher()
ALGORITHM = "HS256"


def _fernet() -> Fernet:
    # Derive a stable encryption key from the app secret. In production the
    # SECRET_KEY must be a long, random value and must not be rotated without a
    # token re-encryption migration.
    digest = hashlib.sha256(settings.secret_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return _password_hash.verify(hashed_password, password)
    except VerifyMismatchError:
        return False


def create_access_token(subject: str, expires_minutes: int | None = None) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.access_token_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "exp": expiry,
        "iat": datetime.now(timezone.utc),
        "purpose": "access",
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> str:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        subject = payload.get("sub")
        if not subject or payload.get("purpose") not in (None, "access"):
            raise ValueError("Invalid token purpose or missing subject")
        return str(subject)
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def create_spotify_oauth_state(user_id: str, expires_minutes: int = 10) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "purpose": "spotify_oauth",
        "nonce": secrets.token_urlsafe(18),
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_spotify_oauth_state(state_token: str) -> str:
    try:
        payload = jwt.decode(state_token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("purpose") != "spotify_oauth" or not payload.get("sub"):
            raise ValueError("Invalid Spotify OAuth state")
        return str(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired Spotify authorization state",
        ) from exc


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Stored OAuth token could not be decrypted") from exc
