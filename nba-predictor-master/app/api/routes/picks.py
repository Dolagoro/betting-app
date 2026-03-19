from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.schemas import DashboardResponse, NormalizedEvent, NormalizedPick, RefreshResponse, SettingsResponse, SportInsightsResponse
from app.core.config import get_settings
from app.services.bankroll.service import get_bankroll_snapshot
from app.services.predictions.registry import get_available_sports, get_combined_analysis, get_sport_analysis


router = APIRouter()


def safe_get_sport_analysis(sport: str, force_refresh: bool = False):
    try:
        return get_sport_analysis(sport, force_refresh=force_refresh)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(sport: str = Query(default="all")) -> DashboardResponse:
    analysis = get_combined_analysis(selected_sport=sport)
    return DashboardResponse(
        generated_at=analysis.get("generated_at"),
        selected_sport=sport,
        summary_cards=analysis.get("summary_cards", []),
        featured_picks=analysis.get("picks", [])[:5],
        featured_events=analysis.get("events", [])[:5],
        bankroll=get_bankroll_snapshot(sport=sport),
        available_sports=get_available_sports(),
    )


@router.get("/games/today", response_model=list[NormalizedEvent])
def games_today(sport: str = Query(default="all")) -> list[NormalizedEvent]:
    return [NormalizedEvent(**event) for event in get_combined_analysis(selected_sport=sport).get("events", [])]


@router.get("/picks/today", response_model=list[NormalizedPick])
def picks_today(sport: str = Query(default="all")) -> list[NormalizedPick]:
    return [NormalizedPick(**pick) for pick in get_combined_analysis(selected_sport=sport).get("picks", [])]


@router.get("/props/today", response_model=list[NormalizedPick])
def props_today(sport: str = Query(default="all")) -> list[NormalizedPick]:
    props = []
    if sport in {"all", "nba"}:
        nba_analysis = safe_get_sport_analysis("nba")
        props.extend(nba_analysis.get("props", []))
    return [NormalizedPick(**prop) for prop in props]


@router.get("/model/insights", response_model=SportInsightsResponse)
def model_insights(sport: str = Query(default="nba")) -> SportInsightsResponse:
    if sport == "all":
        combined = get_combined_analysis(selected_sport="all")
        factor_summary = []
        for key, source in combined.get("source_status", {}).items():
            factor_summary.append({"factor": key, "average_impact": 0.0, "average_absolute_impact": 0.0, "strongest_game": None})
        return SportInsightsResponse(
            sport="all",
            league="all",
            generated_at=combined.get("generated_at"),
            total_events=len(combined.get("events", [])),
            total_picks=len(combined.get("picks", [])),
            factor_summary=factor_summary,
            source_status={key: "ok" for key in combined.get("source_status", {})},
            notes=["Use sport-specific insights for deeper factor breakdowns. Combined mode is a portfolio-level overview."],
        )
    analysis = safe_get_sport_analysis(sport)
    return SportInsightsResponse(**analysis.get("insights", {}))


@router.get("/settings", response_model=SettingsResponse)
def settings() -> SettingsResponse:
    configuration = get_settings().masked_configuration()
    return SettingsResponse(
        configuration=configuration,
        environment_variables=[
            "ODDS_API_KEY",
            "BALLDONTLIE_API_KEY",
            "SOCCER_API_KEY",
            "SOCCER_ENABLED",
            "SOCCER_DEFAULT_LEAGUE",
            "MIN_EDGE",
            "HALF_KELLY",
            "MAX_BET_PCT",
            "MAX_DAILY_BETS",
            "MAX_DAILY_PCT",
            "MAX_PROP_GAMES",
            "BOT_EMAIL",
            "BOT_EMAIL_PASSWORD",
            "BOT_RECIPIENT",
            "BOT_RECIPIENTS_PREVIEW",
        ],
        notes=[
            "Shared dashboard views can be filtered to all sports, NBA only, or La Liga only.",
            "The La Liga adapter uses SOCCER_API_KEY for fixtures/standings data and ODDS_API_KEY for market odds.",
            "The bankroll remains global, but history and performance now expose sport metadata and sport-level filters.",
        ],
    )


@router.post("/refresh", response_model=RefreshResponse)
def refresh(sport: str = Query(default="all")) -> RefreshResponse:
    if sport == "all":
        combined = get_combined_analysis(selected_sport="all", force_refresh=True)
        sports = []
        for key in ("nba", "soccer"):
            try:
                analysis = safe_get_sport_analysis(key, force_refresh=False)
                sports.append({"sport": key, "events": len(analysis.get("events", [])), "picks": len(analysis.get("picks", []))})
            except HTTPException:
                continue
        return RefreshResponse(status="ok", generated_at=combined["generated_at"], sports=sports)

    analysis = safe_get_sport_analysis(sport, force_refresh=True)
    return RefreshResponse(
        status="ok",
        generated_at=analysis["generated_at"],
        sports=[{"sport": sport, "events": len(analysis.get("events", [])), "picks": len(analysis.get("picks", []))}],
    )
