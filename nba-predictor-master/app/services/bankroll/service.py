"""Multi-sport bankroll aggregation helpers."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from predictor.bankroll import STARTING_BANKROLL, load_state


def get_bankroll_snapshot(sport: str = "all") -> dict[str, Any]:
    state = load_state()
    settled = filter_bets(state.get("settled_bets", []), sport)
    pending = filter_bets(state.get("pending_bets", []), sport)

    wins = sum(1 for bet in settled if bet.get("result") == "win")
    losses = sum(1 for bet in settled if bet.get("result") == "loss")
    pushes = sum(1 for bet in settled if bet.get("result") == "push")
    settled_count = len(settled)
    pending_exposure = round(sum(float(bet.get("amount", 0.0)) for bet in pending), 2)
    total_value = round(float(state.get("cash", 0.0)) + pending_exposure, 2)

    total_staked = sum(float(bet.get("amount", 0.0)) for bet in settled)
    total_profit = round(total_value - STARTING_BANKROLL, 2)
    roi = round(total_profit / total_staked, 4) if total_staked else 0.0
    win_rate = round(wins / settled_count, 4) if settled_count else 0.0

    by_type = bucketize(settled, "market_type")
    by_sport = bucketize(settled, "sport")
    by_day = bucketize(settled, "game_date", date_key=True)

    snapshots = state.get("daily_snapshots", []) or [{"date": "Start", "value": STARTING_BANKROLL}]

    return {
        "current_cash": round(float(state.get("cash", 0.0)), 2),
        "pending_exposure": pending_exposure,
        "total_value": total_value,
        "starting_bankroll": STARTING_BANKROLL,
        "settled_bets": settled_count,
        "pending_bets": len(pending),
        "wins": wins,
        "losses": losses,
        "pushes": pushes,
        "win_rate": win_rate,
        "roi": roi,
        "profit": total_profit,
        "by_type": by_type,
        "by_day": by_day,
        "by_sport": by_sport,
        "snapshots": snapshots,
    }


def filter_bets(bets: list[dict[str, Any]], sport: str = "all") -> list[dict[str, Any]]:
    if sport == "all":
        return list(bets)
    return [bet for bet in bets if bet.get("sport") == sport]


def bucketize(bets: list[dict[str, Any]], key: str, date_key: bool = False) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = defaultdict(lambda: {"amount": 0.0, "pnl": 0.0, "count": 0})
    for bet in bets:
        bucket_key = bet.get(key) or ("unknown" if not date_key else "unknown")
        buckets[bucket_key]["amount"] += float(bet.get("amount", 0.0))
        buckets[bucket_key]["pnl"] += float(bet.get("profit_loss", bet.get("pnl", 0.0)) or 0.0)
        buckets[bucket_key]["count"] += 1

    rows = []
    for bucket_key, values in sorted(buckets.items()):
        row_key = "date" if date_key else key
        rows.append(
            {
                row_key: bucket_key,
                "amount": round(values["amount"], 2),
                "pnl": round(values["pnl"], 2),
                "count": values["count"],
            }
        )
    return rows
