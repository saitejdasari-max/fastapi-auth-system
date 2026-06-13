"""
User profile and admin management endpoints.
"""
import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query, status

from app.auth.dependencies import (
    get_current_user,
    get_current_verified_user,
    get_user_service,
    require_admin,
)
from app.models.role import UserRole
from app.models.user import User
from app.schemas.user import (
    AdminUpdateUserRequest,
    MessageResponse,
    UpdateProfileRequest,
    UserAdminResponse,
    UserPublicResponse,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


# ─── Profile routes ───────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=UserPublicResponse,
    summary="Get current user profile",
)
async def get_my_profile(
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Return the profile of the currently authenticated user."""
    return current_user


@router.patch(
    "/me",
    response_model=UserPublicResponse,
    summary="Update current user profile",
)
async def update_my_profile(
    payload: UpdateProfileRequest,
    current_user: Annotated[User, Depends(get_current_verified_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    """Update profile fields for the currently authenticated user."""
    updated = await user_service.update_profile(
        user_id=current_user.id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        bio=payload.bio,
        avatar_url=payload.avatar_url,
    )
    return updated


@router.delete(
    "/me",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete own account",
)
async def delete_my_account(
    current_user: Annotated[User, Depends(get_current_verified_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    """Soft-delete the current user's account (deactivates it)."""
    await user_service.delete_account(current_user.id)
    return {"message": "Account has been deactivated"}


# ─── Protected example route ──────────────────────────────────────────────────

@router.get(
    "/me/dashboard",
    summary="Dashboard (verified users only)",
)
async def my_dashboard(
    current_user: Annotated[User, Depends(get_current_verified_user)],
):
    """Example protected route — requires verified email."""
    return {
        "message": f"Welcome back, {current_user.full_name}!",
        "role": current_user.role,
        "member_since": current_user.created_at.isoformat(),
    }


# ─── Admin routes ─────────────────────────────────────────────────────────────

@router.get(
    "/",
    response_model=dict,
    summary="[Admin] List all users",
    dependencies=[Depends(require_admin)],
)
async def list_users(
    user_service: Annotated[UserService, Depends(get_user_service)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    role: Optional[UserRole] = Query(None),
    is_active: Optional[bool] = Query(None),
):
    """Paginated list of all users. Requires admin role."""
    users, total = await user_service.list_users(
        skip=skip, limit=limit,
        role=role.value if role else None,
        is_active=is_active,
    )
    return {
        "data": [UserAdminResponse.model_validate(u) for u in users],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.get(
    "/{user_id}",
    response_model=UserAdminResponse,
    summary="[Admin] Get user by ID",
    dependencies=[Depends(require_admin)],
)
async def admin_get_user(
    user_id: uuid.UUID,
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    """Fetch a specific user's full details. Requires admin role."""
    return await user_service.admin_get_user(user_id)


@router.patch(
    "/{user_id}",
    response_model=UserAdminResponse,
    summary="[Admin] Update user role/status",
    dependencies=[Depends(require_admin)],
)
async def admin_update_user(
    user_id: uuid.UUID,
    payload: AdminUpdateUserRequest,
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    """Update role, active status, or verification of any user. Requires admin role."""
    return await user_service.admin_update_user(
        user_id=user_id,
        role=payload.role,
        is_active=payload.is_active,
        is_verified=payload.is_verified,
    )


@router.delete(
    "/{user_id}",
    response_model=MessageResponse,
    summary="[Admin] Hard-delete user",
    dependencies=[Depends(require_admin)],
)
async def admin_delete_user(
    user_id: uuid.UUID,
    user_service: Annotated[UserService, Depends(get_user_service)],
):
    """Permanently delete a user record. Requires admin role."""
    await user_service.admin_delete_user(user_id)
    return {"message": "User permanently deleted"}
