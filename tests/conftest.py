"""
pytest configuration and shared fixtures.
Uses an in-memory SQLite (via aiosqlite) for fast isolated tests.
Override with TEST_DATABASE_URL env var for full PostgreSQL tests.
"""
import asyncio
import uuid
from typing import AsyncGenerator
from unittest.mock import patch, AsyncMock

import pytest
import pytest_asyncio
import fakeredis
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.database.session import Base, get_db
from app.models.user import User
from app.models.role import UserRole

# ─── Test database ────────────────────────────────────────────────────────────

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


# ─── App & Global Redis Mocking ───────────────────────────────────────────────

# ─── App & Global Redis Mocking ───────────────────────────────────────────────

@pytest_asyncio.fixture
async def app(db_session: AsyncSession) -> FastAPI:
    # 1. Force initialize the fake redis back-end first
    fake_redis_async = fakeredis.aioredis.FakeRedis()

    # 2. Intercept the initialization hooks AND explicitly replace the global imported object
    with patch("redis.asyncio.client.Redis", return_value=fake_redis_async), \
            patch("redis.asyncio.Redis", return_value=fake_redis_async), \
            patch("redis.Redis", return_value=fake_redis_async), \
            patch("app.database.redis.client", fake_redis_async, create=True):  # Direct injection patch

        from app.main import create_app
        _app = create_app()

        # Override DB dependency
        async def _override_get_db():
            yield db_session

        _app.dependency_overrides[get_db] = _override_get_db
        yield _app


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


# ─── User fixtures (Wiped Constraints Validation) ──────────────────────────────

@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    # Check memory session row to bypass duplicate inserts
    result = await db_session.execute(select(User).where(User.email == "test@example.com"))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        return existing_user

    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        username="testuser",
        hashed_password=hash_password("Test@1234"),
        first_name="Test",
        last_name="User",
        role=UserRole.USER.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_admin(db_session: AsyncSession) -> User:
    # Check memory session row to bypass duplicate inserts
    result = await db_session.execute(select(User).where(User.email == "admin@example.com"))
    existing_admin = result.scalar_one_or_none()
    if existing_admin:
        return existing_admin

    admin = User(
        id=uuid.uuid4(),
        email="admin@example.com",
        username="adminuser",
        hashed_password=hash_password("Admin@1234"),
        role=UserRole.ADMIN.value,
        is_active=True,
        is_verified=True,
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


@pytest_asyncio.fixture
def user_token(test_user: User) -> str:
    return create_access_token(str(test_user.id), roles=[test_user.role])


@pytest_asyncio.fixture
def admin_token(test_admin: User) -> str:
    return create_access_token(str(test_admin.id), roles=[test_admin.role])


@pytest_asyncio.fixture
def auth_headers(user_token: str) -> dict:
    return {"Authorization": f"Bearer {user_token}"}


@pytest_asyncio.fixture
def admin_headers(admin_token: str) -> dict:
    return {"Authorization": f"Bearer {admin_token}"}