"""
Travel fatigue model for NBA teams.

Research findings:
- Every 500 km traveled reduces win probability ~4%
- Westward travel is significantly worse than eastward (circadian disruption)
- Away → Away (no home rest): 39.2% win rate
- 3rd game in 4 nights on the road: severe disadvantage

Sources:
- PMC peer-reviewed: https://pmc.ncbi.nlm.nih.gov/articles/PMC8636381/
- ScienceDaily 25,000-game study: https://www.sciencedaily.com/releases/2024/05/240501091642.htm
"""

import math
from predictor.nba_client import find_team_id as _nba_find_team_id, get_team_games as _nba_get_team_games

# All 30 NBA team home city coordinates (lat, lon)
TEAM_COORDS: dict[str, tuple[float, float]] = {
    "Atlanta Hawks":           (33.7573,  -84.3963),
    "Boston Celtics":          (42.3662,  -71.0621),
    "Brooklyn Nets":           (40.6826,  -73.9754),
    "Charlotte Hornets":       (35.2251,  -80.8392),
    "Chicago Bulls":           (41.8807,  -87.6742),
    "Cleveland Cavaliers":     (41.4965,  -81.6882),
    "Dallas Mavericks":        (32.7905,  -96.8103),
    "Denver Nuggets":          (39.7487, -105.0077),
    "Detroit Pistons":         (42.3411,  -83.0552),
    "Golden State Warriors":   (37.7680, -122.3877),
    "Houston Rockets":         (29.7508,  -95.3621),
    "Indiana Pacers":          (39.7640,  -86.1555),
    "Los Angeles Clippers":    (34.0430, -118.2673),
    "Los Angeles Lakers":      (34.0430, -118.2673),
    "Memphis Grizzlies":       (35.1381,  -90.0505),
    "Miami Heat":              (25.7814,  -80.1870),
    "Milwaukee Bucks":         (43.0451,  -87.9170),
    "Minnesota Timberwolves":  (44.9795,  -93.2760),
    "New Orleans Pelicans":    (29.9490,  -90.0821),
    "New York Knicks":         (40.7505,  -73.9934),
    "Oklahoma City Thunder":   (35.4634,  -97.5151),
    "Orlando Magic":           (28.5392,  -81.3836),
    "Philadelphia 76ers":      (39.9012,  -75.1720),
    "Phoenix Suns":            (33.4457, -112.0712),
    "Portland Trail Blazers":  (45.5316, -122.6668),
    "Sacramento Kings":        (38.5802, -121.4997),
    "San Antonio Spurs":       (29.4269,  -98.4375),
    "Toronto Raptors":         (43.6435,  -79.3791),
    "Utah Jazz":               (40.7683, -111.9011),
    "Washington Wizards":      (38.8981,  -77.0209),
}

# Win probability penalty per 500 km traveled (based on research)
DIST_PENALTY_PER_500KM = 0.04

# Westward travel multiplier (westward is harder on circadian rhythm)
WEST_TRAVEL_MULTIPLIER = 1.35


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points in kilometers."""
    R = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (math.sin(d_lat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(d_lon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
def get_recent_road_games(team_name: str, n: int = 5) -> list[dict]:
    """
    Returns last n games for a team: [{date, home_away, opponent_city}]
    Used to detect road trip sequences.
    """
    team_id = _nba_find_team_id(team_name)
    if not team_id:
        return []
    try:
        raw_games = _nba_get_team_games(team_id)[:n]
        games = []
        for g in raw_games:
            is_away  = g["visitor_team"]["id"] == team_id
            opp_team = g["home_team"] if is_away else g["visitor_team"]
            opp_city = opp_team.get("city", "")
            games.append({
                "date":     g.get("date", ""),
                "is_away":  is_away,
                "opp_city": opp_city,
            })
        return games
    except Exception:
        return []
def get_travel_fatigue(team_name: str, is_away: bool, opponent_name: str) -> float:
    """
    Returns a win probability penalty (negative float) for a team
    based on travel required to reach today's game.

    0.0   = no fatigue (home game or well-rested)
    -0.05 = moderate fatigue (long road trip, unfavorable direction)
    -0.10 = severe fatigue (multiple consecutive road games, westward)
    """
    if not is_away:
        # Playing at home — no travel penalty
        return 0.0

    team_coords     = TEAM_COORDS.get(team_name)
    opponent_coords = TEAM_COORDS.get(opponent_name)

    if not team_coords or not opponent_coords:
        return 0.0

    home_lat, home_lon   = team_coords
    away_lat, away_lon   = opponent_coords

    # Distance from team's home city to opponent's city
    dist_km = _haversine_km(home_lat, home_lon, away_lat, away_lon)

    # Base distance penalty
    base_penalty = (dist_km / 500.0) * DIST_PENALTY_PER_500KM

    # Directional penalty: westward travel (lon decreases) is worse
    lon_diff = away_lon - home_lon   # negative = traveling west
    if lon_diff < -15:   # significant westward travel
        base_penalty *= WEST_TRAVEL_MULTIPLIER
    elif lon_diff > 15:  # eastward travel (less disruptive)
        base_penalty *= 0.75

    # Check recent road game sequence for fatigue accumulation
    recent = get_recent_road_games(team_name, n=4)
    consecutive_road = sum(1 for g in recent if g["is_away"])
    if consecutive_road >= 3:
        base_penalty *= 1.25   # 3+ consecutive road games = extra fatigue
    elif consecutive_road >= 2:
        base_penalty *= 1.10

    # Cap the penalty at 10%
    penalty = min(base_penalty, 0.10)
    return round(-penalty, 4)


def get_travel_adjustment(home_team: str, away_team: str) -> dict:
    """
    Returns travel adjustments for both teams.
    {home_adj: float, away_adj: float}
    Both are win probability adjustments (negative = penalty).
    Home team rarely travels so home_adj is usually 0.
    """
    away_adj = get_travel_fatigue(away_team, is_away=True,  opponent_name=home_team)
    home_adj = get_travel_fatigue(home_team, is_away=False, opponent_name=away_team)
    return {"home_adj": home_adj, "away_adj": away_adj}
