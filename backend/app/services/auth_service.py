"""Authentication business logic: registration, login, token rotation, lockout.

PII (email, name) is encrypted at rest; a blind HMAC hash of the email is used
for lookups. Account lockout state is tracked in Redis with a TTL.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.crypto import (
    blind_hash,
    decrypt_field,
    encrypt_field,
    hash_password,
    sha256_hex,
    verify_password,
)
from app.core.exceptions import (
    AccountLockedError,
    ConflictError,
    UnauthorizedError,
)
from app.core.jwt import create_access_token, generate_refresh_token
from app.core.logging import get_logger
from app.db.models.settings import UserSettings
from app.db.models.user import RefreshToken, User
from app.db.redis import get_redis

log = get_logger(__name__)

_FAILED_PREFIX = "auth:failed:"
_LOCK_PREFIX = "auth:lock:"


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.redis = get_redis()

    # ── Registration ─────────────────────────────────────────────

    async def register(self, email: str, password: str, full_name: str) -> User:
        email_hash = blind_hash(email)
        existing = await self.db.scalar(
            select(User).where(User.email_hash == email_hash)
        )
        if existing is not None:
            raise ConflictError("An account with this email already exists.")

        user = User(
            email_encrypted=encrypt_field(email),
            email_hash=email_hash,
            full_name_encrypted=encrypt_field(full_name),
            password_hash=hash_password(password),
            role="user",
            email_verified=False,
        )
        user.settings = UserSettings(user_id=user.user_id)
        self.db.add(user)
        await self.db.flush()
        log.info("user_registered", user_id=user.user_id)
        return user

    # ── Login ────────────────────────────────────────────────────

    async def authenticate(
        self,
        email: str,
        password: str,
        *,
        device_name: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[User, str, str]:
        email_hash = blind_hash(email)

        if await self._is_locked(email_hash):
            raise AccountLockedError()

        user = await self.db.scalar(select(User).where(User.email_hash == email_hash))

        # Constant-time-ish failure: always run a hash verify to avoid leaking
        # whether the account exists via timing.
        valid = False
        if user is not None and user.password_hash is not None:
            valid = verify_password(password, user.password_hash)
        else:
            verify_password(password, hash_password("dummy-placeholder-value"))

        if not valid or user is None:
            await self._record_failure(email_hash)
            raise UnauthorizedError("Invalid email or password.")

        if not user.is_active:
            raise UnauthorizedError("Account is disabled.")

        await self._clear_failures(email_hash)
        user.last_login_at = datetime.now(timezone.utc)

        access_token = create_access_token(user.user_id, user.role)
        refresh_token = await self._issue_refresh_token(
            user, device_name=device_name, ip_address=ip_address, user_agent=user_agent
        )
        log.info("user_login", user_id=user.user_id)
        return user, access_token, refresh_token

    # ── Refresh-token rotation ───────────────────────────────────

    async def rotate_refresh_token(self, raw_token: str) -> tuple[User, str, str]:
        token_hash = sha256_hex(raw_token)
        stored = await self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        now = datetime.now(timezone.utc)
        if (
            stored is None
            or stored.revoked_at is not None
            or stored.expires_at <= now
        ):
            # Possible token reuse — revoke all sessions for that user defensively.
            if stored is not None and stored.revoked_at is not None:
                await self._revoke_all_for_user(stored.user_id)
                log.warning("refresh_token_reuse_detected", user_id=stored.user_id)
            raise UnauthorizedError("Invalid or expired refresh token.")

        user = await self.db.get(User, stored.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User not found or inactive.")

        # Rotate: revoke old, issue new.
        stored.revoked_at = now
        access_token = create_access_token(user.user_id, user.role)
        new_refresh = await self._issue_refresh_token(
            user,
            device_name=stored.device_name,
            ip_address=stored.ip_address,
            user_agent=stored.user_agent,
        )
        return user, access_token, new_refresh

    async def logout(self, raw_token: str) -> None:
        token_hash = sha256_hex(raw_token)
        stored = await self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)

    # ── Helpers ──────────────────────────────────────────────────

    async def _issue_refresh_token(
        self,
        user: User,
        *,
        device_name: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> str:
        # Enforce the max-active-sessions cap (REQ-AUTH-005).
        active = await self.db.scalars(
            select(RefreshToken)
            .where(RefreshToken.user_id == user.user_id)
            .where(RefreshToken.revoked_at.is_(None))
            .order_by(RefreshToken.created_at.asc())
        )
        active_list = list(active)
        while len(active_list) >= settings.MAX_SESSIONS_PER_USER:
            oldest = active_list.pop(0)
            oldest.revoked_at = datetime.now(timezone.utc)

        raw_token = generate_refresh_token()
        self.db.add(
            RefreshToken(
                user_id=user.user_id,
                token_hash=sha256_hex(raw_token),
                device_name=device_name,
                ip_address=ip_address,
                user_agent=user_agent,
                expires_at=datetime.now(timezone.utc)
                + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            )
        )
        return raw_token

    async def _revoke_all_for_user(self, user_id: str) -> None:
        tokens = await self.db.scalars(
            select(RefreshToken)
            .where(RefreshToken.user_id == user_id)
            .where(RefreshToken.revoked_at.is_(None))
        )
        now = datetime.now(timezone.utc)
        for token in tokens:
            token.revoked_at = now

    async def _is_locked(self, email_hash: str) -> bool:
        return bool(await self.redis.exists(f"{_LOCK_PREFIX}{email_hash}"))

    async def _record_failure(self, email_hash: str) -> None:
        key = f"{_FAILED_PREFIX}{email_hash}"
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, settings.LOCKOUT_DURATION_MINUTES * 60)
        if count >= settings.MAX_LOGIN_ATTEMPTS:
            await self.redis.setex(
                f"{_LOCK_PREFIX}{email_hash}",
                settings.LOCKOUT_DURATION_MINUTES * 60,
                "1",
            )
            log.warning("account_locked", email_hash=email_hash[:12])

    async def _clear_failures(self, email_hash: str) -> None:
        await self.redis.delete(f"{_FAILED_PREFIX}{email_hash}", f"{_LOCK_PREFIX}{email_hash}")

    @staticmethod
    def decrypt_user_email(user: User) -> str:
        return decrypt_field(user.email_encrypted)

    @staticmethod
    def decrypt_user_name(user: User) -> str | None:
        if user.full_name_encrypted is None:
            return None
        return decrypt_field(user.full_name_encrypted)

    # ── Email verification ───────────────────────────────────────

    async def send_verification_email(self, user: User) -> None:
        """Generate a secure token, store its hash, and send a verification email."""
        from datetime import timedelta  # noqa: PLC0415

        from app.db.models.user import EmailVerificationToken  # noqa: PLC0415

        raw = secrets.token_urlsafe(32)
        token_hash = sha256_hex(raw)
        token = EmailVerificationToken(
            user_id=user.user_id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        self.db.add(token)
        try:
            email = self.decrypt_user_email(user)
            from app.services.notification_service import _send_email  # noqa: PLC0415

            html = (
                "<h2>Verify your email</h2>"
                "<p>Click the link below to verify your MarketAI account. "
                "It expires in 24 hours.</p>"
                f'<a href="{settings.FRONTEND_BASE_URL}/verify-email?token={raw}">'
                "Verify Email</a>"
            )
            await _send_email(email, "Verify your MarketAI email", html)
        except Exception:  # noqa: BLE001
            pass

    async def verify_email(self, raw_token: str) -> None:
        """Validate a verification token and mark the user's email as verified."""
        from app.db.models.user import EmailVerificationToken  # noqa: PLC0415
        from app.core.exceptions import ValidationError as _ValidationError  # noqa: PLC0415

        token_hash = sha256_hex(raw_token)
        tok = await self.db.scalar(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == token_hash
            )
        )
        if not tok or tok.used_at or tok.expires_at < datetime.now(timezone.utc):
            raise _ValidationError("Invalid or expired verification token.")
        tok.used_at = datetime.now(timezone.utc)
        user = await self.db.get(User, tok.user_id)
        if user:
            user.email_verified = True

    # ── Password reset ───────────────────────────────────────────

    async def request_password_reset(self, email: str) -> None:
        """Generate a 6-digit OTP, store its hash, and email it to the user.

        Fails silently when the email is not registered to avoid enumeration.
        """
        from datetime import timedelta  # noqa: PLC0415

        from app.db.models.user import PasswordResetToken  # noqa: PLC0415

        email_hash = blind_hash(email)
        user = await self.db.scalar(select(User).where(User.email_hash == email_hash))
        if not user:
            return  # Don't reveal whether the email exists.

        otp = self.generate_otp()
        otp_hash = sha256_hex(otp)
        tok = PasswordResetToken(
            user_id=user.user_id,
            otp_hash=otp_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
        self.db.add(tok)
        try:
            email_addr = self.decrypt_user_email(user)
            from app.services.notification_service import _send_email  # noqa: PLC0415

            html = (
                "<h2>Password Reset</h2>"
                "<p>Your MarketAI password reset OTP is:</p>"
                f'<h1 style="letter-spacing:8px;font-family:monospace;">{otp}</h1>'
                "<p>It expires in 15 minutes. "
                "If you didn't request this, ignore this email.</p>"
            )
            await _send_email(email_addr, "Your MarketAI password reset OTP", html)
        except Exception:  # noqa: BLE001
            pass

    async def confirm_password_reset(
        self, email: str, otp: str, new_password: str
    ) -> None:
        """Validate OTP and update the user's password."""
        from app.db.models.user import PasswordResetToken  # noqa: PLC0415
        from app.core.exceptions import ValidationError as _ValidationError  # noqa: PLC0415

        email_hash = blind_hash(email)
        user = await self.db.scalar(select(User).where(User.email_hash == email_hash))
        if not user:
            raise _ValidationError("Invalid request.")
        otp_hash = sha256_hex(otp)
        tok = await self.db.scalar(
            select(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.user_id,
                PasswordResetToken.otp_hash == otp_hash,
            )
            .order_by(PasswordResetToken.created_at.desc())
        )
        if not tok or tok.used_at or tok.expires_at < datetime.now(timezone.utc):
            raise _ValidationError("Invalid or expired OTP.")
        tok.used_at = datetime.now(timezone.utc)
        user.password_hash = hash_password(new_password)

    @staticmethod
    def generate_otp() -> str:
        return f"{secrets.randbelow(1_000_000):06d}"
