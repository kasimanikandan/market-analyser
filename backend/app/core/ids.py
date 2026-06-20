"""Prefixed ULID generation for human-readable, sortable primary keys."""

from __future__ import annotations

from ulid import ULID


def new_id(prefix: str) -> str:
    """Return a prefixed ULID, e.g. ``new_id("usr") -> 'usr_01J...'``."""
    return f"{prefix}_{ULID()}"
