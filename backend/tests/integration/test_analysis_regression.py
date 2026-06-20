"""Regression tests: analysis pipeline endpoints.

Tests /api/v1/analysis/trigger, /history, /latest, and /{run_id}.
Celery is not started in tests; the trigger endpoint handles the missing
broker gracefully (falls back to create_task which is a no-op in tests).
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

VALID_PASSWORD = "S3cure!Passw0rd123"


# ── Helpers ───────────────────────────────────────────────────────────────────


async def _register_and_get_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Analysis User"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _trigger_run(
    client: AsyncClient,
    headers: dict[str, str],
    exchange: str = "NSE",
) -> str:
    """Trigger a run and return the run_id."""
    resp = await client.post(
        "/api/v1/analysis/trigger",
        json={"exchange": exchange},
        headers=headers,
    )
    assert resp.status_code == 202, f"Trigger failed: {resp.text}"
    return resp.json()["run_id"]


# ── POST /analysis/trigger ────────────────────────────────────────────────────


class TestAnalysisTrigger:
    @pytest.mark.asyncio
    async def test_trigger_returns_run_id(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_basic@example.com")
        resp = await client.post(
            "/api/v1/analysis/trigger",
            json={"exchange": "NSE"},
            headers=headers,
        )
        assert resp.status_code == 202, resp.text
        body = resp.json()
        assert "run_id" in body
        assert body["run_id"].startswith("run_")

    @pytest.mark.asyncio
    async def test_trigger_nse_exchange(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_nse@example.com")
        run_id = await _trigger_run(client, headers, "NSE")
        assert run_id

    @pytest.mark.asyncio
    async def test_trigger_bse_exchange(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_bse@example.com")
        run_id = await _trigger_run(client, headers, "BSE")
        assert run_id

    @pytest.mark.asyncio
    async def test_trigger_nyse_exchange(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_nyse@example.com")
        run_id = await _trigger_run(client, headers, "NYSE")
        assert run_id

    @pytest.mark.asyncio
    async def test_trigger_unsupported_exchange_returns_400(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_badex@example.com")
        resp = await client.post(
            "/api/v1/analysis/trigger",
            json={"exchange": "MOON"},
            headers=headers,
        )
        assert resp.status_code == 400
        error = resp.json()["error"]
        assert error["code"] == "VALIDATION_ERROR"

    @pytest.mark.asyncio
    async def test_trigger_without_exchange_returns_400(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_noex@example.com")
        resp = await client.post(
            "/api/v1/analysis/trigger",
            json={},
            headers=headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_trigger_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.post(
            "/api/v1/analysis/trigger",
            json={"exchange": "NSE"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_trigger_multiple_runs_returns_different_ids(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "trigger_multi@example.com")
        id1 = await _trigger_run(client, headers, "NSE")
        id2 = await _trigger_run(client, headers, "NSE")
        assert id1 != id2


# ── GET /analysis/history ─────────────────────────────────────────────────────


class TestAnalysisHistory:
    @pytest.mark.asyncio
    async def test_history_returns_paginated_list(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "history_basic@example.com")
        # Trigger a couple of runs first.
        await _trigger_run(client, headers, "NSE")
        await _trigger_run(client, headers, "BSE")

        resp = await client.get("/api/v1/analysis/history", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert "page" in body
        assert body["total"] >= 2
        assert body["page"] == 1

    @pytest.mark.asyncio
    async def test_history_empty_for_new_user(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "history_empty@example.com")
        resp = await client.get("/api/v1/analysis/history", headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["items"] == []

    @pytest.mark.asyncio
    async def test_history_page_2(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "history_page2@example.com")
        # Trigger 3 runs.
        for exchange in ["NSE", "BSE", "NYSE"]:
            await _trigger_run(client, headers, exchange)

        resp = await client.get(
            "/api/v1/analysis/history",
            params={"page": 2, "limit": 2},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["page"] == 2
        assert len(body["items"]) <= 2

    @pytest.mark.asyncio
    async def test_history_limit_parameter(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "history_limit@example.com")
        for exchange in ["NSE", "BSE", "NYSE"]:
            await _trigger_run(client, headers, exchange)

        resp = await client.get(
            "/api/v1/analysis/history",
            params={"limit": 2},
            headers=headers,
        )
        assert resp.status_code == 200
        assert len(resp.json()["items"]) <= 2

    @pytest.mark.asyncio
    async def test_history_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/analysis/history")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_history_user_isolation(self, client: AsyncClient) -> None:
        """User A's runs must not appear in User B's history."""
        headers_a = await _register_and_get_headers(client, "history_isolation_a@example.com")
        headers_b = await _register_and_get_headers(client, "history_isolation_b@example.com")

        await _trigger_run(client, headers_a, "NSE")

        resp_b = await client.get("/api/v1/analysis/history", headers=headers_b)
        assert resp_b.status_code == 200
        assert resp_b.json()["total"] == 0

    @pytest.mark.asyncio
    async def test_history_run_schema(self, client: AsyncClient) -> None:
        """Each item in the list should have the expected schema fields."""
        headers = await _register_and_get_headers(client, "history_schema@example.com")
        await _trigger_run(client, headers, "NSE")

        resp = await client.get("/api/v1/analysis/history", headers=headers)
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) >= 1
        first = items[0]
        assert "run_id" in first
        assert "exchange" in first
        assert "status" in first
        assert "created_at" in first


# ── GET /analysis/{run_id} ────────────────────────────────────────────────────


class TestAnalysisById:
    @pytest.mark.asyncio
    async def test_get_by_run_id(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "byid_basic@example.com")
        run_id = await _trigger_run(client, headers, "NSE")

        resp = await client.get(f"/api/v1/analysis/{run_id}", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["run_id"] == run_id
        assert body["exchange"] == "NSE"
        assert body["status"] in ("pending", "running", "completed", "failed")

    @pytest.mark.asyncio
    async def test_get_nonexistent_run_returns_404(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "byid_notfound@example.com")
        resp = await client.get("/api/v1/analysis/run_does_not_exist_000", headers=headers)
        assert resp.status_code == 404
        error = resp.json()["error"]
        assert error["code"] == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_get_another_users_run_returns_404(self, client: AsyncClient) -> None:
        """User B should not be able to access User A's run."""
        headers_a = await _register_and_get_headers(client, "byid_user_a@example.com")
        headers_b = await _register_and_get_headers(client, "byid_user_b@example.com")

        run_id = await _trigger_run(client, headers_a, "NSE")

        resp = await client.get(f"/api/v1/analysis/{run_id}", headers=headers_b)
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_run_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/analysis/run_fake_id")
        assert resp.status_code == 401


# ── GET /analysis/latest ──────────────────────────────────────────────────────


class TestAnalysisLatest:
    @pytest.mark.asyncio
    async def test_latest_returns_most_recent_run(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "latest_basic@example.com")
        run_id = await _trigger_run(client, headers, "NSE")

        resp = await client.get("/api/v1/analysis/latest", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["run_id"] == run_id

    @pytest.mark.asyncio
    async def test_latest_with_exchange_filter(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "latest_filter@example.com")
        nse_run = await _trigger_run(client, headers, "NSE")
        _bse_run = await _trigger_run(client, headers, "BSE")

        # Latest for NSE should be the NSE run.
        resp = await client.get(
            "/api/v1/analysis/latest",
            params={"exchange": "NSE"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["exchange"] == "NSE"
        assert resp.json()["run_id"] == nse_run

    @pytest.mark.asyncio
    async def test_latest_no_runs_returns_404(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "latest_empty@example.com")
        resp = await client.get("/api/v1/analysis/latest", headers=headers)
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_latest_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/analysis/latest")
        assert resp.status_code == 401
