"""API v1 aggregate router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.ai_settings import router as ai_settings_router
from app.api.v1.auth import router as auth_router
from app.api.v1.ask_ai import router as ask_ai_router
from app.api.v1.d2 import router as d2_router
from app.api.v1.drafts import router as drafts_router
from app.api.v1.export import router as export_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.interactions import router as interactions_router
from app.api.v1.merges import router as merges_router
from app.api.v1.memberships import router as memberships_router
from app.api.v1.projects import router as projects_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.sources import router as sources_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(projects_router)
api_v1_router.include_router(memberships_router)
api_v1_router.include_router(ingestion_router)
api_v1_router.include_router(sources_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(merges_router)
api_v1_router.include_router(ai_settings_router)
api_v1_router.include_router(ask_ai_router)
api_v1_router.include_router(d2_router)
api_v1_router.include_router(interactions_router)
api_v1_router.include_router(drafts_router)
api_v1_router.include_router(export_router)
