"""
Authentication service — all auth business logic lives here.
"""
import uuid
from datetime import datetime, timezone

from jose import JWTError

from app.core.config import settings
from app.core.exceptions import (
    AccountDisabledException,
    EmailNotVerifiedException,
    InvalidCredentialsException,
    InvalidTokenException,
    TokenExpiredException,
    TokenRevokedException,
    UserAlreadyExistsException,
    UserNotFoundException,
)
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_email_verification_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.database.redis import blacklist_token, is_token_blacklisted
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailService

logger = get_logger(__name__)


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        email_service: EmailService,
    ) -> None:
        self._repo = user_repo
        self._email = email_service

    # ─── Signup ───────────────────────────────────────────────────────────

    async def signup(
        self,
        email: str,
        username: str,
        password: str,
        first_name: str | None = None,
        last_name: str | None = None,
    ) -> User:
        if await self._repo.email_exists(email):
            raise UserAlreadyExistsException(f"Email '{email}' is already registered")
        if await self._repo.username_exists(username):
            raise UserAlreadyExistsException(f"Username '{username}' is already taken")

        user = await self._repo.create(
            email=email.lower(),
            username=username.lower(),
            hashed_password=hash_password(password),
            first_name=first_name,
            last_name=last_name,
        )

        # Send verification email (background task in prod)
        token = create_email_verification_token(str(user.id))
        await self._email.send_email_verification(user.email, token, user.username)

        logger.info("user_signed_up", user_id=str(user.id))
        return user

    # ─── Login ────────────────────────────────────────────────────────────

    async def login(self, email: str, password: str) -> dict:
        user = await self._repo.get_by_email(email)
        if not user:
            raise InvalidCredentialsException()

        if not user.is_active:
            raise AccountDisabledException()

        if user.is_locked:
            raise InvalidCredentialsException(
                "Account is temporarily locked due to too many failed attempts"
            )

        if not verify_password(password, user.hashed_password):
            await self._repo.record_failed_login(user)
            raise InvalidCredentialsException()

        await self._repo.record_login(user)

        access_token = create_access_token(str(user.id), roles=[user.role])
        refresh_token = create_refresh_token(str(user.id))

        logger.info("user_logged_in", user_id=str(user.id))
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    # ─── Token refresh ────────────────────────────────────────────────────

    async def refresh_tokens(self, refresh_token: str) -> dict:
        try:
            payload = decode_token(refresh_token)
        except JWTError as exc:
            raise InvalidTokenException(str(exc))

        if payload.get("type") != "refresh":
            raise InvalidTokenException("Token is not a refresh token")

        jti: str = payload.get("jti", "")
        if await is_token_blacklisted(jti):
            raise TokenRevokedException()

        user_id = payload.get("sub")
        user = await self._repo.get_by_id(uuid.UUID(user_id))
        if not user or not user.is_active:
            raise InvalidTokenException("User not found or inactive")

        # Rotate refresh token (invalidate old one)
        exp: int = payload.get("exp", 0)
        ttl = max(0, exp - int(datetime.now(timezone.utc).timestamp()))
        await blacklist_token(jti, ttl)

        new_access = create_access_token(str(user.id), roles=[user.role])
        new_refresh = create_refresh_token(str(user.id))

        logger.info("tokens_refreshed", user_id=str(user.id))
        return {
            "access_token": new_access,
            "refresh_token": new_refresh,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    # ─── Logout ───────────────────────────────────────────────────────────

    async def logout(self, access_jti: str, access_exp: int, refresh_token: str | None = None) -> None:
        now = int(datetime.now(timezone.utc).timestamp())
        access_ttl = max(0, access_exp - now)
        await blacklist_token(access_jti, access_ttl)

        if refresh_token:
            try:
                payload = decode_token(refresh_token)
                jti = payload.get("jti", "")
                exp = payload.get("exp", 0)
                ttl = max(0, exp - now)
                await blacklist_token(jti, ttl)
            except JWTError:
                pass  # Already expired — nothing to revoke

        logger.info("user_logged_out", jti=access_jti)

    # ─── Email verification ───────────────────────────────────────────────

    async def verify_email(self, token: str) -> User:
        try:
            payload = decode_token(token)
        except JWTError as exc:
            raise InvalidTokenException(str(exc))

        if payload.get("type") != "email_verify":
            raise InvalidTokenException("Invalid token type")

        user_id = payload.get("sub")
        user = await self._repo.get_by_id(uuid.UUID(user_id))
        if not user:
            raise UserNotFoundException()
        if user.is_verified:
            return user  # idempotent

        user = await self._repo.update(user, is_verified=True)
        await self._email.send_welcome(user.email, user.username)
        logger.info("email_verified", user_id=str(user.id))
        return user

    async def resend_verification_email(self, email: str) -> None:
        user = await self._repo.get_by_email(email)
        if not user:
            # Don't leak whether email exists
            return
        if user.is_verified:
            return
        token = create_email_verification_token(str(user.id))
        await self._email.send_email_verification(user.email, token, user.username)
        logger.info("verification_email_resent", user_id=str(user.id))

    # ─── Password reset flow ─────────────────────────────────────────────

    async def forgot_password(self, email: str) -> None:
        user = await self._repo.get_by_email(email)
        if not user:
            return  # Never reveal whether the email exists
        token = create_password_reset_token(str(user.id))
        await self._email.send_password_reset(user.email, token, user.username)
        logger.info("password_reset_requested", user_id=str(user.id))

    async def reset_password(self, token: str, new_password: str) -> None:
        try:
            payload = decode_token(token)
        except JWTError as exc:
            raise InvalidTokenException(str(exc))

        if payload.get("type") != "password_reset":
            raise InvalidTokenException("Invalid token type")

        jti: str = payload.get("jti", "")
        if await is_token_blacklisted(jti):
            raise TokenRevokedException("Reset link has already been used")

        user_id = payload.get("sub")
        user = await self._repo.get_by_id(uuid.UUID(user_id))
        if not user:
            raise UserNotFoundException()

        await self._repo.update(user, hashed_password=hash_password(new_password))

        # Invalidate the reset token so it can't be reused
        exp: int = payload.get("exp", 0)
        ttl = max(0, exp - int(datetime.now(timezone.utc).timestamp()))
        await blacklist_token(jti, ttl)

        await self._email.send_password_changed_notification(user.email, user.username)
        logger.info("password_reset_complete", user_id=str(user.id))

    async def change_password(
        self, user: User, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.hashed_password):
            raise InvalidCredentialsException("Current password is incorrect")
        await self._repo.update(user, hashed_password=hash_password(new_password))
        await self._email.send_password_changed_notification(user.email, user.username)
        logger.info("password_changed", user_id=str(user.id))
