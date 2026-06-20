"""Regression tests: performance tracking endpoints.

Tests GET /api/v1/performance/summary and /history.
Because performance records depend on completed analysis runs, we seed
data directly via the ORM rather than running a full pipeline.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

VALID_PASSWORD = "S3cure!Passw0rd123"


# ── Helpers ───────────────────────────────────────────────────────────────────


async def _register_and_get_headers(client: AsyncClient, email: str) -> dict[str, str]:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Perf User"},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _seed_performance_data(
    client: AsyncClient,
    db_session: AsyncSession,
    email: str,
) -> tuple[dict[str, str], str]:
    """Register a user, create an analysis run, and seed performance records.

    Returns (headers, run_id).
    """
    from app.core.crypto import blind_hash
    from sqlalchemy import select
    from app.db.models.user import User
    from app.db.models.analysis import AnalysisRun
    from app.db.models.performance import RecommendationPerformance
    from app.core.ids import new_id

    headers = await _register_and_get_headers(client, email)

    # Find the user.
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    user_data = login_resp.json()["user"]
    user_id = user_data["user_id"]

    # Create a completed analysis run.
    run_id = new_id("run")
    run = AnalysisRun(
        run_id=run_id,
        user_id=user_id,
        exchange="NSE",
        status="completed",
        created_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(run)
    await db_session.flush()

    # Seed performance records across horizons.
    records = [
        # 1-week horizon: 2 profitable, 1 not
        RecommendationPerformance(
            id=new_id("perf"),
            run_id=run_id,
            ticker="RELIANCE",
            exchange="NSE",
            action="Buy",
            entry_price=2500.0,
            horizon="1w",
            current_price=2600.0,
            return_pct=4.0,
            is_profitable=True,
            tracked_at=datetime.now(timezone.utc),
        ),
        RecommendationPerformance(
            id=new_id("perf"),
            run_id=run_id,
            ticker="TCS",
            exchange="NSE",
            action="Buy",
            entry_price=3500.0,
            horizon="1w",
            current_price=3600.0,
            return_pct=2.86,
            is_profitable=True,
            tracked_at=datetime.now(timezone.utc),
        ),
        RecommendationPerformance(
            id=new_id("perf"),
            run_id=run_id,
            ticker="INFY",
            exchange="NSE",
            action="Hold",
            entry_price=1500.0,
            horizon="1w",
            current_price=1450.0,
            return_pct=-3.33,
            is_profitable=False,
            tracked_at=datetime.now(timezone.utc),
        ),
        # 1-month horizon: 1 record
        RecommendationPerformance(
            id=new_id("perf"),
            run_id=run_id,
            ticker="HDFC",
            exchange="NSE",
            action="Buy",
            entry_price=1700.0,
            horizon="1m",
            current_price=1850.0,
            return_pct=8.82,
            is_profitable=True,
            tracked_at=datetime.now(timezone.utc),
        ),
    ]
    for rec in records:
        db_session.add(rec)
    await db_session.flush()

    return headers, run_id


# ── GET /performance/summary ──────────────────────────────────────────────────


class TestPerformanceSummary:
    @pytest.mark.asyncio
    async def test_summary_empty_when_no_data(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "perf_empty@example.com")
        resp = await client.get("/api/v1/performance/summary", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "by_horizon" in body
        assert body["by_horizon"] == {}

    @pytest.mark.asyncio
    async def test_summary_returns_by_horizon(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_summary@example.com"
        )
        resp = await client.get("/api/v1/performance/summary", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "by_horizon" in body
        by_horizon = body["by_horizon"]
        # We seeded 1w and 1m records.
        assert "1w" in by_horizon
        assert "1m" in by_horizon

    @pytest.mark.asyncio
    async def test_summary_1w_hit_rate_calculation(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_hitrate@example.com"
        )
        resp = await client.get("/api/v1/performance/summary", headers=headers)
        body = resp.json()["by_horizon"]
        week = body["1w"]
        # 2 profitable out of 3 total = 66.67% hit rate.
        assert week["total"] == 3
        assert week["profitable"] == 2
        assert week["hit_rate_pct"] is not None
        assert abs(week["hit_rate_pct"] - 66.67) < 1.0

    @pytest.mark.asyncio
    async def test_summary_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/performance/summary")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_summary_user_isolation(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Performance data from User A must not appear in User B's summary."""
        await _seed_performance_data(client, db_session, "perf_iso_a@example.com")
        headers_b = await _register_and_get_headers(client, "perf_iso_b@example.com")

        resp = await client.get("/api/v1/performance/summary", headers=headers_b)
        assert resp.status_code == 200
        assert resp.json()["by_horizon"] == {}

    @pytest.mark.asyncio
    async def test_summary_response_schema(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_schema@example.com"
        )
        resp = await client.get("/api/v1/performance/summary", headers=headers)
        body = resp.json()["by_horizon"]
        for horizon, data in body.items():
            assert "total" in data
            assert "profitable" in data
            assert "hit_rate_pct" in data
            assert "avg_return_pct" in data


# ── GET /performance/history ──────────────────────────────────────────────────


class TestPerformanceHistory:
    @pytest.mark.asyncio
    async def test_history_with_1w_horizon(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_hist_1w@example.com"
        )
        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1w"},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "items" in body
        assert "total" in body
        assert body["total"] == 3  # 3 × 1w records seeded
        assert body["horizon"] == "1w"

    @pytest.mark.asyncio
    async def test_history_with_1m_horizon(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_hist_1m@example.com"
        )
        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1m"},
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1  # 1 × 1m record seeded
        assert body["horizon"] == "1m"

    @pytest.mark.asyncio
    async def test_history_defaults_to_1m(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_default@example.com"
        )
        resp = await client.get("/api/v1/performance/history", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["horizon"] == "1m"

    @pytest.mark.asyncio
    async def test_history_empty_for_unrecognised_horizon(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_badhor@example.com"
        )
        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "5y"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    @pytest.mark.asyncio
    async def test_history_pagination(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_page@example.com"
        )
        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1w", "limit": 2, "page": 1},
            headers=headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["items"]) <= 2

        # Page 2 with limit=2 should have at most 1 item (3 total).
        resp_p2 = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1w", "limit": 2, "page": 2},
            headers=headers,
        )
        assert resp_p2.status_code == 200
        p2_body = resp_p2.json()
        assert len(p2_body["items"]) <= 2

    @pytest.mark.asyncio
    async def test_history_item_schema(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        headers, _ = await _seed_performance_data(
            client, db_session, "perf_item_schema@example.com"
        )
        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1w"},
            headers=headers,
        )
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) > 0
        first = items[0]
        required = {"id", "run_id", "ticker", "exchange", "action", "horizon"}
        assert required.issubset(set(first.keys()))

    @pytest.mark.asyncio
    async def test_history_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/performance/history")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_history_user_isolation(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Performance history of User A must not be visible to User B."""
        await _seed_performance_data(client, db_session, "perf_hist_iso_a@example.com")
        headers_b = await _register_and_get_headers(client, "perf_hist_iso_b@example.com")

        resp = await client.get(
            "/api/v1/performance/history",
            params={"horizon": "1w"},
            headers=headers_b,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
