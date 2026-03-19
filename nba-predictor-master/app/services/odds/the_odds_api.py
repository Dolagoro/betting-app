"""Generic helpers for The Odds API across multiple sports."""

from __future__ import annotations

from typing import Any

import requests

from app.core.config import get_settings


BASE_URL = "https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
EVENT_URL = "https://api.the-odds-api.com/v4/sports/{sport_key}/events/{event_id}/odds"
PREFERRED_BOOKS = ["draftkings", "fanduel", "betmgm", "caesars"]


def fetch_odds(sport_key: str, markets: str, regions: str = "us") -> list[dict[str, Any]]:
    settings = get_settings()
    response = requests.get(
        BASE_URL.format(sport_key=sport_key),
        params={
            "apiKey": settings.odds_api_key,
            "regions": regions,
            "markets": markets,
            "oddsFormat": "american",
            "dateFormat": "iso",
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def fetch_event_odds(sport_key: str, event_id: str, markets: str, regions: str = "us") -> dict[str, Any]:
    settings = get_settings()
    response = requests.get(
        EVENT_URL.format(sport_key=sport_key, event_id=event_id),
        params={
            "apiKey": settings.odds_api_key,
            "regions": regions,
            "markets": markets,
            "oddsFormat": "american",
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def best_market(bookmakers: list[dict[str, Any]], market_key: str) -> dict[str, Any] | None:
    for book_key in PREFERRED_BOOKS:
        for bookmaker in bookmakers:
            if bookmaker.get("key") == book_key:
                for market in bookmaker.get("markets", []):
                    if market.get("key") == market_key:
                        return market

    for bookmaker in bookmakers:
        for market in bookmaker.get("markets", []):
            if market.get("key") == market_key:
                return market
    return None
