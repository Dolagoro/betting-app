"""
Player prop prediction and value-finding.
Mirrors find_value_bets() in model.py but for individual player stats.
"""

import math
from predictor.odds import implied_prob, american_to_decimal


# Map Odds API market keys -> internal stat keys
MARKET_TO_STAT = {
    "player_points":   "pts",
    "player_rebounds": "reb",
    "player_assists":  "ast",
    "player_threes":   "3pm",
}

# Fallback std devs if player data is thin
DEFAULT_STD = {
    "pts": 7.0,
    "reb": 3.5,
    "ast": 2.5,
    "3pm": 1.5,
}


def _clamp(val: float, lo=0.10, hi=0.90) -> float:
    return max(lo, min(hi, val))


def predict_over_prob(avg: float, std: float, line: float) -> float:
    """P(stat > line) modelled as a normal distribution."""
    if std <= 0:
        std = 1.0
    z    = (avg - line) / std
    prob = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return _clamp(prob)


def find_prop_value(
    player_name: str,
    market_key:  str,
    line:        float,
    over_odds:   int | None,
    under_odds:  int | None,
    player_stats: dict,
    game_id:     str,
    home_team:   str,
    away_team:   str,
    min_edge:    float = 0.04,
) -> list[dict]:
    """
    Returns 0–2 value-bet dicts (over and/or under).
    Each dict has the same shape as find_value_bets() output so the
    unified candidate pool in main.py can treat them identically.
    """
    stat_key = MARKET_TO_STAT.get(market_key)
    if not stat_key:
        return []

    avg = player_stats.get(f"avg_{stat_key}", 0.0)
    std = player_stats.get(f"std_{stat_key}", DEFAULT_STD.get(stat_key, 4.0))

    if avg == 0.0:
        return []

    over_prob  = predict_over_prob(avg, std, line)
    under_prob = 1.0 - over_prob

    bets = []
    for side, our_prob, odds in [
        ("over",  over_prob,  over_odds),
        ("under", under_prob, under_odds),
    ]:
        if odds is None:
            continue
        mkt_prob = implied_prob(odds)
        edge     = our_prob - mkt_prob
        if edge >= min_edge:
            bets.append({
                "type":       "player_prop",
                "player":     player_name,
                "market":     market_key,
                "stat_key":   stat_key,
                "team":       player_name,
                "side":       side,
                "line":       line,
                "odds":       odds,
                "our_prob":   round(our_prob, 4),
                "mkt_prob":   round(mkt_prob, 4),
                "edge":       round(edge, 4),
                "decimal":    american_to_decimal(odds),
                "avg_stat":   avg,
                "std_stat":   std,
                "game_id":    game_id,
                "home_team":  home_team,
                "away_team":  away_team,
            })

    bets.sort(key=lambda x: x["edge"], reverse=True)
    return bets
