from fastapi import APIRouter

from app.api.assets import router as assets_router
from app.api.clients import router as clients_router
from app.api.health import router as health_router
from app.api.operations import router as operations_router
from app.api.optimization import router as optimization_router
from app.api.portfolio import router as portfolio_router
from app.api.batch4 import router as batch4_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(clients_router)
api_router.include_router(assets_router)
api_router.include_router(portfolio_router)
api_router.include_router(optimization_router)
api_router.include_router(operations_router)
api_router.include_router(batch4_router)
