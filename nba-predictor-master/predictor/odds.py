"""
Fetches live NBA odds from The Odds API (DraftKings preferred).
Markets: moneyline (h2h), spreads, totals.
"""

import requests
from datetime import datetime, timezone

BASE_URL       = "https://api.the-odds-api.com/v4/sports/basketball_nba/odds"
EVENTS_URL     = "https://api.the-odds-api.com/v4/sports/basketball_nba/events/{event_id}/odds"
PREFERRED_BOOKS = ["draftkings", "fanduel", "betmgm", "caesars"]
PROP_MARKETS   = "player_points,player_rebounds,player_assists"


def get_odds(api_key: str) -> list[dict]:
    """
    Returns a list of today's NBA games with odds.
    Each item: {game_id, commence_time, home_team, away_team,
                h2h, spread_home, spread_away, spread_line, total_line, total_over, total_under}
    """
    params = {
        "apiKey":  api_key,
        "regions": "us",
        "markets": "h2h,spreads,totals",
        "oddsFormat": "american",
        "dateFormat": "iso",
    }
    resp = requests.get(BASE_URL, params=params, timeout=15)
    resp.raise_for_status()
    raw = resp.json()

    games = []
    for g in raw:
        parsed = _parse_game(g)
        if parsed:
            games.append(parsed)
    return games


def _best_book(bookmakers: list, market_key: str) -> dict | None:
    """Pick odds from the best available bookmaker."""
    for book_key in PREFERRED_BOOKS:
        for bm in bookmakers:
            if bm["key"] == book_key:
                for mkt in bm.get("markets", []):
                    if mkt["key"] == market_key:
                        return mkt
    # Fall back to first available
    for bm in bookmakers:
        for mkt in bm.get("markets", []):
            if mkt["key"] == market_key:
                return mkt
    return None


def _parse_game(g: dict) -> dict | None:
    try:
        home  = g["home_team"]
        away  = g["away_team"]
        books = g.get("bookmakers", [])
        if not books:
            return None

        result = {
            "game_id":      g["id"],
            "commence_time": g["commence_time"],
            "home_team":    home,
            "away_team":    away,
            "h2h_home":     None,
            "h2h_away":     None,
            "spread_home":  None,
            "spread_away":  None,
            "spread_line":  None,
            "total_line":   None,
            "total_over":   None,
            "total_under":  None,
        }

        # Moneyline
        h2h = _best_book(books, "h2h")
        if h2h:
            for o in h2h["outcomes"]:
                if o["name"] == home:
                    result["h2h_home"] = o["price"]
                elif o["name"] == away:
                    result["h2h_away"] = o["price"]

        # Spread
        spread = _best_book(books, "spreads")
        if spread:
            for o in spread["outcomes"]:
                if o["name"] == home:
                    result["spread_home"] = o["price"]
                    result["spread_line"] = o.get("point")
                elif o["name"] == away:
                    result["spread_away"] = o["price"]

        # Totals
        totals = _best_book(books, "totals")
        if totals:
            for o in totals["outcomes"]:
                if o["name"] == "Over":
                    result["total_over"]  = o["price"]
                    result["total_line"]  = o.get("point")
                elif o["name"] == "Under":
                    result["total_under"] = o["price"]

        return result
    except Exception:
        return None


def get_player_prop_odds(api_key: str, event_id: str) -> list[dict]:
    """
    Fetches player prop odds for a single game event (DraftKings only).
    Markets: player_points, player_rebounds, player_assists.
    Returns list of {player_name, market_key, line, over_odds, under_odds}.
    """
    url = EVENTS_URL.format(event_id=event_id)
    params = {
        "apiKey":     api_key,
        "regions":    "us",
        "markets":    PROP_MARKETS,
        "bookmakers": "draftkings",
        "oddsFormat": "american",
    }
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return []

    props = []
    for bm in data.get("bookmakers", []):
        for mkt in bm.get("markets", []):
            market_key = mkt["key"]
            player_map: dict[str, dict] = {}
            for outcome in mkt.get("outcomes", []):
                # Odds API uses "description" for player name in prop markets
                name  = outcome.get("description") or outcome.get("name", "")
                side  = outcome.get("name", "").lower()
                price = outcome.get("price")
                line  = outcome.get("point")
                if not name or side not in ("over", "under"):
                    continue
                if name not in player_map:
                    player_map[name] = {"line": None, "over_odds": None, "under_odds": None}
                if side == "over":
                    player_map[name]["over_odds"] = price
                    player_map[name]["line"] = line
                else:
                    player_map[name]["under_odds"] = price
                    if player_map[name]["line"] is None:
                        player_map[name]["line"] = line

            for player_name, d in player_map.items():
                if d["line"] is not None and (d["over_odds"] or d["under_odds"]):
                    props.append({
                        "player_name": player_name,
                        "market_key":  market_key,
                        "line":        float(d["line"]),
                        "over_odds":   d["over_odds"],
                        "under_odds":  d["under_odds"],
                    })
    return props


def american_to_decimal(american: int) -> float:
    if american > 0:
        return round(american / 100 + 1, 4)
    else:
        return round(100 / abs(american) + 1, 4)


def implied_prob(american: int) -> float:
    """Market implied probability (removes vig for display, raw for math)."""
    dec = american_to_decimal(american)
    return round(1 / dec, 4)
