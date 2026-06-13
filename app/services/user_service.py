"""
User service — profile management and admin operations.
"""
import uuid
from typing import Optional, Sequence

from app.core.exceptions import ForbiddenException, UserNotFoundException
from app.core.logging import get_logger
from app.models.role import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository

logger = get_logger(__name__)


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self._repo = user_repo

    # ─── Profile ─────────────────────────────────────────────────────────

    async def get_profile(self, user_id: uuid.UUID) -> User:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()
        return user

    async def update_profile(
        self,
        user_id: uuid.UUID,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        bio: Optional[str] = None,
        avatar_url: Optional[str] = None,
    ) -> User:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()

        updates = {}
        if first_name is not None:
            updates["first_name"] = first_name
        if last_name is not None:
            updates["last_name"] = last_name
        if bio is not None:
            updates["bio"] = bio
        if avatar_url is not None:
            updates["avatar_url"] = avatar_url

        if updates:
            user = await self._repo.update(user, **updates)
            logger.info("profile_updated", user_id=str(user_id), fields=list(updates.keys()))

        return user

    async def delete_account(self, user_id: uuid.UUID) -> None:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()
        await self._repo.soft_delete(user)

    # ─── Admin ────────────────────────────────────────────────────────────

    async def list_users(
        self,
        skip: int = 0,
        limit: int = 20,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> tuple[Sequence[User], int]:
        users = await self._repo.list_users(skip=skip, limit=limit, role=role, is_active=is_active)
        total = await self._repo.count(role=role, is_active=is_active)
        return users, total

    async def admin_get_user(self, user_id: uuid.UUID) -> User:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()
        return user

    async def admin_update_user(
        self,
        user_id: uuid.UUID,
        role: Optional[UserRole] = None,
        is_active: Optional[bool] = None,
        is_verified: Optional[bool] = None,
    ) -> User:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()

        updates: dict = {}
        if role is not None:
            updates["role"] = role.value
        if is_active is not None:
            updates["is_active"] = is_active
        if is_verified is not None:
            updates["is_verified"] = is_verified

        if updates:
            user = await self._repo.update(user, **updates)
            logger.info("admin_user_updated", target_user_id=str(user_id), fields=list(updates.keys()))

        return user

    async def admin_delete_user(self, user_id: uuid.UUID) -> None:
        user = await self._repo.get_by_id(user_id)
        if not user:
            raise UserNotFoundException()
        await self._repo.delete(user)
        logger.info("admin_user_deleted", user_id=str(user_id))
