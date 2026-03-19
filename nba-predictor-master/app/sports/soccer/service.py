"""La Liga soccer adapter and predictor."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any
import unicodedata

import requests

from app.core.config import get_settings
from app.services.odds.the_odds_api import best_market, fetch_odds
from app.services.predictions.cache import load_cache, save_cache
from app.sports.soccer.leagues import LA_LIGA


SOCCER_BASE_URL = "https://api.football-data.org/v4"


class LaLigaAdapter:
    sport = "soccer"
    league = "la-liga"
    label = "La Liga"
    cache_slug = "soccer_la_liga"

    def get_analysis(self, force_refresh: bool = False) -> dict[str, Any]:
        if not force_refresh:
            cached = load_cache(self.cache_slug)
            if cached:
                return cached

        generated_at = datetime.utcnow().isoformat()
        source_status: dict[str, str] = {}

        try:
            fixtures = self.get_fixtures()
            source_status["fixtures"] = "ok"
        except Exception as exc:
            fixtures = []
            source_status["fixtures"] = f"error: {exc}"

        try:
            standings = self.get_standings()
            source_status["standings"] = "ok"
        except Exception as exc:
            standings = {}
            source_status["standings"] = f"error: {exc}"

        try:
            recent_matches = self.get_recent_results()
            source_status["recent_results"] = "ok"
        except Exception as exc:
            recent_matches = []
            source_status["recent_results"] = f"error: {exc}"

        try:
            odds = self.get_odds()
            source_status["odds"] = "ok"
        except Exception as exc:
            odds = {}
            source_status["odds"] = f"error: {exc}"

        recent_by_team = build_recent_team_form(recent_matches)
        events = []
        picks = []
        factor_tracker: dict[str, list[float]] = defaultdict(list)

        for fixture in fixtures:
            matched_odds = find_matching_odds(fixture, odds)
            event = self.analyze_fixture(fixture, matched_odds, standings, recent_by_team)
            events.append(event)
            for insight in event["insights"]:
                if isinstance(insight["impact"], (float, int)):
                    factor_tracker[insight["factor"]].append(float(insight["impact"]))
            if event.get("recommendation"):
                picks.append(event["recommendation"])

        picks.sort(key=lambda item: (item["edge"], item["confidence"]), reverse=True)
        for index, pick in enumerate(picks[: get_settings().max_daily_bets], start=1):
            pick["rank"] = index
        picks = picks[: get_settings().max_daily_bets]

        analysis = {
            "sport": self.sport,
            "league": self.league,
            "label": self.label,
            "generated_at": generated_at,
            "events": events,
            "picks": picks,
            "summary_cards": build_soccer_summary(events, picks),
            "source_status": source_status,
            "insights": {
                "sport": self.sport,
                "league": self.league,
                "generated_at": generated_at,
                "total_events": len(events),
                "total_picks": len(picks),
                "factor_summary": [
                    {
                        "factor": factor,
                        "average_impact": round(sum(values) / len(values), 4),
                        "average_absolute_impact": round(sum(abs(v) for v in values) / len(values), 4),
                    }
                    for factor, values in sorted(factor_tracker.items(), key=lambda item: sum(abs(v) for v in item[1]), reverse=True)
                ],
                "source_status": source_status,
                "notes": [
                    "La Liga is driven by a transparent rule-based model, not a trained probabilistic forecast.",
                    "Confidence is reduced when standings, recent form, or market coverage are incomplete.",
                ],
            },
        }
        save_cache(self.cache_slug, analysis)
        return analysis

    def headers(self) -> dict[str, str]:
        return {"X-Auth-Token": get_settings().soccer_api_key}

    def get_fixtures(self) -> list[dict[str, Any]]:
        today = date.today()
        end = today + timedelta(days=7)
        data = self._get(
            f"/competitions/{LA_LIGA['competition_code']}/matches",
            {"dateFrom": today.isoformat(), "dateTo": end.isoformat()},
        )
        fixtures = []
        for match in data.get("matches", []):
            if match.get("status") not in {"SCHEDULED", "TIMED"}:
                continue
            fixtures.append(
                {
                    "event_id": str(match["id"]),
                    "event_time": match["utcDate"],
                    "home_team": match["homeTeam"]["name"],
                    "away_team": match["awayTeam"]["name"],
                    "matchday": match.get("matchday"),
                    "status": match.get("status", "SCHEDULED").lower(),
                }
            )
        return fixtures

    def get_recent_results(self) -> list[dict[str, Any]]:
        today = date.today()
        start = today - timedelta(days=45)
        data = self._get(
            f"/competitions/{LA_LIGA['competition_code']}/matches",
            {"dateFrom": start.isoformat(), "dateTo": today.isoformat(), "status": "FINISHED"},
        )
        return data.get("matches", [])

    def get_standings(self) -> dict[str, Any]:
        data = self._get(f"/competitions/{LA_LIGA['competition_code']}/standings")
        rows = {}
        for table in data.get("standings", []):
            for row in table.get("table", []):
                rows[row["team"]["name"]] = {
                    "position": row.get("position"),
                    "points": row.get("points"),
                    "goal_difference": row.get("goalDifference", 0),
                    "won": row.get("won", 0),
                    "draw": row.get("draw", 0),
                    "lost": row.get("lost", 0),
                }
        return rows

    def get_odds(self) -> dict[str, Any]:
        raw = fetch_odds(LA_LIGA["odds_sport_key"], "h2h,totals,both_teams_to_score", regions="eu")
        odds_map = {}
        for event in raw:
            event_id = str(event.get("id"))
            bookmakers = event.get("bookmakers", [])
            markets = []

            h2h = best_market(bookmakers, "h2h")
            if h2h:
                markets.append(
                    {
                        "market_type": "moneyline",
                        "label": "Match Winner",
                        "outcomes": [
                            {"label": outcome.get("name"), "odds": outcome.get("price"), "line": outcome.get("point")}
                            for outcome in h2h.get("outcomes", [])
                        ],
                    }
                )
                double_chance = derive_double_chance_market(h2h.get("outcomes", []))
                if double_chance:
                    markets.append(double_chance)

            totals = best_market(bookmakers, "totals")
            if totals:
                markets.append(
                    {
                        "market_type": "total_goals",
                        "label": "Goals O/U",
                        "outcomes": [
                            {"label": outcome.get("name"), "odds": outcome.get("price"), "line": outcome.get("point")}
                            for outcome in totals.get("outcomes", [])
                        ],
                    }
                )

            btts = best_market(bookmakers, "both_teams_to_score")
            if btts:
                markets.append(
                    {
                        "market_type": "both_teams_to_score",
                        "label": "Both Teams To Score",
                        "outcomes": [
                            {"label": outcome.get("name"), "odds": outcome.get("price"), "line": outcome.get("point")}
                            for outcome in btts.get("outcomes", [])
                        ],
                    }
                )
            odds_map[event_id] = {
                "event_id": event_id,
                "event_time": event.get("commence_time"),
                "home_team": event.get("home_team", ""),
                "away_team": event.get("away_team", ""),
                "markets": [market for market in markets if market],
            }
        return odds_map

    def analyze_fixture(
        self,
        fixture: dict[str, Any],
        odds_payload: dict[str, Any],
        standings: dict[str, Any],
        recent_by_team: dict[str, Any],
    ) -> dict[str, Any]:
        home = fixture["home_team"]
        away = fixture["away_team"]
        home_form = recent_by_team.get(home, default_team_form())
        away_form = recent_by_team.get(away, default_team_form())
        home_rank = standings.get(home, {})
        away_rank = standings.get(away, {})

        score = 0.0
        factors = []

        form_edge = ((home_form["points_per_match"] - away_form["points_per_match"]) * 0.18)
        goal_edge = ((home_form["goal_diff_per_match"] - away_form["goal_diff_per_match"]) * 0.08)
        table_edge = 0.0
        if home_rank and away_rank and home_rank.get("position") and away_rank.get("position"):
            table_edge = ((away_rank["position"] - home_rank["position"]) / 20.0) * 0.14
        home_edge = 0.08

        score += form_edge + goal_edge + table_edge + home_edge
        factors.extend(
            [
                {"factor": "recent_form", "impact": round(form_edge, 4)},
                {"factor": "goal_profile", "impact": round(goal_edge, 4)},
                {"factor": "league_position", "impact": round(table_edge, 4)},
                {"factor": "home_field", "impact": round(home_edge, 4)},
            ]
        )

        home_probability = clamp_probability(0.42 + score)
        away_probability = clamp_probability(0.30 - score * 0.75)
        draw_probability = clamp_probability(1 - home_probability - away_probability, lo=0.12, hi=0.36)
        total_probability_sum = home_probability + away_probability + draw_probability
        home_probability = round(home_probability / total_probability_sum, 4)
        away_probability = round(away_probability / total_probability_sum, 4)
        draw_probability = round(draw_probability / total_probability_sum, 4)

        avg_goals = max(1.6, home_form["goals_for_per_match"] + away_form["goals_for_per_match"] * 0.92)
        btts_probability = clamp_probability(
            0.46 + (home_form["goals_for_per_match"] + away_form["goals_for_per_match"] - 2.2) * 0.08
            - abs(home_form["goals_against_per_match"] - away_form["goals_against_per_match"]) * 0.03,
            lo=0.18,
            hi=0.82,
        )
        over_25_probability = clamp_probability(0.44 + (avg_goals - 2.4) * 0.18, lo=0.18, hi=0.82)

        markets = odds_payload.get("markets", [])
        recommendation, trust = select_best_soccer_pick(
            fixture=fixture,
            home_probability=home_probability,
            away_probability=away_probability,
            draw_probability=draw_probability,
            over_25_probability=over_25_probability,
            btts_probability=btts_probability,
            markets=markets,
            factors=factors,
        )

        return {
            "sport": self.sport,
            "league": self.league,
            "event_id": fixture["event_id"],
            "event_time": fixture["event_time"],
            "home_team": home,
            "away_team": away,
            "status": fixture["status"],
            "confidence": trust["confidence"],
            "trust_level": trust["level"],
            "trust_summary": trust["summary"],
            "caution_flags": trust["flags"],
            "markets": markets,
            "insights": factors,
            "recommendation": recommendation,
            "model_snapshot": {
                "home_probability": home_probability,
                "draw_probability": draw_probability,
                "away_probability": away_probability,
                "projected_total_goals": round(avg_goals, 2),
                "btts_probability": round(btts_probability, 4),
                "over_25_probability": round(over_25_probability, 4),
            },
        }

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = requests.get(
            f"{SOCCER_BASE_URL}{path}",
            headers=self.headers(),
            params=params or {},
            timeout=20,
        )
        response.raise_for_status()
        return response.json()


def default_team_form() -> dict[str, float]:
    return {
        "games": 0,
        "points_per_match": 1.2,
        "goal_diff_per_match": 0.0,
        "goals_for_per_match": 1.2,
        "goals_against_per_match": 1.2,
    }


def build_recent_team_form(matches: list[dict[str, Any]], max_games: int = 6) -> dict[str, dict[str, float]]:
    by_team: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for match in matches:
        if match.get("status") != "FINISHED":
            continue
        home = match["homeTeam"]["name"]
        away = match["awayTeam"]["name"]
        home_goals = match.get("score", {}).get("fullTime", {}).get("home") or 0
        away_goals = match.get("score", {}).get("fullTime", {}).get("away") or 0
        home_points = 3 if home_goals > away_goals else 1 if home_goals == away_goals else 0
        away_points = 3 if away_goals > home_goals else 1 if home_goals == away_goals else 0

        by_team[home].append({"gf": home_goals, "ga": away_goals, "points": home_points})
        by_team[away].append({"gf": away_goals, "ga": home_goals, "points": away_points})

    result = {}
    for team, rows in by_team.items():
        sample = rows[-max_games:]
        games = len(sample)
        result[team] = {
            "games": games,
            "points_per_match": round(sum(row["points"] for row in sample) / games, 3) if games else 1.2,
            "goal_diff_per_match": round(sum(row["gf"] - row["ga"] for row in sample) / games, 3) if games else 0.0,
            "goals_for_per_match": round(sum(row["gf"] for row in sample) / games, 3) if games else 1.2,
            "goals_against_per_match": round(sum(row["ga"] for row in sample) / games, 3) if games else 1.2,
        }
    return result


def find_matching_odds(fixture: dict[str, Any], odds_map: dict[str, Any]) -> dict[str, Any]:
    fixture_home = normalize_team_name(fixture["home_team"])
    fixture_away = normalize_team_name(fixture["away_team"])
    fixture_time = parse_iso_dt(fixture.get("event_time"))

    for odds_payload in odds_map.values():
        odds_home = normalize_team_name(odds_payload.get("home_team", ""))
        odds_away = normalize_team_name(odds_payload.get("away_team", ""))
        odds_time = parse_iso_dt(odds_payload.get("event_time"))

        same_teams = fixture_home == odds_home and fixture_away == odds_away
        swapped_teams = fixture_home == odds_away and fixture_away == odds_home
        if not same_teams and not swapped_teams:
            continue

        if fixture_time and odds_time:
            if abs((fixture_time - odds_time).total_seconds()) > 12 * 60 * 60:
                continue

        return odds_payload

    return {"markets": []}


def parse_iso_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def normalize_team_name(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode("ascii")
    normalized = normalized.lower()
    replacements = {
        "fc ": "",
        " cf": "",
        " de futbol": "",
        " futbol club": "",
        " club de futbol": "",
        " atletico ": " atletico ",
    }
    for source, target in replacements.items():
        normalized = normalized.replace(source, target)
    return " ".join(normalized.replace(".", " ").replace("-", " ").split())


def derive_double_chance_market(outcomes: list[dict[str, Any]]) -> dict[str, Any] | None:
    names = [outcome.get("name", "") for outcome in outcomes]
    if len(names) < 3:
        return None
    home = next((name for name in names if name.lower() != "draw"), names[0])
    away = next((name for name in names if name not in {home, "Draw"} and name.lower() != "draw"), None)
    if not away:
        return None
    return {
        "market_type": "double_chance",
        "label": "Double Chance",
        "outcomes": [
            {"label": f"{home} or Draw", "odds": None, "line": None},
            {"label": f"Draw or {away}", "odds": None, "line": None},
            {"label": f"{home} or {away}", "odds": None, "line": None},
        ],
    }


def select_best_soccer_pick(
    fixture: dict[str, Any],
    home_probability: float,
    away_probability: float,
    draw_probability: float,
    over_25_probability: float,
    btts_probability: float,
    markets: list[dict[str, Any]],
    factors: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    caution_flags: list[str] = []

    probability_map = {
        "moneyline": {
            fixture["home_team"]: home_probability,
            "Draw": draw_probability,
            fixture["away_team"]: away_probability,
        },
        "total_goals": {"Over": over_25_probability, "Under": round(1 - over_25_probability, 4)},
        "both_teams_to_score": {"Yes": btts_probability, "No": round(1 - btts_probability, 4)},
    }

    for market in markets:
        if market["market_type"] not in probability_map:
            continue
        for outcome in market["outcomes"]:
            if outcome.get("odds") is None:
                continue
            base_label = map_soccer_label(outcome["label"], fixture)
            if base_label not in probability_map[market["market_type"]]:
                continue
            model_probability = probability_map[market["market_type"]][base_label]
            implied_probability = american_to_probability(outcome["odds"])
            edge = round(model_probability - implied_probability, 4)
            if edge >= get_settings().min_edge:
                candidates.append(
                    {
                        "sport": "soccer",
                        "league": "la-liga",
                        "event_id": fixture["event_id"],
                        "event_time": fixture["event_time"],
                        "home_team": fixture["home_team"],
                        "away_team": fixture["away_team"],
                        "market_type": market["market_type"],
                        "selection": outcome["label"],
                        "odds": outcome["odds"],
                        "implied_probability": implied_probability,
                        "model_probability": model_probability,
                        "edge": edge,
                        "confidence": round(min(0.82, 0.42 + edge + abs(model_probability - 0.5) * 0.6), 4),
                        "recommended_stake": round(min(get_settings().max_bet_pct, max(0.0, edge * 0.7)) * 1000, 2),
                        "rationale": build_soccer_rationale(outcome["label"], fixture, factors, model_probability, edge),
                        "tags": ["Soccer", "La Liga", market["label"]],
                    }
                )

    if not candidates:
        caution_flags.append("Market coverage is limited or edges did not clear the minimum threshold.")

    trust = evaluate_soccer_trust(markets, candidates, caution_flags)
    if not candidates:
        return None, trust

    candidates.sort(key=lambda item: (item["edge"], item["confidence"]), reverse=True)
    best = candidates[0]
    best["trust_level"] = trust["level"]
    best["trust_summary"] = trust["summary"]
    best["caution_flags"] = trust["flags"]
    return best, trust


def evaluate_soccer_trust(markets: list[dict[str, Any]], candidates: list[dict[str, Any]], flags: list[str]) -> dict[str, Any]:
    score = 0
    if len(markets) >= 2:
        score += 2
    else:
        flags.append("Only a narrow set of markets is available.")

    if candidates:
        best = candidates[0]
        if best["edge"] >= 0.06:
            score += 1
        else:
            flags.append("Edge is close to the minimum threshold.")
    else:
        flags.append("No confident pick was identified.")

    flags.append("Soccer probabilities are rule-based, not calibrated from historical backtesting.")

    level = "medium" if score >= 3 else "low"
    summary = "Reasonable directional soccer signal with transparent inputs." if level == "medium" else "Directional soccer estimate only; use caution."
    confidence = max((candidate["confidence"] for candidate in candidates), default=0.32)
    return {"level": level, "summary": summary, "flags": dedupe(flags), "confidence": confidence}


def build_soccer_rationale(selection: str, fixture: dict[str, Any], factors: list[dict[str, Any]], probability: float, edge: float) -> str:
    driver_text = ", ".join(f"{factor['factor']} ({factor['impact']:+.3f})" for factor in factors[:3])
    return (
        f"{selection} in {fixture['away_team']} at {fixture['home_team']} projects at {probability * 100:.1f}% "
        f"with a {edge * 100:.1f}% edge. Main drivers: {driver_text}."
    )


def build_soccer_summary(events: list[dict[str, Any]], picks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    best_edge = max((pick["edge"] for pick in picks), default=0.0)
    return [
        {"label": "La Liga Fixtures", "value": str(len(events)), "detail": "Upcoming fixtures in cache"},
        {
            "label": "Recommended Picks",
            "value": str(len(picks)),
            "detail": f"Best edge {best_edge * 100:.1f}%",
            "tone": "positive" if picks else "default",
        },
        {"label": "Markets", "value": str(sum(len(event["markets"]) for event in events)), "detail": "Tracked match winner, totals, and BTTS"},
        {"label": "Model Style", "value": "Rule-based", "detail": "Transparent, low-certainty soccer model"},
    ]


def map_soccer_label(label: str, fixture: dict[str, Any]) -> str:
    lowered = label.strip().lower()
    if lowered == fixture["home_team"].lower():
        return fixture["home_team"]
    if lowered == fixture["away_team"].lower():
        return fixture["away_team"]
    if lowered == "draw":
        return "Draw"
    if lowered.startswith("over"):
        return "Over"
    if lowered.startswith("under"):
        return "Under"
    if lowered == "yes":
        return "Yes"
    if lowered == "no":
        return "No"
    return label


def clamp_probability(value: float, lo: float = 0.12, hi: float = 0.76) -> float:
    return max(lo, min(hi, value))


def american_to_probability(american: int) -> float:
    if american > 0:
        return round(100 / (american + 100), 4)
    return round(abs(american) / (abs(american) + 100), 4)


def dedupe(values: list[str]) -> list[str]:
    seen = set()
    ordered = []
    for value in values:
        if value not in seen:
            ordered.append(value)
            seen.add(value)
    return ordered
