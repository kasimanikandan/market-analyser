"""JWT access-token creation and verification using RS256.

In development, if no RSA key pair is configured, an ephemeral pair is
generated at import time so the app boots without external setup. Production
MUST provide JWT_PRIVATE_KEY / JWT_PUBLIC_KEY via the environment.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError

_ALGORITHM = settings.JWT_ALGORITHM


def _generate_dev_keypair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    return private_pem, public_pem


_PRIVATE_KEY = settings.JWT_PRIVATE_KEY
_PUBLIC_KEY = settings.JWT_PUBLIC_KEY

if not _PRIVATE_KEY or not _PUBLIC_KEY:
    if settings.is_production:
        raise RuntimeError("JWT_PRIVATE_KEY and JWT_PUBLIC_KEY must be set in production.")
    _PRIVATE_KEY, _PUBLIC_KEY = _generate_dev_keypair()


def create_access_token(
    subject: str,
    role: str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        "jti": secrets.token_urlsafe(16),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, _PRIVATE_KEY, algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, _PUBLIC_KEY, algorithms=[_ALGORITHM])
    except JWTError as exc:
        raise UnauthorizedError("Invalid or expired token.") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Invalid token type.")
    return payload


def generate_refresh_token() -> str:
    """Return a cryptographically secure opaque refresh token."""
    return secrets.token_urlsafe(48)
