from pydantic import BaseModel


class PlannedModuleStatus(BaseModel):
    """Metadata describing a planned MEDNEXUS intelligence module."""

    id: str
    name: str
    phase_status: str


class HealthResponse(BaseModel):
    """Health check response schema for Phase 1 system verification."""

    status: str
    service: str
    version: str
    phase: int
    environment: str
    timestamp_utc: str
    uptime_seconds: float
    python_version: str
    cors_origins: list[str]
    planned_modules: list[PlannedModuleStatus]
