from __future__ import annotations

import base64
from datetime import timedelta
import hashlib
import hmac
import json
import os
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.time import utcnow
from backend.app.models import User


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt, digest = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _unb64(salt), int(iterations))
        return hmac.compare_digest(_b64(candidate), digest)
    except Exception:
        return False


def create_access_token(subject: str, role: str, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    header = {"alg": "HS256", "typ": "JWT"}
    now = utcnow()
    payload = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expiration_minutes)).timestamp()),
    }
    if extra:
        payload.update(extra)
    signing_input = f"{_b64(json.dumps(header, separators=(',', ':')).encode())}.{_b64(json.dumps(payload, separators=(',', ':')).encode())}"
    signature = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64(signature)}"


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
    except ValueError as exc:
        raise ValueError("Invalid token") from exc
    signing_input = f"{header_b64}.{payload_b64}"
    expected = hmac.new(settings.jwt_secret.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64(expected), signature_b64):
        raise ValueError("Invalid token signature")
    payload = json.loads(_unb64(payload_b64))
    if int(payload.get("exp", 0)) < int(utcnow().timestamp()):
        raise ValueError("Token expired")
    return payload


class AuthService:
    def seed_admin(self, db: Session) -> None:
        settings = get_settings()
        if not settings.seed_admin or not settings.admin_password:
            return
        existing = db.scalar(select(User).where(User.email == settings.admin_email))
        if existing:
            return
        db.add(User(email=settings.admin_email, password_hash=hash_password(settings.admin_password), role="administrator", is_active=True))

    def authenticate(self, db: Session, email: str, password: str) -> User | None:
        user = db.scalar(select(User).where(User.email == email))
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            return None
        return user

    def create_user(self, db: Session, email: str, password: str, role: str) -> User:
        user = User(email=email, password_hash=hash_password(password), role=role, is_active=True)
        db.add(user)
        return user


