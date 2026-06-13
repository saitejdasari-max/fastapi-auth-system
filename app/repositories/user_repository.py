"""
User repository: all database operations for the User model.
Services call this layer — never raw SQLAlchemy elsewhere.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.core.logging import get_logger

logger = get_logger(__name__)

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 30


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ─── Create ───────────────────────────────────────────────────────────

    async def create(self, **kwargs) -> User:
        user = User(**kwargs)
        self._session.add(user)
        await self._session.flush()  # get DB-generated values without commit
        await self._session.refresh(user)
        logger.info("user_created", user_id=str(user.id), email=user.email)
        return user

    # ─── Read ─────────────────────────────────────────────────────────────

    async def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        result = await self._session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self._session.execute(
            select(User).where(User.email == email.lower())
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[User]:
        result = await self._session.execute(
            select(User).where(User.username == username.lower())
        )
        return result.scalar_one_or_none()

    async def list_users(
        self,
        skip: int = 0,
        limit: int = 20,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Sequence[User]:
        query = select(User)
        if role is not None:
            query = query.where(User.role == role)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        query = query.offset(skip).limit(limit).order_by(User.created_at.desc())
        result = await self._session.execute(query)
        return result.scalars().all()

    async def count(
        self,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> int:
        from sqlalchemy import func, select as sa_select
        query = sa_select(func.count()).select_from(User)
        if role is not None:
            query = query.where(User.role == role)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        result = await self._session.execute(query)
        return result.scalar_one()

    # ─── Update ───────────────────────────────────────────────────────────

    async def update(self, user: User, **kwargs) -> User:
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user

    async def record_login(self, user: User) -> User:
        user.last_login_at = datetime.now(timezone.utc)
        user.failed_login_attempts = 0
        user.locked_until = None
        self._session.add(user)
        await self._session.flush()
        return user

    async def record_failed_login(self, user: User) -> User:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            from datetime import timedelta
            user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
            logger.warning(
                "account_locked",
                user_id=str(user.id),
                attempts=user.failed_login_attempts,
            )
        self._session.add(user)
        await self._session.flush()
        return user

    # ─── Delete ───────────────────────────────────────────────────────────

    async def delete(self, user: User) -> None:
        await self._session.delete(user)
        await self._session.flush()
        logger.info("user_deleted", user_id=str(user.id))

    async def soft_delete(self, user: User) -> User:
        """Deactivate instead of physically deleting."""
        user.is_active = False
        self._session.add(user)
        await self._session.flush()
        logger.info("user_soft_deleted", user_id=str(user.id))
        return user

    # ─── Existence checks ─────────────────────────────────────────────────

    async def email_exists(self, email: str) -> bool:
        result = await self._session.execute(
            select(User.id).where(User.email == email.lower())
        )
        return result.scalar_one_or_none() is not None

    async def username_exists(self, username: str) -> bool:
        result = await self._session.execute(
            select(User.id).where(User.username == username.lower())
        )
        return result.scalar_one_or_none() is not None
