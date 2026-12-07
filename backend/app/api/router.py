from fastapi import APIRouter

from app.api.routes.catalog import router as catalog_router
from app.api.routes.dataset import router as dataset_router
from app.api.routes.forecasting import router as forecasting_router
from app.api.routes.health import router as health_router
from app.api.routes.network import router as network_router
from app.api.routes.operations import router as operations_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(dataset_router)
api_router.include_router(catalog_router)
api_router.include_router(operations_router)
api_router.include_router(network_router)
api_router.include_router(forecasting_router)

from app.api.routes.intelligence import router as intelligence_router

api_router.include_router(intelligence_router)
