"""Unit tests for crypto primitives."""

from __future__ import annotations

from app.core.crypto import (
    blind_hash,
    decrypt_field,
    encrypt_field,
    hash_password,
    verify_password,
)


def test_field_encryption_roundtrip() -> None:
    plaintext = "alice@example.com"
    ciphertext = encrypt_field(plaintext)
    assert ciphertext != plaintext.encode()
    assert decrypt_field(ciphertext) == plaintext


def test_blind_hash_is_deterministic_and_case_insensitive() -> None:
    assert blind_hash("Alice@Example.com") == blind_hash("alice@example.com")
    assert blind_hash("a@b.com") != blind_hash("c@d.com")


def test_password_hash_and_verify() -> None:
    hashed = hash_password("S3cure!Passw0rd")
    assert hashed != "S3cure!Passw0rd"
    assert verify_password("S3cure!Passw0rd", hashed)
    assert not verify_password("wrong", hashed)
