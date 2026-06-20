"""WebSocket endpoints for real-time pipeline progress.

The analysis Celery task publishes step events to Redis pub/sub channel
``pipeline:{run_id}``. This endpoint subscribes and forwards events to the
browser/mobile client until the run is complete or the client disconnects.

Event shape published by tasks:
    {"type": "step_update", "step": "<name>", "status": "running"|"complete"|"failed"}
    {"type": "run_complete", "status": "completed"|"failed"}
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.jwt import decode_access_token
from app.core.logging import get_logger
from app.db.redis import get_redis

router = APIRouter()
log = get_logger(__name__)

_TIMEOUT_SECONDS = 600  # auto-close after 10 minutes max


@router.websocket("/pipeline/{run_id}")
async def pipeline_progress(websocket: WebSocket, run_id: str, token: str | None = None) -> None:
    """Stream pipeline step events for a specific run to the client."""
    # Authenticate via query-param token (WS cannot set Authorization header).
    user_id: str | None = None
    if token:
        try:
            payload = decode_access_token(token)
            user_id = payload.get("sub")
        except Exception:
            await websocket.close(code=4001, reason="Invalid token")
            return

    await websocket.accept()
    log.info("ws_pipeline_connected", run_id=run_id, user_id=user_id)

    redis = get_redis()
    channel = f"pipeline:{run_id}"

    async def _subscribe() -> None:
        async with redis.pubsub() as pubsub:
            await pubsub.subscribe(channel)
            try:
                async for message in pubsub.listen():
                    if message["type"] != "message":
                        continue
                    data = message["data"]
                    if isinstance(data, bytes):
                        data = data.decode()
                    await websocket.send_text(data)
                    # Close cleanly once the run finishes.
                    try:
                        event = json.loads(data)
                        if event.get("type") == "run_complete":
                            break
                    except (json.JSONDecodeError, AttributeError):
                        pass
            except WebSocketDisconnect:
                pass

    try:
        await asyncio.wait_for(_subscribe(), timeout=_TIMEOUT_SECONDS)
    except (asyncio.TimeoutError, WebSocketDisconnect):
        pass
    finally:
        try:
            await websocket.close()
        except Exception:  # noqa: BLE001
            pass
        log.info("ws_pipeline_closed", run_id=run_id)
