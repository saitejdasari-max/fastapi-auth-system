"""
Health check endpoints for load balancers and monitoring.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.redis import redis_ping
from app.database.session import get_db
from app.schemas.user import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Health check")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Returns service health status.
    Checks database and Redis connectivity.
    Used by Docker health checks and Kubernetes liveness probes.
    """
    # DB check
    db_status = "healthy"
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"

    # Redis check
    redis_status = "healthy" if await redis_ping() else "unhealthy"

    overall = "healthy" if db_status == "healthy" and redis_status == "healthy" else "degraded"

    return HealthResponse(
        status=overall,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database=db_status,
        redis=redis_status,
    )


@router.get("/health/live", summary="Liveness probe")
async def liveness():
    """Minimal liveness probe — just confirms the process is running."""
    return {"status": "alive"}


@router.get("/health/ready", summary="Readiness probe")
async def readiness(db: AsyncSession = Depends(get_db)):
    """Readiness probe — confirms the app can serve traffic."""
    try:
        await db.execute(text("SELECT 1"))
        redis_ok = await redis_ping()
        if not redis_ok:
            raise Exception("Redis unavailable")
        return {"status": "ready"}
    except Exception as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=f"Not ready: {exc}")
