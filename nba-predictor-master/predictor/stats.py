"""
NBA team stats via balldontlie.io.
Replaces nba_api to avoid stats.nba.com cloud IP blocking.
"""

from datetime import datetime, date
from predictor.nba_client import find_team_id, get_team_games


def get_season_stats():
    """No-op — season stats are now derived from recent form in main.py."""
    return None


def get_recent_form(team_name: str, n: int = 10) -> dict:
    """
    Returns a team's recent performance over last n finished games:
    win_rate, avg_pts, avg_opp_pts, avg_margin
    """
    team_id = find_team_id(team_name)
    if not team_id:
        return {}
    try:
        games = get_team_games(team_id)[:n]
        if not games:
            return {}

        wins, pts_list, opp_list, margin_list = 0, [], [], []
        for g in games:
            is_home   = g["home_team"]["id"] == team_id
            team_score = g["home_team_score"]    if is_home else g["visitor_team_score"]
            opp_score  = g["visitor_team_score"] if is_home else g["home_team_score"]
            pts_list.append(team_score)
            opp_list.append(opp_score)
            margin = team_score - opp_score
            margin_list.append(margin)
            if margin > 0:
                wins += 1

        n_games = len(pts_list)
        return {
            "games":       n_games,
            "wins":        wins,
            "win_rate":    round(wins / n_games, 4),
            "avg_pts":     round(sum(pts_list) / n_games, 1),
            "avg_opp_pts": round(sum(opp_list)  / n_games, 1),
            "avg_margin":  round(sum(margin_list) / n_games, 2),
        }
    except Exception:
        return {}


def get_rest_days(team_name: str) -> int:
    """Days since this team last played (0 = back-to-back)."""
    team_id = find_team_id(team_name)
    if not team_id:
        return 2
    try:
        games = get_team_games(team_id)
        if not games:
            return 2
        last_date = datetime.strptime(games[0]["date"][:10], "%Y-%m-%d").date()
        return max(0, (date.today() - last_date).days)
    except Exception:
        return 2


def get_head_to_head(team1_name: str, team2_name: str, n: int = 10) -> dict:
    """Head-to-head record between two teams this season."""
    team1_id = find_team_id(team1_name)
    team2_id = find_team_id(team2_name)
    if not team1_id or not team2_id:
        return {"team1_wins": 0, "team2_wins": 0, "games": 0}
    try:
        all_games = get_team_games(team1_id, per_page=50)
        h2h = [
            g for g in all_games
            if {g["home_team"]["id"], g["visitor_team"]["id"]} == {team1_id, team2_id}
        ][:n]
        if not h2h:
            return {"team1_wins": 0, "team2_wins": 0, "games": 0}

        team1_wins = 0
        for g in h2h:
            is_home  = g["home_team"]["id"] == team1_id
            t1_score = g["home_team_score"]    if is_home else g["visitor_team_score"]
            t2_score = g["visitor_team_score"] if is_home else g["home_team_score"]
            if t1_score > t2_score:
                team1_wins += 1

        return {
            "team1_wins": team1_wins,
            "team2_wins": len(h2h) - team1_wins,
            "games":      len(h2h),
        }
    except Exception:
        return {"team1_wins": 0, "team2_wins": 0, "games": 0}
