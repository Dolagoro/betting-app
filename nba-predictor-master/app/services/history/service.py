"""Normalized multi-sport bet history helpers."""

from __future__ import annotations

from typing import Any

from predictor.bankroll import load_state


def get_bet_history(sport: str = "all") -> list[dict[str, Any]]:
    state = load_state()
    history = list(state.get("settled_bets", [])) + list(state.get("pending_bets", []))
    if sport != "all":
        history = [bet for bet in history if bet.get("sport") == sport]
    history.sort(key=lambda bet: bet.get("placed_at") or "", reverse=True)
    return history
