from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas import HealthResponse
from app.services.predictions.cache import load_cache
from app.services.predictions.registry import get_available_sports


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    latest_cache = load_cache("nba") or load_cache("soccer_la_liga")
    return HealthResponse(
        status="ok",
        generated_at=(latest_cache or {}).get("generated_at"),
        cache_available=latest_cache is not None,
        dependencies={
            "odds_api_key": bool(settings.odds_api_key),
            "balldontlie_api_key": bool(settings.balldontlie_api_key),
            "soccer_api_key": bool(settings.soccer_api_key),
        },
        sports=get_available_sports(),
    )
