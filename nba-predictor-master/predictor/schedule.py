"""
NBA schedule and results via balldontlie.io.
Replaces nba_api to avoid stats.nba.com cloud IP blocking.
"""

from datetime import date, timedelta
from predictor.nba_client import get_games_on_date, get_stats_on_date


def get_todays_games() -> list[dict]:
    """Returns today's NBA games."""
    try:
        games = get_games_on_date(date.today())
        return [
            {
                "nba_game_id":  str(g["id"]),
                "home_team_id": g["home_team"]["id"],
                "away_team_id": g["visitor_team"]["id"],
                "status":       g.get("status", ""),
            }
            for g in games
        ]
    except Exception:
        return []


def get_results(target_date=None) -> list[dict]:
    """Final scores for a given date (default: yesterday)."""
    if target_date is None:
        target_date = date.today() - timedelta(days=1)
    try:
        games = get_games_on_date(target_date)
        print(f"  balldontlie returned {len(games)} game(s) for {target_date}")
        results = []
        for g in games:
            status  = g.get("status", "")
            h_score = g.get("home_team_score")
            v_score = g.get("visitor_team_score")
            home    = g["home_team"]["full_name"]
            away    = g["visitor_team"]["full_name"]
            print(f"    {away} @ {home} — status: {status!r}  scores: {v_score}-{h_score}")
            if h_score is None or v_score is None:
                print(f"      Skipping (no score yet)")
                continue
            if isinstance(status, str) and status and "final" not in status.lower():
                print(f"      Skipping (not final: {status!r})")
                continue
            results.append({
                "nba_game_id": str(g["id"]),
                "home_team":   home,
                "away_team":   away,
                "home_score":  int(h_score),
                "away_score":  int(v_score),
                "status":      status,
            })
        print(f"  {len(results)} final game(s) ready to settle")
        return results
    except Exception as e:
        print(f"  get_results error: {e}")
        return []


def get_player_box_scores(target_date=None) -> dict:
    """
    Player stats for games on target_date (default: yesterday).
    Returns {player_name_lower: {pts, reb, ast, 3pm}}
    """
    if target_date is None:
        target_date = date.today() - timedelta(days=1)
    try:
        stats = get_stats_on_date(target_date)
        player_map = {}
        for s in stats:
            name = f"{s['player']['first_name']} {s['player']['last_name']}".lower().strip()
            if not name:
                continue
            player_map[name] = {
                "pts": int(s.get("pts")  or 0),
                "reb": int(s.get("reb")  or 0),
                "ast": int(s.get("ast")  or 0),
                "3pm": int(s.get("fg3m") or 0),
            }
        return player_map
    except Exception:
        return {}


def match_odds_to_nba(odds_games: list, nba_games: list, nba_results: list) -> list:
    """Matches Odds API game IDs to nba results using team name fuzzy matching."""
    for og in odds_games:
        odds_home = og["home_team"].lower()
        odds_away = og["away_team"].lower()
        for result in nba_results:
            nba_home = result["home_team"].lower()
            nba_away = result["away_team"].lower()
            home_match = any(part in odds_home or part in nba_home
                             for part in nba_home.split() if len(part) > 3)
            away_match = any(part in odds_away or part in nba_away
                             for part in nba_away.split() if len(part) > 3)
            if home_match and away_match:
                og["nba_game_id"] = result["nba_game_id"]
                og["home_score"]  = result["home_score"]
                og["away_score"]  = result["away_score"]
                break
    return odds_games
