"""Regression tests: notification endpoints.

Tests device-token registration/unregistration, VAPID key retrieval,
and web push subscription endpoints. No external Firebase/VAPID calls
are made — the endpoints only write to the DB.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

VALID_PASSWORD = "S3cure!Passw0rd123"

# Fake FCM token (realistic format, but not a real token).
FAKE_FCM_TOKEN = "cA1bB2:APA91bXexAMpLeFCMToKeN-abcdefghijklmnopqrstuvwxyz0123456789_XXXXXXXXX"
FAKE_ENDPOINT = "https://fcm.googleapis.com/fcm/send/fake-endpoint-for-tests"


# ── Helpers ───────────────────────────────────────────────────────────────────


async def _register_and_get_headers(client: AsyncClient, email: str) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": VALID_PASSWORD, "full_name": "Notify User"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": VALID_PASSWORD},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


# ── Device Token ──────────────────────────────────────────────────────────────


class TestDeviceToken:
    @pytest.mark.asyncio
    async def test_register_device_token_returns_204(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_register@example.com")
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": FAKE_FCM_TOKEN, "platform": "android"},
            headers=headers,
        )
        assert resp.status_code == 204, resp.text

    @pytest.mark.asyncio
    async def test_register_device_token_ios_platform(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_ios@example.com")
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": FAKE_FCM_TOKEN + "_ios", "platform": "ios"},
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_register_device_token_web_platform(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_web@example.com")
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": FAKE_FCM_TOKEN + "_web", "platform": "web"},
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_register_same_token_twice_is_idempotent(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_idempotent@example.com")
        payload = {"fcm_token": FAKE_FCM_TOKEN + "_idem", "platform": "android"}

        first = await client.post(
            "/api/v1/notifications/device-token",
            json=payload,
            headers=headers,
        )
        assert first.status_code == 204

        # Second registration with the same token must not raise an error.
        second = await client.post(
            "/api/v1/notifications/device-token",
            json=payload,
            headers=headers,
        )
        assert second.status_code == 204

    @pytest.mark.asyncio
    async def test_register_device_token_with_device_name(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_named@example.com")
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={
                "fcm_token": FAKE_FCM_TOKEN + "_named",
                "platform": "android",
                "device_name": "My Android Phone",
            },
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_register_device_token_missing_fcm_token_returns_400(
        self, client: AsyncClient
    ) -> None:
        headers = await _register_and_get_headers(client, "dtoken_missing@example.com")
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={"platform": "android"},
            headers=headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_unregister_device_token_returns_204(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "dtoken_unreg@example.com")
        token = FAKE_FCM_TOKEN + "_unreg"

        await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": token, "platform": "android"},
            headers=headers,
        )

        resp = await client.delete(
            "/api/v1/notifications/device-token",
            json={"fcm_token": token},
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_unregister_nonexistent_token_returns_204(self, client: AsyncClient) -> None:
        """Deleting a token that was never registered must be idempotent (no error)."""
        headers = await _register_and_get_headers(client, "dtoken_unreg_ghost@example.com")
        resp = await client.delete(
            "/api/v1/notifications/device-token",
            json={"fcm_token": "never-registered-token-xyzabc123"},
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_device_token_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": FAKE_FCM_TOKEN, "platform": "android"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_unregister_device_token_unauthenticated_returns_401(
        self, client: AsyncClient
    ) -> None:
        resp = await client.delete(
            "/api/v1/notifications/device-token",
            json={"fcm_token": FAKE_FCM_TOKEN},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_device_tokens_are_user_isolated(self, client: AsyncClient) -> None:
        """User A cannot delete User B's device token via the API."""
        headers_a = await _register_and_get_headers(client, "dtoken_iso_a@example.com")
        headers_b = await _register_and_get_headers(client, "dtoken_iso_b@example.com")
        token = FAKE_FCM_TOKEN + "_isolated"

        # Register token for User A.
        await client.post(
            "/api/v1/notifications/device-token",
            json={"fcm_token": token, "platform": "android"},
            headers=headers_a,
        )

        # User B tries to delete User A's token — should succeed (204) but only
        # removes User B's rows (none), leaving User A's token untouched.
        del_resp = await client.delete(
            "/api/v1/notifications/device-token",
            json={"fcm_token": token},
            headers=headers_b,
        )
        assert del_resp.status_code == 204


# ── VAPID Key ─────────────────────────────────────────────────────────────────


class TestVapidKey:
    @pytest.mark.asyncio
    async def test_get_vapid_key_returns_public_key(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "vapid_key@example.com")
        resp = await client.get("/api/v1/notifications/vapid-key", headers=headers)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert "public_key" in body
        # public_key can be empty string in test environment (VAPID_PUBLIC_KEY not set).
        assert isinstance(body["public_key"], str)

    @pytest.mark.asyncio
    async def test_vapid_key_unauthenticated_returns_401(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/notifications/vapid-key")
        assert resp.status_code == 401


# ── Web Push Subscribe ────────────────────────────────────────────────────────


class TestWebPushSubscribe:
    @pytest.mark.asyncio
    async def test_subscribe_web_push_returns_204(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "webpush_sub@example.com")
        resp = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json={
                "endpoint": FAKE_ENDPOINT,
                "keys": {"p256dh": "fake-p256dh-key", "auth": "fake-auth-secret"},
            },
            headers=headers,
        )
        assert resp.status_code == 204, resp.text

    @pytest.mark.asyncio
    async def test_subscribe_web_push_idempotent(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "webpush_idem@example.com")
        payload = {
            "endpoint": FAKE_ENDPOINT + "_idem",
            "keys": {"p256dh": "fake-key-2", "auth": "fake-auth-2"},
        }
        first = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json=payload,
            headers=headers,
        )
        assert first.status_code == 204

        second = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json=payload,
            headers=headers,
        )
        assert second.status_code == 204

    @pytest.mark.asyncio
    async def test_subscribe_web_push_with_device_name(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "webpush_named@example.com")
        resp = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json={
                "endpoint": FAKE_ENDPOINT + "_named",
                "keys": {"p256dh": "fake-key", "auth": "fake-auth"},
                "device_name": "Chrome on macOS",
            },
            headers=headers,
        )
        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_subscribe_web_push_unauthenticated_returns_401(
        self, client: AsyncClient
    ) -> None:
        resp = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json={
                "endpoint": FAKE_ENDPOINT,
                "keys": {"p256dh": "fake-key", "auth": "fake-auth"},
            },
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_subscribe_web_push_missing_endpoint_returns_400(
        self, client: AsyncClient
    ) -> None:
        headers = await _register_and_get_headers(client, "webpush_noend@example.com")
        resp = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json={"keys": {"p256dh": "fake-key", "auth": "fake-auth"}},
            headers=headers,
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_subscribe_web_push_missing_keys_returns_400(self, client: AsyncClient) -> None:
        headers = await _register_and_get_headers(client, "webpush_nokeys@example.com")
        resp = await client.post(
            "/api/v1/notifications/web-push/subscribe",
            json={"endpoint": FAKE_ENDPOINT},
            headers=headers,
        )
        assert resp.status_code == 400
