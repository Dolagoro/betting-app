"""
Scrapes NBA injury reports from ESPN's public API.
Estimates point impact of missing players.
"""

import requests

ESPN_INJURIES_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def get_injury_report() -> dict[str, list[dict]]:
    """
    Returns {team_name: [{"player": ..., "status": ..., "pts_avg": ...}, ...]}
    Status: "Out", "Doubtful", "Questionable", "Day-To-Day"
    """
    try:
        resp = requests.get(ESPN_INJURIES_URL, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        report = {}
        for team_entry in data.get("injuries", []):
            team_name = team_entry.get("team", {}).get("displayName", "")
            injuries  = []
            for inj in team_entry.get("injuries", []):
                athlete = inj.get("athlete", {})
                status  = inj.get("status", "")
                stats   = athlete.get("statistics", {})

                # Try to get points per game
                pts = 0.0
                for cat in stats.get("splits", {}).get("categories", []):
                    for stat in cat.get("stats", []):
                        if stat.get("abbreviation") == "PTS":
                            try:
                                pts = float(stat.get("value", 0))
                            except (ValueError, TypeError):
                                pts = 0.0

                if status in ("Out", "Doubtful", "Questionable", "Day-To-Day"):
                    injuries.append({
                        "player": athlete.get("displayName", "Unknown"),
                        "status": status,
                        "pts_avg": pts,
                    })

            if injuries:
                report[team_name] = injuries

        return report
    except Exception:
        return {}


def estimate_injury_impact(team_name: str, injury_report: dict) -> float:
    """
    Returns estimated point penalty for a team based on injured players.
    Negative means team is weakened.
    """
    injuries = injury_report.get(team_name, [])
    impact   = 0.0

    for inj in injuries:
        pts    = inj.get("pts_avg", 0)
        status = inj.get("status", "")

        # Probability player misses the game
        miss_prob = {"Out": 1.0, "Doubtful": 0.75,
                     "Questionable": 0.4, "Day-To-Day": 0.2}.get(status, 0)

        # Estimated scoring loss (replacements typically cover ~40% of production)
        net_loss = pts * miss_prob * 0.6

        if pts >= 20:
            impact -= net_loss * 1.2   # star player premium
        elif pts >= 12:
            impact -= net_loss
        elif pts >= 5:
            impact -= net_loss * 0.8

    return round(impact, 2)
