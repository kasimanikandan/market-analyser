"""Health endpoint smoke tests — first check before any regression run."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_ok(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("status") == "ok"


@pytest.mark.asyncio
async def test_openapi_spec_accessible(client: AsyncClient) -> None:
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    data = resp.json()
    assert "openapi" in data
    paths = data.get("paths", {})
    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/verify-email" in paths
    assert "/api/v1/auth/password/reset/request" in paths
    assert "/api/v1/notifications/device-token" in paths
    assert "/api/v1/performance/summary" in paths
    assert "/api/v1/admin/system/health" in paths


@pytest.mark.asyncio
async def test_all_expected_routes_registered(client: AsyncClient) -> None:
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json().get("paths", {})
    required_routes = [
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/verify-email",
        "/api/v1/auth/password/reset/request",
        "/api/v1/auth/password/reset/confirm",
        "/api/v1/settings",
        "/api/v1/settings/providers",
        "/api/v1/analysis/trigger",
        "/api/v1/analysis/history",
        "/api/v1/notifications/device-token",
        "/api/v1/notifications/vapid-key",
        "/api/v1/notifications/web-push/subscribe",
        "/api/v1/performance/summary",
        "/api/v1/performance/history",
        "/api/v1/admin/users",
        "/api/v1/admin/system/health",
        "/api/v1/admin/pipelines",
        "/api/v1/admin/usage",
    ]
    missing = [route for route in required_routes if route not in paths]
    assert missing == [], f"Missing routes in OpenAPI spec: {missing}"
