"""Notification service: email (SendGrid) + mobile push (FCM).

All methods fail-open: a notification failure never breaks an analysis run.
Keys are optional — if not configured the relevant channel is silently skipped.
"""

from __future__ import annotations

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger(__name__)

# ── Email (SendGrid) ──────────────────────────────────────────────────────────

_EMAIL_TEMPLATE = """\
<!DOCTYPE html>
<html>
<body style="font-family:Inter,sans-serif;background:#0F172A;color:#F1F5F9;padding:32px;">
  <div style="max-width:600px;margin:0 auto;">
    <h2 style="color:#0EA5E9;">📊 MarketAI Daily Analysis — {{ exchange }}</h2>
    <p style="color:#94A3B8;">{{ analysis_date }} · {{ market_regime }}</p>
    <p>{{ macro_summary }}</p>
    <h3 style="color:#0EA5E9;">Top 10 Recommendations</h3>
    <table style="width:100%;border-collapse:collapse;">
      <tr style="background:#1E293B;">
        <th style="padding:8px;text-align:left;color:#94A3B8;">#</th>
        <th style="padding:8px;text-align:left;color:#94A3B8;">Ticker</th>
        <th style="padding:8px;text-align:left;color:#94A3B8;">Action</th>
        <th style="padding:8px;text-align:left;color:#94A3B8;">Confidence</th>
        <th style="padding:8px;text-align:left;color:#94A3B8;">Risk</th>
        <th style="padding:8px;text-align:right;color:#94A3B8;">1M Target</th>
      </tr>
      {% for p in top_10 %}
      <tr style="border-bottom:1px solid #334155;">
        <td style="padding:8px;color:#94A3B8;">{{ loop.index }}</td>
        <td style="padding:8px;font-family:monospace;font-weight:700;">{{ p.ticker }}</td>
        <td style="padding:8px;color:{% if p.action == 'Buy' %}#22C55E{% elif p.action == 'Avoid' %}#EF4444{% else %}#F59E0B{% endif %};">{{ p.action }}</td>
        <td style="padding:8px;">{{ p.confidence }}%</td>
        <td style="padding:8px;color:{% if p.risk_level == 'Low' %}#22C55E{% elif p.risk_level == 'High' %}#EF4444{% else %}#F59E0B{% endif %};">{{ p.risk_level }}</td>
        <td style="padding:8px;text-align:right;font-family:monospace;">{% if p.price_target_1m %}{{ p.currency }} {{ "%.2f"|format(p.price_target_1m) }}{% else %}—{% endif %}</td>
      </tr>
      {% endfor %}
    </table>
    <p style="color:#64748B;font-size:12px;margin-top:24px;">
      AI-generated for informational purposes only. Not financial advice.
    </p>
  </div>
</body>
</html>
"""


async def _send_email(to_email: str, subject: str, html_body: str) -> None:
    if not settings.SENDGRID_API_KEY:
        log.debug("sendgrid_not_configured_skipping_email")
        return
    try:
        import sendgrid  # noqa: PLC0415
        from sendgrid.helpers.mail import Mail  # noqa: PLC0415

        sg = sendgrid.SendGridAPIClient(api_key=settings.SENDGRID_API_KEY)
        message = Mail(
            from_email=(settings.SENDGRID_FROM_EMAIL, settings.SENDGRID_FROM_NAME),
            to_emails=to_email,
            subject=subject,
            html_content=html_body,
        )
        import asyncio  # noqa: PLC0415
        response = await asyncio.to_thread(sg.send, message)
        log.info("email_sent", to=to_email, status=response.status_code)
    except Exception as exc:  # noqa: BLE001
        log.warning("email_send_failed", to=to_email, error=str(exc))


# ── SMS (Twilio) ─────────────────────────────────────────────────────────────


async def _send_sms(to_number: str, body: str) -> None:
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER):
        log.debug("twilio_not_configured_skipping_sms")
        return
    try:
        import asyncio  # noqa: PLC0415
        from twilio.rest import Client  # noqa: PLC0415

        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        msg = await asyncio.to_thread(
            client.messages.create,
            body=body,
            from_=settings.TWILIO_FROM_NUMBER,
            to=to_number,
        )
        log.info("sms_sent", sid=msg.sid)
    except Exception as exc:  # noqa: BLE001
        log.warning("sms_send_failed", error=str(exc))


# ── FCM push (Firebase Admin) ─────────────────────────────────────────────────

async def _send_fcm_push(
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> None:
    if not settings.FIREBASE_CREDENTIALS:
        log.debug("firebase_not_configured_skipping_push")
        return
    try:
        import json  # noqa: PLC0415
        import asyncio  # noqa: PLC0415
        import firebase_admin  # noqa: PLC0415
        from firebase_admin import credentials, messaging  # noqa: PLC0415

        if not firebase_admin._apps:
            cred_data = json.loads(settings.FIREBASE_CREDENTIALS)
            cred = credentials.Certificate(cred_data)
            firebase_admin.initialize_app(cred)

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data=data or {},
            topic="analysis_complete",  # devices subscribe to this topic
        )
        response = await asyncio.to_thread(messaging.send, message)
        log.info("fcm_push_sent", message_id=response)
    except Exception as exc:  # noqa: BLE001
        log.warning("fcm_push_failed", error=str(exc))


# ── Per-device multicast push ─────────────────────────────────────────────────


async def _send_multicast_to_user(
    user_id: str,
    title: str,
    body: str,
    data: dict[str, str] | None = None,
) -> None:
    """Send an FCM multicast message to all registered devices for a user."""
    if not settings.FIREBASE_CREDENTIALS:
        return
    try:
        import asyncio  # noqa: PLC0415
        import json  # noqa: PLC0415

        import firebase_admin  # noqa: PLC0415
        from firebase_admin import credentials, messaging  # noqa: PLC0415
        from sqlalchemy import select  # noqa: PLC0415

        from app.db.models.device_token import DevicePushToken  # noqa: PLC0415
        from app.db.postgres import AsyncSessionLocal  # noqa: PLC0415

        async with AsyncSessionLocal() as db:
            tokens = (
                await db.execute(
                    select(DevicePushToken.fcm_token).where(
                        DevicePushToken.user_id == user_id
                    )
                )
            ).scalars().all()

        if not tokens:
            return

        if not firebase_admin._apps:
            cred_data = json.loads(settings.FIREBASE_CREDENTIALS)
            cred = credentials.Certificate(cred_data)
            firebase_admin.initialize_app(cred)

        message = messaging.MulticastMessage(
            notification=messaging.Notification(title=title, body=body),
            tokens=list(tokens),
            data=data or {},
        )
        response = await asyncio.to_thread(messaging.send_each_for_multicast, message)
        log.info(
            "fcm_multicast_sent",
            user_id=user_id,
            success_count=response.success_count,
            failure_count=response.failure_count,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("fcm_multicast_failed", user_id=user_id, error=str(exc))


# ── Public interface ──────────────────────────────────────────────────────────

async def send_analysis_notifications(
    *,
    user_id: str,
    run_id: str,
    exchange: str,
    top_10: list[dict],
    user_settings: object,
) -> None:
    """Fire all enabled notification channels for a completed analysis run."""
    from jinja2 import Template  # noqa: PLC0415
    from sqlalchemy import select  # noqa: PLC0415
    from app.db.models.user import User  # noqa: PLC0415
    from app.db.postgres import AsyncSessionLocal  # noqa: PLC0415
    from app.services.auth_service import AuthService  # noqa: PLC0415
    from datetime import date  # noqa: PLC0415

    notify_email = getattr(user_settings, "notify_email", False)
    notify_mobile_push = getattr(user_settings, "notify_mobile_push", False)
    notify_sms = getattr(user_settings, "notify_sms", False)
    phone_number = getattr(user_settings, "phone_number", None)

    if not notify_email and not notify_mobile_push and not notify_sms:
        return

    async with AsyncSessionLocal() as db:
        user: User | None = await db.get(User, user_id)
        if not user:
            return
        try:
            email = AuthService.decrypt_user_email(user)
        except Exception:
            email = None

    top_buy = next((p for p in top_10 if p.get("action") == "Buy"), top_10[0] if top_10 else None)
    analysis_date = date.today().isoformat()

    if notify_email and email:
        tmpl = Template(_EMAIL_TEMPLATE)
        html = tmpl.render(
            exchange=exchange,
            analysis_date=analysis_date,
            market_regime="Neutral",
            macro_summary=f"Top {len(top_10)} stock recommendations for {exchange}.",
            top_10=[type("P", (), p)() for p in top_10],
        )
        subject = f"MarketAI: {exchange} — {len(top_10)} recommendations ({analysis_date})"
        await _send_email(email, subject, html)

    if notify_mobile_push and top_buy:
        ticker = top_buy.get("ticker", "")
        action = top_buy.get("action", "")
        confidence = top_buy.get("confidence", 0)
        push_data = {"run_id": run_id, "exchange": exchange, "ticker": ticker}

        # Broadcast to the general FCM topic (legacy fallback).
        await _send_fcm_push(
            title=f"📊 {exchange} Analysis Ready",
            body=f"Top pick: {ticker} — {action} ({confidence}% confidence). Tap to view.",
            data=push_data,
        )

        # Also send a targeted multicast to all registered devices for this user.
        await _send_multicast_to_user(
            user_id=user_id,
            title=f"📊 {exchange} Analysis Ready",
            body=f"Top pick: {ticker} — {action} ({confidence}% confidence). Tap to view.",
            data=push_data,
        )

    if notify_sms and phone_number and top_buy:
        ticker = top_buy.get("ticker", "")
        action = top_buy.get("action", "")
        confidence = top_buy.get("confidence", 0)
        sms_body = (
            f"MarketAI | {exchange} analysis ready ({analysis_date})\n"
            f"Top pick: {ticker} — {action} ({confidence}% confidence)\n"
            f"View full report in the app."
        )
        await _send_sms(phone_number, sms_body)
