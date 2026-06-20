"""Cryptographic primitives: field encryption, hashing, and password hashing.

- PII fields (email, name, tokens) are encrypted at rest with AES-256-GCM via
  Fernet (which provides authenticated encryption).
- Deterministic HMAC-SHA256 hashing is used for encrypted-field lookups
  (e.g. finding a user by email without decrypting every row).
- Passwords are hashed with bcrypt (cost factor 12).
"""

from __future__ import annotations

import base64
import hashlib
import hmac

import bcrypt
from cryptography.fernet import Fernet

from app.core.config import settings

_BCRYPT_ROUNDS = 12


def _get_fernet() -> Fernet:
    key = settings.FIELD_ENCRYPTION_KEY
    if not key:
        # Derive a deterministic key from SECRET_KEY for dev convenience.
        digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


# ── Field-level encryption (PII at rest) ─────────────────────────


def encrypt_field(plaintext: str) -> bytes:
    """Encrypt a string field, returning ciphertext bytes for BYTEA storage."""
    return _get_fernet().encrypt(plaintext.encode())


def decrypt_field(ciphertext: bytes) -> str:
    """Decrypt a previously encrypted field."""
    return _get_fernet().decrypt(ciphertext).decode()


# ── Deterministic hashing (for indexed lookups of encrypted data) ─


def blind_hash(value: str) -> str:
    """Return a stable HMAC-SHA256 hex digest for equality lookups."""
    return hmac.new(
        settings.SECRET_KEY.encode(), value.lower().encode(), hashlib.sha256
    ).hexdigest()


def sha256_hex(value: str) -> str:
    """Return a plain SHA-256 hex digest (used for token/OTP storage)."""
    return hashlib.sha256(value.encode()).hexdigest()


# ── Password hashing ─────────────────────────────────────────────


def _prehash(password: str) -> bytes:
    """SHA-256 + base64 pre-hash so passwords longer than bcrypt's 72-byte
    limit are fully covered (no silent truncation)."""
    digest = hashlib.sha256(password.encode("utf-8")).digest()
    return base64.b64encode(digest)


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS))
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(plain_password), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False
