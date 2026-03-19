"""
Player recent game stats via balldontlie.io.
Replaces nba_api to avoid stats.nba.com cloud IP blocking.
"""

import math
from predictor.nba_client import find_player_id, get_player_game_stats


def get_player_recent_stats(player_name: str, n: int = 10) -> dict:
    """
    Returns rolling averages and std devs for a player's last n games.
    {player, games, avg_pts, std_pts, avg_reb, std_reb, avg_ast, std_ast, avg_3pm, std_3pm}
    Returns empty dict if player not found or insufficient data.
    """
    player_id = find_player_id(player_name)
    if not player_id:
        return {}
    try:
        stats = get_player_game_stats(player_id)[:n]
        if len(stats) < 3:
            return {}

        def _avg(vals):
            return round(sum(vals) / len(vals), 2) if vals else 0.0

        def _std(vals):
            if len(vals) < 2:
                return 4.0
            avg = sum(vals) / len(vals)
            return round(math.sqrt(sum((v - avg) ** 2 for v in vals) / (len(vals) - 1)), 2)

        pts  = [s.get("pts")  or 0 for s in stats]
        reb  = [s.get("reb")  or 0 for s in stats]
        ast  = [s.get("ast")  or 0 for s in stats]
        fg3m = [s.get("fg3m") or 0 for s in stats]

        return {
            "player":  player_name,
            "games":   len(stats),
            "avg_pts": _avg(pts),  "std_pts": _std(pts),
            "avg_reb": _avg(reb),  "std_reb": _std(reb),
            "avg_ast": _avg(ast),  "std_ast": _std(ast),
            "avg_3pm": _avg(fg3m), "std_3pm": _std(fg3m),
        }
    except Exception:
        return {}
