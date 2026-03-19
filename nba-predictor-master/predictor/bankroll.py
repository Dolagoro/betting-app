"""
Bankroll management — records bets, settles results, tracks history.
"""

import json
import os
from datetime import datetime, date

STATE_FILE = os.path.join(os.path.dirname(__file__), "..", "bankroll_state.json")
STARTING_BANKROLL = 1_000.0


def _normalize_bet_record(bet: dict) -> dict:
    sport = bet.get("sport") or "nba"
    league = bet.get("league") or ("nba" if sport == "nba" else "")
    market_type = bet.get("market_type") or bet.get("bet_type") or "unknown"
    selection = bet.get("selection")
    if not selection:
        team = bet.get("team", "")
        side = bet.get("side", "")
        selection = f"{team} {side}".strip() or team or side or market_type

    normalized = dict(bet)
    normalized["sport"] = sport
    normalized["league"] = league
    normalized["event_id"] = bet.get("event_id") or bet.get("game_id", "")
    normalized["event_time"] = bet.get("event_time")
    normalized["market_type"] = market_type
    normalized["selection"] = selection
    normalized["implied_probability"] = bet.get("implied_probability", bet.get("mkt_prob"))
    normalized["model_probability"] = bet.get("model_probability", bet.get("our_prob"))
    normalized["recommended_stake"] = bet.get("recommended_stake", bet.get("amount"))
    normalized["profit_loss"] = bet.get("profit_loss", bet.get("pnl"))
    normalized["tags"] = bet.get("tags", [])
    return normalized


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            state = json.load(f)
            state["pending_bets"] = [_normalize_bet_record(b) for b in state.get("pending_bets", [])]
            state["settled_bets"] = [_normalize_bet_record(b) for b in state.get("settled_bets", [])]
            state.setdefault("daily_snapshots", [])
            state.setdefault("cash", STARTING_BANKROLL)
            return state
    return {"cash": STARTING_BANKROLL, "pending_bets": [], "settled_bets": [], "daily_snapshots": []}


def save_state(state: dict):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def place_bet(game_id: str, home_team: str, away_team: str,
              bet: dict, amount: float, game_date: str) -> dict:
    state = load_state()
    if amount > state["cash"]:
        amount = state["cash"]
    if amount <= 0:
        return {}

    bet_type = bet.get("type", bet.get("market_type", "unknown"))
    side = bet.get("side", "")
    team = bet.get("team", "")
    if not team:
        selection = bet.get("selection", "")
        if selection and home_team in selection:
            team = home_team
        elif selection and away_team in selection:
            team = away_team
    decimal_odds = bet.get("decimal")
    if decimal_odds is None:
        american_odds = bet.get("odds", 0)
        if american_odds and american_odds > 0:
            decimal_odds = round(1 + (american_odds / 100), 4)
        elif american_odds and american_odds < 0:
            decimal_odds = round(1 + (100 / abs(american_odds)), 4)
        else:
            decimal_odds = 1.0

    state["cash"] = round(state["cash"] - amount, 2)
    record = {
        "id":         len(state["settled_bets"]) + len(state["pending_bets"]) + 1,
        "game_id":    game_id,
        "game_date":  game_date,
        "home_team":  home_team,
        "away_team":  away_team,
        "bet_type":   bet_type,
        "side":       side,
        "team":       team,
        "odds":       bet.get("odds"),
        "line":       bet.get("line"),
        "amount":     amount,
        "our_prob":   bet.get("our_prob", bet.get("model_probability")),
        "mkt_prob":   bet.get("mkt_prob", bet.get("implied_probability")),
        "edge":       bet.get("edge"),
        "decimal":    decimal_odds,
        "status":      "pending",
        "placed_at":   datetime.now().isoformat(),
        "sport":       bet.get("sport", "nba"),
        "league":      bet.get("league", "nba"),
        "event_id":    bet.get("event_id", game_id),
        "event_time":  bet.get("event_time"),
        "market_type": bet.get("market_type", bet_type),
        "selection":   bet.get("selection", team),
        "implied_probability": bet.get("implied_probability", bet.get("mkt_prob")),
        "model_probability": bet.get("model_probability", bet.get("our_prob")),
        "recommended_stake": bet.get("recommended_stake", amount),
        "confidence":  bet.get("confidence"),
        "rationale":   bet.get("rationale"),
        "tags":        bet.get("tags", []),
        # player prop fields (None for game bets)
        "player_name": bet.get("player"),
        "stat_key":    bet.get("stat_key"),
        "market":      bet.get("market"),
        "avg_stat":    bet.get("avg_stat"),
    }
    state["pending_bets"].append(record)
    save_state(state)
    return record


def settle_bets(game_results: list[dict],
                player_stats_map: dict | None = None) -> list[dict]:
    """
    game_results: [{game_id, home_score, away_score}, ...]
    player_stats_map: {player_name_lower: {stat_key: actual_value}} for prop settlement
    Returns list of settled bet records.
    """
    state   = load_state()
    results_map = {r["game_id"]: r for r in game_results}
    settled = []
    still_pending = []

    for bet in state["pending_bets"]:
        result = results_map.get(bet["game_id"])
        if not result:
            still_pending.append(bet)
            continue

        home_score = result["home_score"]
        away_score = result["away_score"]
        outcome    = _determine_outcome(bet, home_score, away_score,
                                        player_stats_map or {})

        if outcome == "pending":
            still_pending.append(bet)
            continue

        if outcome == "win":
            payout = round(bet["amount"] * bet["decimal"], 2)
            pnl    = round(payout - bet["amount"], 2)
            state["cash"] = round(state["cash"] + payout, 2)
        elif outcome == "push":
            pnl = 0.0
            state["cash"] = round(state["cash"] + bet["amount"], 2)
        else:  # loss
            pnl = -bet["amount"]

        bet["result"]   = outcome
        bet["pnl"]      = pnl
        bet["profit_loss"] = pnl
        bet["home_score"] = home_score
        bet["away_score"] = away_score
        bet["settled_at"] = datetime.now().isoformat()
        bet["status"]   = "settled"
        state["settled_bets"].append(bet)
        settled.append(bet)

    state["pending_bets"] = still_pending
    save_state(state)
    return settled


def record_daily_snapshot():
    """Call at end of results run to log today's bankroll value."""
    state    = load_state()
    today    = date.today().isoformat()
    cash     = state["cash"]

    # Include pending bet amounts in total value
    pending_value = sum(b["amount"] for b in state["pending_bets"])
    total_value   = round(cash + pending_value, 2)

    snaps = [s for s in state.get("daily_snapshots", []) if s["date"] != today]
    snaps.append({"date": today, "value": total_value})
    state["daily_snapshots"] = snaps
    save_state(state)
    return total_value


def _determine_outcome(bet: dict, home_score: int, away_score: int,
                       player_stats_map: dict | None = None) -> str:
    bt   = bet["bet_type"]
    side = bet["side"]

    if bt == "moneyline":
        home_win = home_score > away_score
        if side == "home":
            return "win" if home_win else "loss"
        else:
            return "win" if not home_win else "loss"

    elif bt == "spread":
        line = bet.get("line", 0)  # home team's line (e.g. -3.5)
        home_margin = home_score - away_score
        if side == "home":
            covered = home_margin + line > 0
            push    = home_margin + line == 0
        else:
            covered = -(home_margin) + (-line) > 0
            push    = -(home_margin) + (-line) == 0
        return "push" if push else ("win" if covered else "loss")

    elif bt == "total":
        total  = home_score + away_score
        line   = bet.get("line", 0)
        if side == "over":
            if total > line:  return "win"
            if total == line: return "push"
            return "loss"
        else:
            if total < line:  return "win"
            if total == line: return "push"
            return "loss"

    elif bt == "player_prop":
        psm        = player_stats_map or {}
        player_key = (bet.get("player_name") or bet.get("team", "")).lower().strip()
        stat_key   = bet.get("stat_key", "pts")
        actual     = (psm.get(player_key) or {}).get(stat_key)
        # Fuzzy fallback if exact name doesn't match
        if actual is None:
            for k, stats in psm.items():
                if player_key in k or k in player_key:
                    actual = stats.get(stat_key)
                    break
        if actual is None:
            return "pending"
        line = float(bet.get("line", 0))
        if side == "over":
            if actual > line:  return "win"
            if actual == line: return "push"
            return "loss"
        else:
            if actual < line:  return "win"
            if actual == line: return "push"
            return "loss"

    return "loss"
