"""
Advanced NBA team stats scraped from Basketball Reference.

Dean Oliver's Four Factors (explain ~90% of point differential):
  1. eFG%  — Effective Field Goal % (accounts for 3pt value)
  2. TOV%  — Turnover % per possession
  3. ORB%  — Offensive Rebound %
  4. FTr   — Free Throw rate (FTA/FGA)

Also fetches: ORtg, DRtg, Pace, Net Rating per 100 possessions.
These are far more predictive than raw points per game.
"""

import time
import pandas as pd
import requests
from functools import lru_cache

from predictor.season import get_bref_season_label

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.google.com/",
}


def _advanced_url() -> str:
    return f"https://www.basketball-reference.com/leagues/NBA_{get_bref_season_label()}.html"


def _ratings_url() -> str:
    return f"https://www.basketball-reference.com/leagues/NBA_{get_bref_season_label()}_ratings.html"

# Team name normalization: bref uses city+nickname, we may get different formats
BREF_NAME_MAP = {
    "Los Angeles Lakers":   ["L.A. Lakers", "Lakers"],
    "Los Angeles Clippers": ["L.A. Clippers", "Clippers"],
    "Golden State Warriors": ["Golden State", "Warriors"],
    "Oklahoma City Thunder": ["Oklahoma City", "Thunder"],
    "Portland Trail Blazers": ["Portland", "Trail Blazers"],
    "San Antonio Spurs": ["San Antonio", "Spurs"],
    "New Orleans Pelicans": ["New Orleans", "Pelicans"],
    "Minnesota Timberwolves": ["Minnesota", "Timberwolves"],
    "Memphis Grizzlies": ["Memphis", "Grizzlies"],
    "Toronto Raptors": ["Toronto", "Raptors"],
    "Utah Jazz": ["Utah", "Jazz"],
    "Sacramento Kings": ["Sacramento", "Kings"],
    "Denver Nuggets": ["Denver", "Nuggets"],
    "Phoenix Suns": ["Phoenix", "Suns"],
    "Dallas Mavericks": ["Dallas", "Mavericks"],
    "Houston Rockets": ["Houston", "Rockets"],
    "Miami Heat": ["Miami", "Heat"],
    "Orlando Magic": ["Orlando", "Magic"],
    "Charlotte Hornets": ["Charlotte", "Hornets"],
    "Washington Wizards": ["Washington", "Wizards"],
    "Atlanta Hawks": ["Atlanta", "Hawks"],
    "Detroit Pistons": ["Detroit", "Pistons"],
    "Cleveland Cavaliers": ["Cleveland", "Cavaliers"],
    "Indiana Pacers": ["Indiana", "Pacers"],
    "Chicago Bulls": ["Chicago", "Bulls"],
    "Milwaukee Bucks": ["Milwaukee", "Bucks"],
    "New York Knicks": ["New York", "Knicks"],
    "Brooklyn Nets": ["Brooklyn", "Nets"],
    "Boston Celtics": ["Boston", "Celtics"],
    "Philadelphia 76ers": ["Philadelphia", "76ers"],
}


@lru_cache(maxsize=1)
def _fetch_advanced_df() -> pd.DataFrame | None:
    """
    Scrapes Basketball Reference team advanced stats table.
    Returns DataFrame with columns: TEAM, ORTG, DRTG, NET_RTG, PACE,
    EFG_PCT, TOV_PCT, ORB_PCT, FTR
    Cached for the session.
    """
    try:
        time.sleep(1.0)  # be respectful to bref
        resp = requests.get(_advanced_url(), headers=HEADERS, timeout=15)
        resp.raise_for_status()
        dfs = pd.read_html(resp.text, flavor="html5lib")

        for df in dfs:
            # Find the misc/advanced table with ORtg and DRtg
            cols = [str(c).upper() for c in df.columns]
            if "ORTG" in cols or "O_RTG" in cols or any("OFF" in c and "RTG" in c for c in cols):
                df.columns = cols
                df = df[df.apply(lambda r: str(r.iloc[0]).lower() not in
                                 ("team", "nan", "league average", ""), axis=1)].copy()
                return _normalize_advanced(df)

        # Fallback: try a more specific URL
        time.sleep(1.5)
        resp2 = requests.get(
            _ratings_url(),
            headers=HEADERS,
            timeout=15,
        )
        dfs2 = pd.read_html(resp2.text, flavor="html5lib")
        for df in dfs2:
            cols = [str(c).upper() for c in df.columns]
            if "ORTG" in cols or any("OFF" in c for c in cols):
                df.columns = cols
                df = df[df.apply(lambda r: str(r.iloc[0]).lower() not in
                                 ("team", "nan", "league average", ""), axis=1)].copy()
                return _normalize_advanced(df)

    except Exception:
        pass

    return None


def _normalize_advanced(df: pd.DataFrame) -> pd.DataFrame:
    """Rename columns to standard keys."""
    col_map = {}
    for c in df.columns:
        cu = c.upper()
        if cu in ("TEAM", "FRANCHISE", "SQUAD"):
            col_map[c] = "TEAM"
        elif cu in ("ORTG", "O_RTG", "OFFRTG", "OFF_RTG"):
            col_map[c] = "ORTG"
        elif cu in ("DRTG", "D_RTG", "DEFRTG", "DEF_RTG"):
            col_map[c] = "DRTG"
        elif "NET" in cu and "RTG" in cu:
            col_map[c] = "NET_RTG"
        elif cu in ("PACE",):
            col_map[c] = "PACE"
        elif "EFG" in cu or ("EFF" in cu and "FG" in cu):
            col_map[c] = "EFG_PCT"
        elif "TOV" in cu and "%" in cu:
            col_map[c] = "TOV_PCT"
        elif "ORB" in cu and "%" in cu:
            col_map[c] = "ORB_PCT"
        elif cu in ("FTR", "FT_RATE", "FTA/FGA"):
            col_map[c] = "FTR"
    df = df.rename(columns=col_map)
    return df


def get_team_advanced_stats(team_name: str) -> dict:
    """
    Returns advanced stats for a team.
    {ortg, drtg, net_rtg, pace, efg_pct, tov_pct, orb_pct, ftr}
    Falls back to league-average defaults if unavailable.
    """
    defaults = {
        "ortg": 114.0, "drtg": 114.0, "net_rtg": 0.0,
        "pace": 100.0, "efg_pct": 0.530, "tov_pct": 0.133,
        "orb_pct": 0.270, "ftr": 0.200,
    }

    df = _fetch_advanced_df()
    if df is None or df.empty or "TEAM" not in df.columns:
        return defaults

    # Try to match team name
    team_lower = team_name.lower()
    aliases = [team_name] + BREF_NAME_MAP.get(team_name, [])

    row = None
    for alias in aliases:
        mask = df["TEAM"].str.lower().str.contains(alias.lower().split()[-1], na=False)
        if mask.any():
            row = df[mask].iloc[0]
            break

    if row is None:
        return defaults

    def _get(col, default):
        if col in df.columns:
            try:
                return float(str(row.get(col, default)).replace("%", "") or default)
            except (ValueError, TypeError):
                return default
        return default

    ortg    = _get("ORTG",    114.0)
    drtg    = _get("DRTG",    114.0)
    net_rtg = _get("NET_RTG", ortg - drtg)
    pace    = _get("PACE",    100.0)
    efg_pct = _get("EFG_PCT", 0.530)
    tov_pct = _get("TOV_PCT", 0.133)
    orb_pct = _get("ORB_PCT", 0.270)
    ftr     = _get("FTR",     0.200)

    # Normalize percentages that might be stored as 53.0 instead of 0.530
    if efg_pct > 1:  efg_pct /= 100
    if tov_pct > 1:  tov_pct /= 100
    if orb_pct > 1:  orb_pct /= 100
    if ftr     > 1:  ftr     /= 100

    return {
        "ortg":    ortg,
        "drtg":    drtg,
        "net_rtg": net_rtg,
        "pace":    pace,
        "efg_pct": round(efg_pct, 4),
        "tov_pct": round(tov_pct, 4),
        "orb_pct": round(orb_pct, 4),
        "ftr":     round(ftr, 4),
    }


def get_four_factors_edge(home_stats: dict, away_stats: dict) -> dict:
    """
    Computes the Four Factors differential between home and away teams.
    Returns a dict with edge values (positive = home advantage):
    {efg_edge, tov_edge, orb_edge, ftr_edge, net_rtg_edge}
    """
    return {
        "efg_edge":     round(home_stats["efg_pct"] - away_stats["efg_pct"], 4),
        "tov_edge":     round(away_stats["tov_pct"] - home_stats["tov_pct"], 4),  # higher away TOV = home edge
        "orb_edge":     round(home_stats["orb_pct"] - away_stats["orb_pct"], 4),
        "ftr_edge":     round(home_stats["ftr"]     - away_stats["ftr"],     4),
        "net_rtg_edge": round(home_stats["net_rtg"] - away_stats["net_rtg"], 4),
        "pace_avg":     round((home_stats["pace"] + away_stats["pace"]) / 2,  1),
    }
