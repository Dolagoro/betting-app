from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas import NormalizedEvent, NormalizedPick, SportInsightsResponse
from app.services.predictions.registry import get_sport_analysis


router = APIRouter(prefix="/nba", tags=["nba"])


def load_nba_analysis():
    try:
        return get_sport_analysis("nba")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/games", response_model=list[NormalizedEvent])
def nba_games() -> list[NormalizedEvent]:
    analysis = load_nba_analysis()
    return [NormalizedEvent(**event) for event in analysis.get("events", [])]


@router.get("/picks", response_model=list[NormalizedPick])
def nba_picks() -> list[NormalizedPick]:
    analysis = load_nba_analysis()
    return [NormalizedPick(**pick) for pick in analysis.get("picks", [])]


@router.get("/insights", response_model=SportInsightsResponse)
def nba_insights() -> SportInsightsResponse:
    analysis = load_nba_analysis()
    return SportInsightsResponse(**analysis.get("insights", {}))
