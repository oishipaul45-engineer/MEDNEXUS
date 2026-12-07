import platform
import time
from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings
from app.modules import PLANNED_MODULES
from app.schemas.health import HealthResponse, PlannedModuleStatus

router = APIRouter(tags=["health"])

_START_TIME = time.monotonic()


@router.get("/health", response_model=HealthResponse, summary="Service health check")
def get_health() -> HealthResponse:
    """Return real-time backend service health and configuration status."""
    settings = get_settings()
    uptime = round(time.monotonic() - _START_TIME, 3)

    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        phase=settings.phase,
        environment=settings.environment,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        uptime_seconds=uptime,
        python_version=platform.python_version(),
        cors_origins=settings.cors_origin_list,
        planned_modules=[PlannedModuleStatus(**m) for m in PLANNED_MODULES],
    )
