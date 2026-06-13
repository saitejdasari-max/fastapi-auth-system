# 🔐 AuthBackend — Production-Grade FastAPI Authentication System

[![CI/CD](https://github.com/yourusername/auth-backend/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/auth-backend/actions)
[![Python](https://img.shields.io/badge/python-3.12-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)](https://postgresql.org)
[![Redis](https://img.shields.io/badge/Redis-7-red)](https://redis.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

A **production-ready** authentication backend built with FastAPI, PostgreSQL, Redis, and Docker. Suitable for backend engineering portfolios, startup foundations, and freelance contracts.

---

## ✨ Feature Matrix

| Feature | Status |
|---|---|
| User signup & login | ✅ |
| JWT access + refresh tokens | ✅ |
| Refresh token rotation (revocation) | ✅ |
| bcrypt password hashing (12 rounds) | ✅ |
| Email verification flow | ✅ |
| Password reset flow (one-time link) | ✅ |
| Role-based access control (RBAC) | ✅ |
| Account lockout after failed logins | ✅ |
| Rate limiting (Redis sliding window) | ✅ |
| Structured JSON logging (structlog) | ✅ |
| Request ID tracing | ✅ |
| Health check endpoints | ✅ |
| Swagger / ReDoc API docs | ✅ |
| Docker + docker-compose | ✅ |
| Alembic migrations | ✅ |
| GitHub Actions CI/CD | ✅ |
| pytest with async fixtures | ✅ |

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────┐
│                   FastAPI Application                │
│                                                      │
│  ┌─────────────┐    ┌─────────────────────────────┐ │
│  │  Middleware  │    │         API Layer            │ │
│  │  - Rate Limit│    │  /api/v1/auth/*              │ │
│  │  - Logging   │    │  /api/v1/users/*             │ │
│  │  - CORS      │    │  /health/*                   │ │
│  └──────┬───────┘    └──────────┬──────────────────┘ │
│         │                       │                     │
│         └──────────┬────────────┘                     │
│                    ▼                                  │
│         ┌──────────────────────┐                      │
│         │    Service Layer     │                      │
│         │  AuthService         │                      │
│         │  UserService         │                      │
│         │  EmailService        │                      │
│         └──────────┬───────────┘                      │
│                    ▼                                  │
│         ┌──────────────────────┐                      │
│         │  Repository Layer    │                      │
│         │  UserRepository      │                      │
│         └──────────┬───────────┘                      │
└────────────────────┼─────────────────────────────────┘
                     │
          ┌──────────┴────────────┐
          ▼                       ▼
    ┌───────────┐          ┌─────────────┐
    │ PostgreSQL │          │    Redis     │
    │ (data)    │          │ (tokens,     │
    └───────────┘          │  rate limit) │
                           └─────────────┘
```

### Layer Responsibilities

| Layer | Responsibility |
|---|---|
| **API** | HTTP routing, request/response schema, status codes |
| **Service** | Business logic, orchestration, transactions |
| **Repository** | All database queries (no raw SQL in services) |
| **Models** | SQLAlchemy ORM models |
| **Schemas** | Pydantic v2 request/response validation |
| **Core** | Config, logging, security, exceptions |
| **Middleware** | Rate limiting, request logging |
| **Auth** | JWT extraction, dependency injection, RBAC guards |

---

## 📁 Project Structure

```
auth-backend/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── auth.py       # signup, login, logout, refresh, verify, reset
│   │       │   ├── users.py      # profile management, admin CRUD
│   │       │   └── health.py     # liveness, readiness, full health
│   │       └── router.py
│   ├── auth/
│   │   └── dependencies.py       # JWT extraction, current_user, require_role
│   ├── core/
│   │   ├── config.py             # Pydantic Settings, env vars
│   │   ├── exceptions.py         # Exception hierarchy
│   │   ├── logging.py            # structlog setup
│   │   └── security.py          # bcrypt + JWT helpers
│   ├── database/
│   │   ├── session.py            # AsyncEngine, session factory, get_db
│   │   └── redis.py              # Redis client, blacklist, rate limit
│   ├── middleware/
│   │   ├── rate_limit.py         # Redis sliding-window rate limiter
│   │   └── logging.py            # Request/response logging + request ID
│   ├── models/
│   │   ├── user.py               # SQLAlchemy User model
│   │   └── role.py               # UserRole enum
│   ├── repositories/
│   │   └── user_repository.py    # All User DB operations
│   ├── schemas/
│   │   └── user.py               # Pydantic v2 request/response schemas
│   ├── services/
│   │   ├── auth_service.py       # Auth business logic
│   │   ├── user_service.py       # Profile/admin business logic
│   │   └── email_service.py      # Email sending (simulation mode)
│   └── main.py                   # FastAPI app factory, middleware, handlers
├── alembic/
│   ├── versions/
│   │   └── 0001_initial.py       # Initial schema migration
│   └── env.py                    # Async Alembic environment
├── tests/
│   ├── conftest.py               # Fixtures, test DB, test client
│   ├── unit/
│   │   └── test_security.py      # Password hashing, JWT unit tests
│   └── integration/
│       └── test_auth.py          # Full endpoint integration tests
├── docker/
│   └── postgres/init.sql
├── .github/
│   └── workflows/ci.yml          # GitHub Actions CI/CD
├── Dockerfile                    # Multi-stage production build
├── docker-compose.yml
├── alembic.ini
├── requirements.txt
├── pytest.ini
└── .env.example
```

---

## 🔄 Authentication Flow

```
SIGNUP
──────
Client → POST /auth/signup
         ├── Validate email + password strength
         ├── Hash password (bcrypt, 12 rounds)
         ├── Save user (is_verified=false)
         └── Send verification email (JWT token, 24h)

EMAIL VERIFICATION
──────────────────
Client → POST /auth/verify-email { token }
         ├── Decode JWT, check type="email_verify"
         └── Set user.is_verified = true

LOGIN
─────
Client → POST /auth/login { email, password }
         ├── Look up user, check active + not locked
         ├── Verify bcrypt hash
         ├── Record login / reset failed attempts
         └── Return { access_token, refresh_token }
              ├── access_token: HS256, 30min, contains roles
              └── refresh_token: HS256, 7 days, jti for revocation

AUTHENTICATED REQUEST
──────────────────────
Client → GET /users/me
  Authorization: Bearer <access_token>
         ├── Extract + verify JWT signature
         ├── Check token type = "access"
         ├── Check JTI not in Redis blacklist
         └── Load user from DB

TOKEN REFRESH
─────────────
Client → POST /auth/refresh { refresh_token }
         ├── Verify refresh token
         ├── Add old refresh JTI to Redis blacklist (rotation)
         └── Return new { access_token, refresh_token }

LOGOUT
──────
Client → POST /auth/logout
         ├── Add access token JTI to Redis (TTL = remaining expiry)
         └── Optionally revoke refresh token too

PASSWORD RESET
──────────────
Client → POST /auth/forgot-password { email }
         └── Send reset email with JWT (type="password_reset", 2h)

Client → POST /auth/reset-password { token, new_password }
         ├── Decode JWT, check type + not used (Redis check)
         ├── Update hashed_password
         └── Add token JTI to Redis (one-time use)
```

---

## 🛡️ RBAC (Role Hierarchy)

```
superadmin
    ↑
  admin        (access to all /users/* admin routes)
    ↑
moderator
    ↑
  user         (default role on signup)
```

Use `require_role(UserRole.ADMIN)` as a FastAPI dependency on any route:

```python
@router.get("/admin/stats", dependencies=[Depends(require_admin)])
async def admin_stats(): ...
```

---

## 🚀 Quick Start

### Option 1: Docker (recommended)

```bash
# 1. Clone and configure
git clone https://github.com/yourusername/auth-backend.git
cd auth-backend
cp .env.example .env
# Edit .env — at minimum change SECRET_KEY

# 2. Start everything
docker compose up --build

# 3. Run migrations
docker compose run --rm migrate

# 4. Visit the API docs
open http://localhost:8000/docs
```

### Option 2: Local development

```bash
# Prerequisites: Python 3.12, PostgreSQL 16, Redis 7

# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your local DB/Redis credentials

# 4. Run migrations
alembic upgrade head

# 5. Start development server
uvicorn app.main:app --reload --log-level debug

# 6. Open docs
open http://localhost:8000/docs
```

---

## 📡 API Reference

### Authentication Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/signup` | ❌ | Register new user |
| POST | `/api/v1/auth/login` | ❌ | Login, receive tokens |
| POST | `/api/v1/auth/refresh` | ❌ | Rotate tokens |
| POST | `/api/v1/auth/logout` | ✅ | Revoke tokens |
| POST | `/api/v1/auth/verify-email` | ❌ | Confirm email |
| POST | `/api/v1/auth/resend-verification` | ❌ | Re-send verify link |
| POST | `/api/v1/auth/forgot-password` | ❌ | Request reset link |
| POST | `/api/v1/auth/reset-password` | ❌ | Set new password |
| POST | `/api/v1/auth/change-password` | ✅ | Change own password |

### User Endpoints

| Method | Path | Auth | Role | Description |
|---|---|---|---|---|
| GET | `/api/v1/users/me` | ✅ | any | Get own profile |
| PATCH | `/api/v1/users/me` | ✅ | verified | Update profile |
| DELETE | `/api/v1/users/me` | ✅ | verified | Deactivate account |
| GET | `/api/v1/users/me/dashboard` | ✅ | verified | Protected example |
| GET | `/api/v1/users/` | ✅ | admin+ | List all users |
| GET | `/api/v1/users/{id}` | ✅ | admin+ | Get user by ID |
| PATCH | `/api/v1/users/{id}` | ✅ | admin+ | Update role/status |
| DELETE | `/api/v1/users/{id}` | ✅ | admin+ | Hard-delete user |

### Health Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Full health (DB + Redis) |
| GET | `/health/live` | Liveness probe |
| GET | `/health/ready` | Readiness probe |

---

## 🔧 Configuration Reference

All settings are environment variables (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | — | **Required**. JWT signing key (32+ bytes) |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `BCRYPT_ROUNDS` | `12` | Password hash cost factor |
| `RATE_LIMIT_REQUESTS` | `100` | Requests per window (global) |
| `AUTH_RATE_LIMIT_REQUESTS` | `10` | Requests per window (auth routes) |
| `EMAIL_SIMULATION_MODE` | `true` | Log emails instead of sending |
| `LOG_FORMAT` | `json` | `json` or `text` |

---

## 🧪 Running Tests

```bash
# All tests
pytest

# With coverage report
pytest --cov=app --cov-report=html
open htmlcov/index.html

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# Watch mode (install pytest-watch first)
ptw tests/
```

---

## 🐳 Docker Notes

### Multi-stage build
The Dockerfile has two stages:
- **builder**: installs dependencies as wheels
- **production**: minimal image, non-root user, wheels only

### Environment override
For production, create `docker-compose.override.yml`:
```yaml
services:
  api:
    environment:
      - ENVIRONMENT=production
      - DEBUG=false
      - LOG_FORMAT=json
    command: >
      uvicorn app.main:app
        --host 0.0.0.0
        --port 8000
        --workers 4
        --loop uvloop
```

### Scaling
```bash
# Scale to 3 API instances behind Docker's internal load balancer
docker compose up --scale api=3
```

---

## 📈 Scaling Ideas

### Horizontal scaling
- Run multiple `api` containers behind Nginx or a cloud load balancer
- Redis handles shared state (rate limits, token blacklist) across all instances
- PostgreSQL connection pooling via PgBouncer

### Performance
- Add `alembic` indexes for frequently filtered columns
- Cache hot user profiles in Redis (`cache_set`/`cache_get` helpers are ready)
- Use `uvicorn --workers N` equal to `2 * CPU cores + 1`

### Production hardening
- Add `HTTPS` termination at the load balancer (never in FastAPI)
- Rotate `SECRET_KEY` with a grace period (keep old key for validation during rollover)
- Use AWS Secrets Manager / HashiCorp Vault for secrets instead of `.env`
- Add Sentry for error tracking: `pip install sentry-sdk[fastapi]`
- Add Prometheus metrics: `pip install prometheus-fastapi-instrumentator`

### Infrastructure
- **VPS / bare metal**: Docker Compose + Caddy reverse proxy
- **AWS**: ECS Fargate + RDS Aurora + ElastiCache Redis
- **GCP**: Cloud Run + Cloud SQL + Memorystore
- **Kubernetes**: Deployment + HPA + ExternalSecret

---

## 🔐 Security Notes

1. **Secret key**: Generate with `openssl rand -hex 32`. Never commit to git.
2. **Token revocation**: JTIs are stored in Redis with TTL = remaining token expiry. Zero DB lookups needed.
3. **Refresh token rotation**: Every refresh invalidates the old token. Stolen tokens are unusable after one use.
4. **Email enumeration**: Forgot-password and resend-verification always return 200.
5. **Account lockout**: 5 failed logins → 30-minute lockout stored in DB.
6. **Password strength**: Enforced with regex (upper + lower + digit + special char, 8-72 chars).
7. **bcrypt**: 12 rounds ≈ 300ms/hash. Adjust `BCRYPT_ROUNDS` to keep it between 250-500ms on your hardware.

---

## 📝 License

MIT © 2025
