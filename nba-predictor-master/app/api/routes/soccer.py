from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import NormalizedEvent, NormalizedPick, SportInsightsResponse
from app.services.predictions.registry import get_sport_analysis


router = APIRouter(prefix="/soccer/la-liga", tags=["soccer"])


def load_soccer_analysis():
    try:
        return get_sport_analysis("soccer")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/fixtures", response_model=list[NormalizedEvent])
def la_liga_fixtures() -> list[NormalizedEvent]:
    analysis = load_soccer_analysis()
    return [NormalizedEvent(**event) for event in analysis.get("events", [])]


@router.get("/picks", response_model=list[NormalizedPick])
def la_liga_picks() -> list[NormalizedPick]:
    analysis = load_soccer_analysis()
    return [NormalizedPick(**pick) for pick in analysis.get("picks", [])]


@router.get("/insights", response_model=SportInsightsResponse)
def la_liga_insights() -> SportInsightsResponse:
    analysis = load_soccer_analysis()
    return SportInsightsResponse(**analysis.get("insights", {}))
