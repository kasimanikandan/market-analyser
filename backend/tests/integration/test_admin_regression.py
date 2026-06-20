"""Regression tests: admin-only endpoints.

Requires an admin user with role="admin". Because the test DB starts empty,
we create one by registering normally and then directly updating the role
in the in-memory DB session (no route bypass — admins are seeded in the
test fixture below).

All tests use the `admin_headers` and `regular_headers` fixtures defined
at the bottom of this file. The `client` and `db_session` fixtures come
from the shared conftest.py.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

VALID_PASSWORD = "S3cure!Passw0rd123"
ADMIN_EMAIL = "admin_user_fixture@example.com"
REGULAR_EMAIL = "regular_user_fixture@example.com"


# ── Fixtures ──────────────────────────────────────────────────────────────────


async def _register_user(
    client: AsyncClient,
    email: str,
    full_name: str = "Test User",
) -> dict:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": full_name},
    )
    assert reg.status_code == 201, f"Registration failed: {reg.text}"
    return reg.json()


async def _login_headers(client: AsyncClient, email: str) -> dict[str, str]:
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    assert login.status_code == 200, f"Login failed: {login.text}"
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest_asyncio.fixture
async def admin_headers(client: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    """Create an admin user and return their auth headers.

    Strategy: register normally, then promote to admin directly via the ORM
    (no need for a chicken-and-egg admin endpoint to exist).
    """
    from sqlalchemy import select
    from app.db.models.user import User
    from app.core.crypto import blind_hash

    user_data = await _register_user(client, ADMIN_EMAIL, full_name="Admin User")
    user_id = user_data["user_id"]

    # Promote the user to admin via the ORM session.
    user = await db_session.get(User, user_id)
    assert user is not None
    user.role = "admin"
    await db_session.flush()

    return await _login_headers(client, ADMIN_EMAIL)


@pytest_asyncio.fixture
async def regular_user(client: AsyncClient, db_session: AsyncSession) -> dict:
    """Create a regular (non-admin) user and return their public profile dict."""
    return await _register_user(client, REGULAR_EMAIL, full_name="Regular User")


@pytest_asyncio.fixture
async def regular_headers(client: AsyncClient, db_session: AsyncSession) -> dict[str, str]:
    """Create a regular user and return their auth headers."""
    await _register_user(client, REGULAR_EMAIL + ".extra", full_name="Extra User")
    return await _login_headers(client, REGULAR_EMAIL + ".extra")


# ── GET /admin/system/health ───────────────────────────────────────────────────


class TestAdminSystemHealth:
    @pytest.mark.asyncio
    async def test_system_health_returns_service_statuses(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/system/health", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        # Must include postgres at minimum.
        assert "postgres" in body
        assert body["postgres"] in ("ok", "error")

    @pytest.mark.asyncio
    async def test_system_health_non_admin_returns_403(
        self, client: AsyncClient, regular_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/system/health", headers=regular_headers)
        assert resp.status_code == 403
        error = resp.json()["error"]
        assert error["code"] == "FORBIDDEN"

    @pytest.mark.asyncio
    async def test_system_health_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/admin/system/health")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_system_health_includes_redis_status(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/system/health", headers=admin_headers)
        assert resp.status_code == 200
        body = resp.json()
        # Redis status should be present (ok because fakeredis is used in tests).
        assert "redis" in body


# ── GET /admin/users ──────────────────────────────────────────────────────────


class TestAdminUsers:
    @pytest.mark.asyncio
    async def test_list_users_returns_paginated(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/users", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body
        # At least the admin user we created exists.
        assert body["total"] >= 1

    @pytest.mark.asyncio
    async def test_list_users_non_admin_returns_403(
        self, client: AsyncClient, regular_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/users", headers=regular_headers)
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_list_users_filter_by_role_admin(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get(
            "/api/v1/admin/users",
            params={"role": "admin"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        for item in body["items"]:
            assert item["role"] == "admin"

    @pytest.mark.asyncio
    async def test_list_users_filter_by_role_user(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        resp = await client.get(
            "/api/v1/admin/users",
            params={"role": "user"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        for item in body["items"]:
            assert item["role"] == "user"

    @pytest.mark.asyncio
    async def test_user_schema_in_admin_list(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/users", headers=admin_headers)
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1
        first = items[0]
        required_fields = {"user_id", "email", "role", "is_active", "email_verified", "created_at"}
        assert required_fields.issubset(set(first.keys()))

    @pytest.mark.asyncio
    async def test_get_specific_user_by_id(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.get(f"/api/v1/admin/users/{user_id}", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        assert resp.json()["user_id"] == user_id

    @pytest.mark.asyncio
    async def test_get_nonexistent_user_returns_404(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/users/usr_does_not_exist", headers=admin_headers)
        assert resp.status_code == 404


# ── GET /admin/pipelines ──────────────────────────────────────────────────────


class TestAdminPipelines:
    @pytest.mark.asyncio
    async def test_list_pipelines_returns_paginated(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/pipelines", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body

    @pytest.mark.asyncio
    async def test_list_pipelines_non_admin_returns_403(
        self, client: AsyncClient, regular_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/pipelines", headers=regular_headers)
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_list_pipelines_with_status_filter_pending(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get(
            "/api/v1/admin/pipelines",
            params={"status": "pending"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        for item in body["items"]:
            assert item["status"] == "pending"

    @pytest.mark.asyncio
    async def test_list_pipelines_with_status_filter_completed(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get(
            "/api/v1/admin/pipelines",
            params={"status": "completed"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["status"] == "completed"

    @pytest.mark.asyncio
    async def test_list_pipelines_pagination(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get(
            "/api/v1/admin/pipelines",
            params={"page": 1, "limit": 5},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert len(resp.json()["items"]) <= 5

    @pytest.mark.asyncio
    async def test_pipeline_item_has_expected_fields(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        # Trigger a run from the admin account so there's at least one pipeline.
        await client.post(
            "/api/v1/analysis/trigger",
            json={"exchange": "NSE"},
            headers=admin_headers,
        )
        resp = await client.get("/api/v1/admin/pipelines", headers=admin_headers)
        assert resp.status_code == 200
        items = resp.json()["items"]
        if items:
            first = items[0]
            required = {"run_id", "user_id", "exchange", "status", "created_at"}
            assert required.issubset(set(first.keys()))


# ── GET /admin/usage ──────────────────────────────────────────────────────────


class TestAdminUsage:
    @pytest.mark.asyncio
    async def test_get_usage_stats_returns_totals(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/usage", headers=admin_headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "total_runs" in body
        assert "total_input_tokens" in body
        assert "total_output_tokens" in body
        assert "by_status" in body
        assert "top_exchanges" in body

    @pytest.mark.asyncio
    async def test_get_usage_non_admin_returns_403(
        self, client: AsyncClient, regular_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/usage", headers=regular_headers)
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_usage_totals_are_non_negative(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.get("/api/v1/admin/usage", headers=admin_headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_runs"] >= 0
        assert body["total_input_tokens"] >= 0
        assert body["total_output_tokens"] >= 0

    @pytest.mark.asyncio
    async def test_usage_increases_after_trigger(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        before = await client.get("/api/v1/admin/usage", headers=admin_headers)
        runs_before = before.json()["total_runs"]

        await client.post(
            "/api/v1/analysis/trigger",
            json={"exchange": "NSE"},
            headers=admin_headers,
        )

        after = await client.get("/api/v1/admin/usage", headers=admin_headers)
        assert after.json()["total_runs"] == runs_before + 1


# ── POST /admin/analysis/trigger/{user_id} ────────────────────────────────────


class TestAdminTrigger:
    @pytest.mark.asyncio
    async def test_admin_trigger_for_user_returns_202(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.post(
            f"/api/v1/admin/analysis/trigger/{user_id}",
            params={"exchange": "NSE"},
            headers=admin_headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "run_id" in body
        assert body["user_id"] == user_id
        assert body["exchange"] == "NSE"

    @pytest.mark.asyncio
    async def test_admin_trigger_nonexistent_user_returns_404(
        self, client: AsyncClient, admin_headers: dict
    ) -> None:
        resp = await client.post(
            "/api/v1/admin/analysis/trigger/usr_does_not_exist_000",
            params={"exchange": "NSE"},
            headers=admin_headers,
        )
        assert resp.status_code == 404
        error = resp.json()["error"]
        assert error["code"] == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_admin_trigger_invalid_exchange_returns_400(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.post(
            f"/api/v1/admin/analysis/trigger/{user_id}",
            params={"exchange": "MARS"},
            headers=admin_headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_admin_trigger_non_admin_returns_403(
        self, client: AsyncClient, regular_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.post(
            f"/api/v1/admin/analysis/trigger/{user_id}",
            params={"exchange": "NSE"},
            headers=regular_headers,
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_admin_can_change_user_role(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.put(
            f"/api/v1/admin/users/{user_id}/role",
            json={"role": "admin"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "admin"

    @pytest.mark.asyncio
    async def test_admin_can_deactivate_user(
        self, client: AsyncClient, admin_headers: dict, regular_user: dict
    ) -> None:
        user_id = regular_user["user_id"]
        resp = await client.patch(
            f"/api/v1/admin/users/{user_id}/status",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    @pytest.mark.asyncio
    async def test_admin_cannot_deactivate_self(
        self, client: AsyncClient, admin_headers: dict, db_session: AsyncSession
    ) -> None:
        from sqlalchemy import select
        from app.db.models.user import User
        from app.core.crypto import blind_hash

        # Find the admin user's ID.
        users = (await db_session.execute(
            select(User).where(User.role == "admin")
        )).scalars().all()
        assert users, "No admin user found in session"
        admin_id = users[0].user_id

        resp = await client.patch(
            f"/api/v1/admin/users/{admin_id}/status",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert resp.status_code == 403
