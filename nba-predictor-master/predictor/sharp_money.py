"""
Sharp money signals from Action Network public betting data.

Reverse Line Movement (RLM): when 65%+ of public bets are on one side
but money % favors the other side, sharp/professional money is fading
the public. We follow the sharp money.
"""

import requests
from datetime import datetime, date
import pytz

ET = pytz.timezone("America/New_York")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

# Action Network internal API
AN_SCOREBOARD = "https://api.actionnetwork.com/web/v1/scoreboard/nba"
AN_GAME       = "https://api.actionnetwork.com/web/v1/games/{game_id}"


def get_sharp_money(games: list[dict]) -> dict:
    """
    For each game, returns sharp money signals.

    Returns dict keyed by (home_team_lower, away_team_lower):
    {
      "home_ml_bet_pct":   float,   # % of public bets on home ML
      "away_ml_bet_pct":   float,
      "home_ml_money_pct": float,   # % of money on home ML
      "away_ml_money_pct": float,
      "home_spread_bet_pct":   float,
      "away_spread_bet_pct":   float,
      "home_spread_money_pct": float,
      "away_spread_money_pct": float,
      "total_over_bet_pct":  float,
      "total_under_bet_pct": float,
      "total_over_money_pct":  float,
      "total_under_money_pct": float,
      "sharp_home_ml":   bool,  # sharp money on home ML
      "sharp_away_ml":   bool,
      "sharp_over":      bool,
      "sharp_under":     bool,
    }
    Returns empty dict on failure.
    """
    today = datetime.now(ET).strftime("%Y-%m-%d")
    try:
        resp = requests.get(
            AN_SCOREBOARD,
            params={"date": today},
            headers=HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return {}

    result = {}
    an_games = data.get("games", [])

    for an_game in an_games:
        try:
            teams = an_game.get("teams", [])
            if len(teams) < 2:
                continue

            # Action Network: teams[0] = away, teams[1] = home (standard convention)
            home_name = teams[1].get("full_name", "").lower()
            away_name = teams[0].get("full_name", "").lower()
            key = (home_name.split()[-1], away_name.split()[-1])

            entry = _empty_entry()

            for market in an_game.get("markets", []):
                mtype = market.get("market_type", "").lower()
                books = market.get("books", [])
                if not books:
                    # Sometimes it's directly on the market object
                    _fill_market(entry, mtype, teams, market)
                else:
                    for book in books:
                        if "draftkings" in book.get("book_name", "").lower():
                            _fill_market(entry, mtype, teams, book)
                            break

            # Calculate sharp signals
            entry["sharp_home_ml"] = _is_sharp(
                entry["away_ml_bet_pct"], entry["home_ml_money_pct"]
            )
            entry["sharp_away_ml"] = _is_sharp(
                entry["home_ml_bet_pct"], entry["away_ml_money_pct"]
            )
            entry["sharp_over"] = _is_sharp(
                entry["total_under_bet_pct"], entry["total_over_money_pct"]
            )
            entry["sharp_under"] = _is_sharp(
                entry["total_over_bet_pct"], entry["total_under_money_pct"]
            )

            result[key] = entry

        except Exception:
            continue

    return result


def get_sharp_lean(home_team: str, away_team: str, sharp_data: dict) -> dict:
    """
    Returns sharp lean for a specific game.
    sharp_data: result of get_sharp_money()
    Returns {home_adj, away_adj, total_adj} — probability adjustments.
    """
    home_key = home_team.lower().split()[-1]
    away_key = away_team.lower().split()[-1]
    entry = sharp_data.get((home_key, away_key)) or sharp_data.get((away_key, home_key))

    if not entry:
        return {"home_adj": 0.0, "away_adj": 0.0, "total_adj": 0.0}

    home_adj  = 0.0
    away_adj  = 0.0
    total_adj = 0.0

    # Each sharp signal adds a small probability boost
    SHARP_BOOST = 0.025

    if entry.get("sharp_home_ml"):
        home_adj += SHARP_BOOST
    if entry.get("sharp_away_ml"):
        away_adj += SHARP_BOOST
    if entry.get("sharp_over"):
        total_adj += 2.0   # lean total +2 points
    if entry.get("sharp_under"):
        total_adj -= 2.0

    return {"home_adj": home_adj, "away_adj": away_adj, "total_adj": total_adj}


def _empty_entry() -> dict:
    return {
        "home_ml_bet_pct": 0.5, "away_ml_bet_pct": 0.5,
        "home_ml_money_pct": 0.5, "away_ml_money_pct": 0.5,
        "home_spread_bet_pct": 0.5, "away_spread_bet_pct": 0.5,
        "home_spread_money_pct": 0.5, "away_spread_money_pct": 0.5,
        "total_over_bet_pct": 0.5, "total_under_bet_pct": 0.5,
        "total_over_money_pct": 0.5, "total_under_money_pct": 0.5,
        "sharp_home_ml": False, "sharp_away_ml": False,
        "sharp_over": False, "sharp_under": False,
    }


def _fill_market(entry: dict, mtype: str, teams: list, source: dict):
    """Parse bet % and money % from an Action Network market/book object."""
    try:
        outcomes = source.get("outcomes", [])
        if not outcomes:
            return
        for outcome in outcomes:
            name      = outcome.get("name", "").lower()
            bet_pct   = float(outcome.get("bets_percentage", 0) or 0) / 100
            money_pct = float(outcome.get("money_percentage", 0) or 0) / 100

            if mtype in ("moneyline", "ml"):
                home_name = teams[1].get("full_name", "").lower().split()[-1]
                if home_name in name or "home" in name:
                    entry["home_ml_bet_pct"]   = bet_pct
                    entry["home_ml_money_pct"] = money_pct
                else:
                    entry["away_ml_bet_pct"]   = bet_pct
                    entry["away_ml_money_pct"] = money_pct

            elif mtype in ("spread", "ats"):
                home_name = teams[1].get("full_name", "").lower().split()[-1]
                if home_name in name or "home" in name:
                    entry["home_spread_bet_pct"]   = bet_pct
                    entry["home_spread_money_pct"] = money_pct
                else:
                    entry["away_spread_bet_pct"]   = bet_pct
                    entry["away_spread_money_pct"] = money_pct

            elif mtype in ("total", "ou"):
                if "over" in name:
                    entry["total_over_bet_pct"]   = bet_pct
                    entry["total_over_money_pct"] = money_pct
                elif "under" in name:
                    entry["total_under_bet_pct"]   = bet_pct
                    entry["total_under_money_pct"] = money_pct
    except Exception:
        pass


def _is_sharp(public_opp_bet_pct: float, sharp_side_money_pct: float) -> bool:
    """
    Returns True when sharp/professional money is on a side.
    Classic RLM signal: public bets heavily on opponent (65%+)
    but money favors our side (50%+).
    """
    return public_opp_bet_pct >= 0.65 and sharp_side_money_pct >= 0.50
