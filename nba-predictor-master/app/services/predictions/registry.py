"""Registry for multi-sport analysis adapters."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.sports.nba.service import NBAAdapter
from app.sports.soccer.service import LaLigaAdapter


def get_adapters():
    settings = get_settings()
    adapters = {"nba": NBAAdapter()}
    if settings.soccer_enabled:
        adapters["soccer"] = LaLigaAdapter()
    return adapters


def get_available_sports() -> list[dict[str, str]]:
    sports = [{"key": "all", "label": "All Sports"}]
    for key, adapter in get_adapters().items():
        sports.append({"key": key, "label": adapter.label})
    return sports


def get_sport_analysis(sport: str, force_refresh: bool = False) -> dict[str, Any]:
    adapters = get_adapters()
    if sport not in adapters:
        raise KeyError(f"Unsupported sport: {sport}")
    return adapters[sport].get_analysis(force_refresh=force_refresh)


def get_combined_analysis(selected_sport: str = "all", force_refresh: bool = False) -> dict[str, Any]:
    analyses = []
    for sport_key, adapter in get_adapters().items():
        if selected_sport != "all" and sport_key != selected_sport:
            continue
        analyses.append(adapter.get_analysis(force_refresh=force_refresh))

    events = []
    picks = []
    generated_values = []
    source_status = {}
    for analysis in analyses:
        events.extend(analysis.get("events", []))
        picks.extend(analysis.get("picks", []))
        generated_values.append(analysis.get("generated_at"))
        source_status[f"{analysis['sport']}/{analysis['league']}"] = analysis.get("source_status", {})

    events.sort(key=lambda event: event["event_time"])
    picks.sort(key=lambda pick: (pick["edge"], pick["confidence"]), reverse=True)
    for index, pick in enumerate(picks[: get_settings().max_daily_bets], start=1):
        pick["rank"] = index

    return {
        "generated_at": max((value for value in generated_values if value), default=datetime.utcnow().isoformat()),
        "selected_sport": selected_sport,
        "events": events,
        "picks": picks[: get_settings().max_daily_bets],
        "summary_cards": build_summary_cards(events, picks, selected_sport),
        "available_sports": get_available_sports(),
        "source_status": source_status,
    }


def build_summary_cards(events: list[dict[str, Any]], picks: list[dict[str, Any]], selected_sport: str) -> list[dict[str, Any]]:
    best_edge = max((pick["edge"] for pick in picks), default=0.0)
    sports_in_view = sorted({event["sport"] for event in events})
    return [
        {"label": "Sport View", "value": "All Sports" if selected_sport == "all" else selected_sport.upper(), "detail": ", ".join(sports_in_view) or "No active slates"},
        {"label": "Fixtures", "value": str(len(events)), "detail": "Upcoming events in current view"},
        {
            "label": "Recommended Picks",
            "value": str(len(picks)),
            "detail": f"Best edge {best_edge * 100:.1f}%",
            "tone": "positive" if picks else "default",
        },
        {"label": "Platform Mode", "value": "Multi-sport", "detail": "Shared bankroll across sports"},
    ]
