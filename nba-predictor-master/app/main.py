"""FastAPI entrypoint for the multi-sport predictor dashboard API."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.api.routes.bankroll import router as bankroll_router
from app.api.routes.health import router as health_router
from app.api.routes.nba import router as nba_router
from app.api.routes.picks import router as picks_router
from app.api.routes.soccer import router as soccer_router


settings = get_settings()
app = FastAPI(title=settings.app_name, version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(bankroll_router, prefix=settings.api_prefix)
app.include_router(picks_router, prefix=settings.api_prefix)
app.include_router(nba_router, prefix=settings.api_prefix)
app.include_router(soccer_router, prefix=settings.api_prefix)
