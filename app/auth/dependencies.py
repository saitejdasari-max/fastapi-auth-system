"""
FastAPI dependency injection for authentication and authorization.
"""
import uuid
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AccountDisabledException,
    ForbiddenException,
    InvalidTokenException,
    TokenRevokedException,
    UnauthorizedException,
)
from app.core.security import decode_token
from app.database.redis import is_token_blacklisted
from app.database.session import get_db
from app.models.role import UserRole
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.user_service import UserService

http_bearer = HTTPBearer(auto_error=False)


# ─── Repository / Service factories ──────────────────────────────────────────

def get_user_repo(session: Annotated[AsyncSession, Depends(get_db)]) -> UserRepository:
    return UserRepository(session)


def get_email_service() -> EmailService:
    return EmailService()


def get_auth_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
    email_service: Annotated[EmailService, Depends(get_email_service)],
) -> AuthService:
    return AuthService(user_repo=user_repo, email_service=email_service)


def get_user_service(
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> UserService:
    return UserService(user_repo=user_repo)


# ─── JWT extraction ───────────────────────────────────────────────────────────

async def get_token_payload(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Security(http_bearer)],
) -> dict:
    """Extract and validate the Bearer token from the Authorization header."""
    if not credentials:
        raise UnauthorizedException("Authorization header missing")

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except JWTError as exc:
        msg = str(exc)
        if "expired" in msg.lower():
            from app.core.exceptions import TokenExpiredException
            raise TokenExpiredException()
        raise InvalidTokenException()

    if payload.get("type") != "access":
        raise InvalidTokenException("Token is not an access token")

    jti: str = payload.get("jti", "")
    if await is_token_blacklisted(jti):
        raise TokenRevokedException()

    return payload


async def get_current_user(
    payload: Annotated[dict, Depends(get_token_payload)],
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> User:
    """Return the authenticated User object for the current request."""
    user_id_str: Optional[str] = payload.get("sub")
    if not user_id_str:
        raise InvalidTokenException()

    user = await user_repo.get_by_id(uuid.UUID(user_id_str))
    if not user:
        raise InvalidTokenException("User no longer exists")

    if not user.is_active:
        raise AccountDisabledException()

    return user


async def get_current_verified_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Require the user to have a verified email address."""
    from app.core.exceptions import EmailNotVerifiedException
    if not current_user.is_verified:
        raise EmailNotVerifiedException()
    return current_user


# ─── RBAC helpers ─────────────────────────────────────────────────────────────

def require_role(*roles: UserRole):
    """
    Factory that returns a dependency requiring the current user
    to have at least one of the specified roles.

    Usage:
        @router.get("/admin", dependencies=[Depends(require_role(UserRole.ADMIN))])
    """
    async def _check(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        user_role = UserRole(current_user.role)
        if not any(user_role.has_privilege(r) for r in roles):
            raise ForbiddenException(
                f"Required role: {[r.value for r in roles]}, "
                f"current role: {current_user.role}"
            )
        return current_user
    return _check


require_admin = require_role(UserRole.ADMIN)
require_moderator = require_role(UserRole.MODERATOR)
require_superadmin = require_role(UserRole.SUPERADMIN)
