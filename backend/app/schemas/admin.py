"""Pydantic schemas for admin user management endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class UserAdminItem(BaseModel):
    user_id: str
    email: str
    full_name: str | None = None
    role: Literal["admin", "user"]
    is_active: bool
    email_verified: bool
    created_at: datetime | None = None
    last_login_at: datetime | None = None


class UserListResponse(BaseModel):
    items: list[UserAdminItem]
    total: int
    page: int
    limit: int


class UpdateRoleRequest(BaseModel):
    role: Literal["admin", "user"]


class UpdateStatusRequest(BaseModel):
    is_active: bool
