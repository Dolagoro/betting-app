from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas import BankrollSummary, BetRecord
from app.services.bankroll.service import get_bankroll_snapshot
from app.services.history.service import get_bet_history


router = APIRouter()


@router.get("/bankroll", response_model=BankrollSummary)
def bankroll(sport: str = Query(default="all")) -> BankrollSummary:
    return BankrollSummary(**get_bankroll_snapshot(sport=sport))


@router.get("/bets/history", response_model=list[BetRecord])
def bets_history(sport: str = Query(default="all")) -> list[BetRecord]:
    return [BetRecord(**normalize_history_record(bet)) for bet in get_bet_history(sport=sport)]


def normalize_history_record(bet: dict) -> dict:
    return {
        "id": bet.get("id"),
        "sport": bet.get("sport", "nba"),
        "league": bet.get("league", "nba"),
        "event_id": bet.get("event_id", bet.get("game_id", "")),
        "event_time": bet.get("event_time"),
        "game_date": bet.get("game_date"),
        "home_team": bet.get("home_team", ""),
        "away_team": bet.get("away_team", ""),
        "market_type": bet.get("market_type", bet.get("bet_type", "")),
        "selection": bet.get("selection", bet.get("team", "")),
        "odds": bet.get("odds"),
        "line": bet.get("line"),
        "amount": bet.get("amount", 0.0),
        "implied_probability": bet.get("implied_probability", bet.get("mkt_prob")),
        "model_probability": bet.get("model_probability", bet.get("our_prob")),
        "edge": bet.get("edge"),
        "confidence": bet.get("confidence"),
        "recommended_stake": bet.get("recommended_stake", bet.get("amount")),
        "rationale": bet.get("rationale"),
        "status": bet.get("status"),
        "result": bet.get("result"),
        "profit_loss": bet.get("profit_loss", bet.get("pnl")),
        "placed_at": bet.get("placed_at"),
        "settled_at": bet.get("settled_at"),
        "tags": bet.get("tags", []),
    }
