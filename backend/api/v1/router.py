from fastapi import APIRouter

from backend.api.v1.endpoints import (
    analytics,
    auth,
    health,
    job_offers,
    offer_batches,
    playground,
    recruitment,
)
from backend.core.config import get_settings

api_router = APIRouter()
for module in (health, auth, offer_batches, job_offers, recruitment, analytics):
    api_router.include_router(module.router)
if get_settings().playground_enabled:
    api_router.include_router(playground.router)
