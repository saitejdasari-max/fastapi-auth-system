"""
Integration tests for the authentication endpoints.
"""
import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch


@pytest.mark.asyncio
class TestSignup:
    async def test_signup_success(self, client: AsyncClient):
        with patch("app.services.email_service.EmailService.send_email_verification", AsyncMock()):
            resp = await client.post("/api/v1/auth/signup", json={
                "email": "newuser@example.com",
                "username": "newuser",
                "password": "NewPass@1234",
            })
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "newuser@example.com"
        assert data["username"] == "newuser"
        assert "hashed_password" not in data

    async def test_signup_duplicate_email(self, client: AsyncClient, test_user):
        with patch("app.services.email_service.EmailService.send_email_verification", AsyncMock()):
            resp = await client.post("/api/v1/auth/signup", json={
                "email": "test@example.com",
                "username": "anotheruser",
                "password": "Pass@12345",
            })
        assert resp.status_code == 409

    async def test_signup_weak_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/signup", json={
            "email": "weak@example.com",
            "username": "weakuser",
            "password": "weak",
        })
        assert resp.status_code == 422

    async def test_signup_invalid_email(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/signup", json={
            "email": "not-an-email",
            "username": "baduser",
            "password": "ValidPass@1",
        })
        assert resp.status_code == 422


@pytest.mark.asyncio
class TestLogin:
    async def test_login_success(self, client: AsyncClient, test_user):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "Test@1234",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(self, client: AsyncClient, test_user):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "Wrong@Pass1",
        })
        assert resp.status_code == 401

    async def test_login_nonexistent_user(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "nobody@example.com",
            "password": "Pass@12345",
        })
        assert resp.status_code == 401


@pytest.mark.asyncio
class TestProtectedRoutes:
    async def test_get_profile_authenticated(self, client: AsyncClient, auth_headers):
        with patch("app.auth.dependencies.is_token_blacklisted", AsyncMock(return_value=False)):
            resp = await client.get("/api/v1/users/me", headers=auth_headers)
        assert resp.status_code == 200

    async def test_get_profile_unauthenticated(self, client: AsyncClient):
        resp = await client.get("/api/v1/users/me")
        assert resp.status_code == 401

    async def test_admin_route_blocked_for_user(self, client: AsyncClient, auth_headers):
        with patch("app.auth.dependencies.is_token_blacklisted", AsyncMock(return_value=False)):
            resp = await client.get("/api/v1/users/", headers=auth_headers)
        assert resp.status_code == 403

    async def test_admin_route_accessible_for_admin(self, client: AsyncClient, admin_headers):
        with patch("app.auth.dependencies.is_token_blacklisted", AsyncMock(return_value=False)):
            resp = await client.get("/api/v1/users/", headers=admin_headers)
        assert resp.status_code == 200


@pytest.mark.asyncio
class TestPasswordReset:
    async def test_forgot_password_always_200(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/forgot-password", json={
            "email": "nonexistent@example.com"
        })
        assert resp.status_code == 200

    async def test_reset_password_invalid_token(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/reset-password", json={
            "token": "invalid.token.here",
            "new_password": "NewPass@1234",
            "confirm_password": "NewPass@1234",
        })
        assert resp.status_code == 401

    async def test_reset_password_mismatch(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/reset-password", json={
            "token": "anything",
            "new_password": "NewPass@1234",
            "confirm_password": "Mismatch@5678",
        })
        assert resp.status_code == 422


@pytest.mark.asyncio
class TestHealthCheck:
    async def test_health_liveness(self, client: AsyncClient):
        resp = await client.get("/health/live")
        assert resp.status_code == 200
        assert resp.json()["status"] == "alive"
