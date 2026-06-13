"""
Authentication API endpoints.
"""
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status

from app.auth.dependencies import (
    get_auth_service,
    get_current_user,
    get_token_payload,
)
from app.models.user import User
from app.schemas.user import (
    AccessTokenResponse,
    ChangePasswordRequest,
    EmailVerificationRequest,
    ForgotPasswordRequest,
    MessageResponse,
    RefreshTokenRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserSignupRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/signup",
    response_model=UserPublicResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
async def signup(
    payload: UserSignupRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """
    Register a new user account.

    - Validates email uniqueness and password strength
    - Hashes the password with bcrypt (12 rounds)
    - Sends an email verification link
    """
    user = await auth_service.signup(
        email=payload.email,
        username=payload.username,
        password=payload.password,
        first_name=payload.first_name,
        last_name=payload.last_name,
    )
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and receive JWT tokens",
)
async def login(
    payload: UserLoginRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """
    Authenticate a user and return a JWT access token + refresh token.

    - Access token expires in 30 minutes
    - Refresh token expires in 7 days
    - Account is locked after 5 consecutive failures
    """
    return await auth_service.login(payload.email, payload.password)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate JWT tokens",
)
async def refresh_tokens(
    payload: RefreshTokenRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """
    Exchange a valid refresh token for a new access + refresh token pair.
    The old refresh token is immediately revoked (rotation strategy).
    """
    return await auth_service.refresh_tokens(payload.refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout and revoke tokens",
)
async def logout(
    request: Request,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    token_payload: Annotated[dict, Depends(get_token_payload)],
    body: RefreshTokenRequest | None = None,
):
    """
    Invalidate the current access token (and optionally the refresh token).
    Revoked JTIs are stored in Redis until their natural expiry.
    """
    jti: str = token_payload["jti"]
    exp: int = token_payload["exp"]
    refresh_token = body.refresh_token if body else None

    await auth_service.logout(
        access_jti=jti,
        access_exp=exp,
        refresh_token=refresh_token,
    )
    return {"message": "Successfully logged out"}


@router.post(
    "/verify-email",
    response_model=UserPublicResponse,
    summary="Verify email address",
)
async def verify_email(
    payload: EmailVerificationRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Confirm email ownership using the token sent to the user's inbox."""
    user = await auth_service.verify_email(payload.token)
    return user


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    summary="Re-send verification email",
)
async def resend_verification(
    payload: ForgotPasswordRequest,  # reuse — just needs email
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Resend the email verification link. Returns 200 regardless of whether the email exists."""
    await auth_service.resend_verification_email(payload.email)
    return {"message": "If the email is registered and unverified, a new link has been sent"}


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request a password reset link",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """
    Send a password-reset link to the provided email.
    Always returns 200 to prevent email enumeration.
    """
    await auth_service.forgot_password(payload.email)
    return {"message": "If the email is registered, a password reset link has been sent"}


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password using token",
)
async def reset_password(
    payload: ResetPasswordRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Set a new password using the token from the reset email. One-time use only."""
    await auth_service.reset_password(payload.token, payload.new_password)
    return {"message": "Password has been reset successfully"}


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change password (authenticated)",
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
):
    """Change password for the currently authenticated user."""
    await auth_service.change_password(
        current_user, payload.current_password, payload.new_password
    )
    return {"message": "Password changed successfully"}
