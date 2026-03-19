"""
Central client for the balldontlie.io NBA API.
Replaces nba_api to avoid stats.nba.com cloud IP blocking.
Free tier: sign up at balldontlie.io for an API key.
"""

import os
import time
import requests
from functools import lru_cache

from predictor.season import get_current_nba_season_start_year

BASE   = "https://api.balldontlie.io/v1"


def _season() -> int:
    return get_current_nba_season_start_year()


def _key() -> str:
    return os.environ.get("BALLDONTLIE_API_KEY", "")


def _hdrs() -> dict:
    return {"Authorization": _key()}


def _get(path: str, params: dict | None = None, timeout: int = 15) -> dict:
    """GET with retry on rate-limit (429) and transient errors."""
    for attempt in range(3):
        try:
            resp = requests.get(
                f"{BASE}{path}",
                headers=_hdrs(),
                params=params or {},
                timeout=timeout,
            )
            if resp.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.Timeout:
            if attempt == 2:
                return {}
        except Exception:
            if attempt == 2:
                return {}
    return {}


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def get_all_teams() -> list:
    """All 30 NBA teams. Cached for the session."""
    return _get("/teams", {"per_page": 100}).get("data", [])


def find_team_id(team_name: str) -> int | None:
    """Find balldontlie team ID by name (exact then fuzzy last-word match)."""
    teams = get_all_teams()
    name_lower = team_name.lower()
    last_word  = name_lower.split()[-1]
    for t in teams:
        if t["full_name"].lower() == name_lower:
            return t["id"]
    for t in teams:
        if last_word in t["name"].lower() or last_word in t["full_name"].lower():
            return t["id"]
    return None


# ---------------------------------------------------------------------------
# Games
# ---------------------------------------------------------------------------

@lru_cache(maxsize=32)
def get_team_games(team_id: int, per_page: int = 20) -> list:
    """Recent finished games for a team, newest first. Cached per team."""
    data = _get("/games", {
        "team_ids[]": team_id,
        "seasons[]":  _season(),
        "per_page":   per_page,
    }).get("data", [])
    # Sort newest first and only return finished games (scores populated)
    finished = [g for g in data if g.get("home_team_score") is not None]
    finished.sort(key=lambda g: g.get("date", ""), reverse=True)
    return finished


def get_games_on_date(target_date) -> list:
    """All games on a specific date."""
    date_str = target_date.isoformat() if hasattr(target_date, "isoformat") else str(target_date)
    return _get("/games", {"dates[]": date_str, "per_page": 15}).get("data", [])


# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------

@lru_cache(maxsize=512)
def find_player_id(player_name: str) -> int | None:
    """Find balldontlie player ID by name. Cached per name."""
    data = _get("/players", {"search": player_name, "per_page": 5}).get("data", [])
    if not data:
        return None
    name_lower = player_name.lower()
    for p in data:
        if f"{p['first_name']} {p['last_name']}".lower() == name_lower:
            return p["id"]
    return data[0]["id"]


@lru_cache(maxsize=512)
def get_player_game_stats(player_id: int, per_page: int = 15) -> list:
    """Recent game stats for a player, newest first. Cached per player."""
    data = _get("/stats", {
        "player_ids[]": player_id,
        "seasons[]":    _season(),
        "per_page":     per_page,
    }).get("data", [])
    data.sort(key=lambda s: s.get("game", {}).get("date", ""), reverse=True)
    return data


# ---------------------------------------------------------------------------
# Box scores (for results settlement)
# ---------------------------------------------------------------------------

def get_stats_on_date(target_date) -> list:
    """All player stats for games on a specific date (box scores)."""
    date_str = target_date.isoformat() if hasattr(target_date, "isoformat") else str(target_date)
    return _get("/stats", {"dates[]": date_str, "per_page": 100}).get("data", [])
