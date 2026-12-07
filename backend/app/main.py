from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes.health import get_health
from app.core.config import get_settings
from app.db.connection import ensure_database_initialized


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize empty SQLite schema on startup without generating the research dataset."""
    ensure_database_initialized()
    yield


def create_application() -> FastAPI:
    """Construct and configure the MEDNEXUS FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "MEDNEXUS predictive medicine supply intelligence platform "
            "and interactive healthcare digital twin API."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix=settings.api_v1_prefix)
    # Convenience root-level health alias
    application.add_api_route(
        "/health",
        get_health,
        methods=["GET"],
        tags=["health"],
        summary="Root health check alias",
    )

    return application


app = create_application()
