"""Integration tests for the user-settings endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

VALID_PASSWORD = "S3cure!Passw0rd123"


async def _auth_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Test User"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_default_settings_created_on_register(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "settings1@example.com")
    resp = await client.get("/api/v1/settings", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["markets"] == ["NSE"]
    assert body["schedule_enabled"] is True
    assert body["confidence_threshold"] == 60


@pytest.mark.asyncio
async def test_update_settings(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "settings2@example.com")
    payload = {
        "schedule_time": "09:30:00",
        "schedule_timezone": "Asia/Kolkata",
        "schedule_enabled": True,
        "markets": ["NSE", "BSE"],
        "risk_tolerance": "Aggressive",
        "confidence_threshold": 75,
        "expertise_level": "Advanced",
        "notify_email": True,
        "notify_mobile_push": False,
        "notify_web_push": True,
    }
    resp = await client.put("/api/v1/settings", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["markets"] == ["BSE", "NSE"]  # validator sorts + dedups
    assert body["risk_tolerance"] == "Aggressive"
    assert body["confidence_threshold"] == 75


@pytest.mark.asyncio
async def test_invalid_market_rejected(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "settings3@example.com")
    payload = {"markets": ["MARS"], "schedule_time": "08:00:00"}
    resp = await client.put("/api/v1/settings", json=payload, headers=headers)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_non_quarter_hour_schedule_rejected(client: AsyncClient) -> None:
    headers = await _auth_headers(client, "settings4@example.com")
    payload = {"markets": ["NSE"], "schedule_time": "08:07:00"}
    resp = await client.put("/api/v1/settings", json=payload, headers=headers)
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_settings_requires_auth(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/settings")
    assert resp.status_code == 401
