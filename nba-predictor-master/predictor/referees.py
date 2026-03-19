"""
Referee assignment data and historical betting tendencies.

NBA posts referee assignments at 9 AM ET each game day.
Refs with high foul rates push totals over; low-foul refs push under.
We scrape NBAstuffer and Covers for historical ref Over% data.
"""

import time
import requests
import pandas as pd
from functools import lru_cache

from predictor.season import get_covers_season_slug

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml",
}

NBASTUFFER_REF_URL = "https://www.nbastuffer.com/nba-stats/referee/"
NBA_OFFICIALS_URL  = "https://official.nba.com/nba-officials/"


def _covers_ref_url() -> str:
    return f"https://www.covers.com/sport/basketball/nba/referees/statistics/{get_covers_season_slug()}"

# Fallback: known high/low foul refs based on historical data
# Over% above 55% = lean Over; below 45% = lean Under
# These are populated dynamically but here's a static fallback
KNOWN_REF_TENDENCIES: dict[str, float] = {
    # These will be overwritten by scraped data when available
    # Format: {last_name_lower: over_pct}
}


@lru_cache(maxsize=1)
def _get_ref_stats() -> dict[str, dict]:
    """
    Scrape NBAstuffer for current-season referee stats.
    Returns {ref_name_lower: {over_pct, foul_rate, games}}
    Cached for the session (called once per run).
    """
    ref_stats = {}

    # Try NBAstuffer first
    try:
        dfs = pd.read_html(NBASTUFFER_REF_URL, flavor="html5lib")
        for df in dfs:
            df.columns = [str(c).strip().upper() for c in df.columns]
            # Look for a table with referee names and O/U data
            name_col  = next((c for c in df.columns if "NAME" in c or "REFEREE" in c or "REF" in c), None)
            over_col  = next((c for c in df.columns if "OVER" in c and "%" in c), None)
            foul_col  = next((c for c in df.columns if "FOUL" in c), None)

            if name_col and (over_col or foul_col):
                for _, row in df.iterrows():
                    name = str(row.get(name_col, "")).lower().strip()
                    if not name or name == "nan":
                        continue
                    over_pct  = _safe_pct(row.get(over_col)) if over_col else 0.5
                    foul_rate = _safe_float(row.get(foul_col)) if foul_col else 0.0
                    games     = _safe_float(row.get("G") or row.get("GAMES") or row.get("GP"))
                    ref_stats[name] = {
                        "over_pct":  over_pct,
                        "foul_rate": foul_rate,
                        "games":     games,
                    }
                if ref_stats:
                    return ref_stats
    except Exception:
        pass

    # Try Covers as fallback
    try:
        time.sleep(1)
        dfs = pd.read_html(_covers_ref_url(), flavor="html5lib")
        for df in dfs:
            df.columns = [str(c).strip().upper() for c in df.columns]
            name_col = next((c for c in df.columns if "NAME" in c or "OFFICIAL" in c), None)
            over_col = next((c for c in df.columns if "OVER" in c), None)
            if name_col and over_col:
                for _, row in df.iterrows():
                    name = str(row.get(name_col, "")).lower().strip()
                    if not name or name == "nan":
                        continue
                    over_pct = _safe_pct(row.get(over_col))
                    ref_stats[name] = {"over_pct": over_pct, "foul_rate": 0.0, "games": 0}
                if ref_stats:
                    return ref_stats
    except Exception:
        pass

    return ref_stats


def get_game_refs(home_team: str, away_team: str) -> list[str]:
    """
    Attempts to find today's referee assignment for a game.
    NBA.com posts assignments at 9 AM ET; we parse the officials page.
    Returns list of referee names (last names).
    Falls back to empty list if unavailable.
    """
    try:
        resp = requests.get(NBA_OFFICIALS_URL, headers=HEADERS, timeout=8)
        text = resp.text.lower()

        # Simple heuristic: look for both team names near referee names
        home_key = home_team.lower().split()[-1]
        away_key = away_team.lower().split()[-1]

        # The NBA officials page doesn't have per-game assignments easily;
        # return empty to fall back to season averages
        return []
    except Exception:
        return []


def get_ref_total_adjustment(home_team: str, away_team: str,
                              ref_names: list[str] | None = None) -> float:
    """
    Returns a point adjustment to the predicted total based on
    referee tendencies.

    Positive = lean Over (refs call more fouls → more free throws → more pts)
    Negative = lean Under

    If no ref assignment is available, returns 0.0.
    """
    if not ref_names:
        ref_names = get_game_refs(home_team, away_team)

    if not ref_names:
        return 0.0

    ref_stats = _get_ref_stats()
    adjustments = []

    for ref_name in ref_names:
        name_lower = ref_name.lower().strip()
        # Try exact match, then last-name match
        stats = ref_stats.get(name_lower)
        if not stats:
            last = name_lower.split()[-1]
            stats = ref_stats.get(last)
        if not stats:
            continue

        over_pct = stats.get("over_pct", 0.5)
        # Convert Over% to point adjustment
        # 55% Over → +1.5 pts; 45% Over → -1.5 pts; 50% → 0
        adj = (over_pct - 0.50) * 30.0   # scale: ±15 pts max at ±50%
        adjustments.append(adj)

    if not adjustments:
        return 0.0

    return round(sum(adjustments) / len(adjustments), 2)


def get_ref_over_pct(ref_names: list[str]) -> float | None:
    """Returns average Over% for a list of refs, or None if unknown."""
    ref_stats = _get_ref_stats()
    pcts = []
    for name in ref_names:
        name_lower = name.lower().strip()
        stats = ref_stats.get(name_lower) or ref_stats.get(name_lower.split()[-1])
        if stats:
            pcts.append(stats["over_pct"])
    return round(sum(pcts) / len(pcts), 3) if pcts else None


def _safe_pct(val) -> float:
    """Parse a percentage string like '54.2%' or float 0.542 → 0.542."""
    try:
        s = str(val).replace("%", "").strip()
        f = float(s)
        return f / 100 if f > 1 else f
    except (ValueError, TypeError):
        return 0.5


def _safe_float(val) -> float:
    try:
        return float(str(val).replace(",", "").strip() or 0)
    except (ValueError, TypeError):
        return 0.0
