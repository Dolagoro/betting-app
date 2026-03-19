"""Daily analysis service that reuses the existing predictor modules."""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any

import pytz

from app.core.config import get_settings
from app.services.cache_service import load_analysis_cache, save_analysis_cache
from predictor.advanced_stats import get_four_factors_edge, get_team_advanced_stats
from predictor.bankroll import load_state
from predictor.injuries import estimate_injury_impact, get_injury_report
from predictor.model import find_value_bets, kelly_stake, predict_game
from predictor.odds import get_odds, get_player_prop_odds
from predictor.player_props import find_prop_value
from predictor.player_stats import get_player_recent_stats
from predictor.referees import get_ref_total_adjustment
from predictor.sharp_money import get_sharp_lean, get_sharp_money
from predictor.stats import get_head_to_head, get_recent_form, get_rest_days
from predictor.travel import get_travel_adjustment


ET = pytz.timezone("America/New_York")


def get_latest_analysis(force_refresh: bool = False) -> dict[str, Any]:
    if not force_refresh:
        cached = load_analysis_cache()
        if cached:
            return cached
    fresh = build_daily_analysis()
    save_analysis_cache(fresh)
    return fresh


def build_daily_analysis() -> dict[str, Any]:
    settings = get_settings()
    state = load_state()
    bankroll = state.get("cash", 0.0)
    today_et = datetime.now(ET).date()
    generated_at = datetime.now(ET).isoformat()

    source_status: dict[str, str] = {}
    try:
        games = get_odds(settings.odds_api_key)
        source_status["odds"] = "ok"
    except Exception as exc:
        games = []
        source_status["odds"] = f"error: {exc}"

    games = [
        game for game in games
        if datetime.fromisoformat(game["commence_time"].replace("Z", "+00:00")).astimezone(ET).date() == today_et
    ]

    try:
        injury_report = get_injury_report()
        source_status["injuries"] = "ok"
    except Exception as exc:
        injury_report = {}
        source_status["injuries"] = f"error: {exc}"

    try:
        sharp_data = get_sharp_money(games)
        source_status["sharp_money"] = "ok"
    except Exception as exc:
        sharp_data = {}
        source_status["sharp_money"] = f"error: {exc}"

    advanced_cache: dict[str, dict[str, Any]] = {}
    form_cache: dict[str, dict[str, Any]] = {}
    rest_cache: dict[str, int] = {}
    h2h_cache: dict[tuple[str, str], dict[str, Any]] = {}

    def team_advanced(team_name: str) -> dict[str, Any]:
        if team_name not in advanced_cache:
            try:
                advanced_cache[team_name] = get_team_advanced_stats(team_name)
                source_status.setdefault("advanced_stats", "ok")
            except Exception as exc:
                advanced_cache[team_name] = {}
                source_status["advanced_stats"] = f"partial: {exc}"
        return advanced_cache[team_name]

    def team_form(team_name: str) -> dict[str, Any]:
        if team_name not in form_cache:
            form_cache[team_name] = get_recent_form(team_name)
        return form_cache[team_name]

    def team_rest(team_name: str) -> int:
        if team_name not in rest_cache:
            rest_cache[team_name] = get_rest_days(team_name)
        return rest_cache[team_name]

    def matchup_h2h(home_team: str, away_team: str) -> dict[str, Any]:
        key = tuple(sorted((home_team, away_team)))
        if key not in h2h_cache:
            h2h_cache[key] = get_head_to_head(home_team, away_team)
        return h2h_cache[key]

    def team_season(team_name: str) -> dict[str, float]:
        recent_form = team_form(team_name)
        if not recent_form:
            return {}
        return {
            "net_rating": recent_form.get("avg_margin", 0.0),
            "pts": recent_form.get("avg_pts", 112.0),
            "opp_pts": recent_form.get("avg_opp_pts", 112.0),
        }

    def analyze_game(game: dict[str, Any]) -> dict[str, Any]:
        home = game["home_team"]
        away = game["away_team"]

        home_form = team_form(home)
        away_form = team_form(away)
        home_rest = team_rest(home)
        away_rest = team_rest(away)
        h2h = matchup_h2h(home, away)
        home_injury = estimate_injury_impact(home, injury_report)
        away_injury = estimate_injury_impact(away, injury_report)
        home_advanced = team_advanced(home)
        away_advanced = team_advanced(away)
        four_factors = get_four_factors_edge(home_advanced, away_advanced) if home_advanced and away_advanced else {}
        travel = get_travel_adjustment(home, away)
        sharp_lean = get_sharp_lean(home, away, sharp_data)
        ref_total = get_ref_total_adjustment(home, away)

        prediction = predict_game(
            home,
            away,
            home_form,
            away_form,
            home_rest,
            away_rest,
            h2h,
            team_season(home),
            team_season(away),
            home_injury,
            away_injury,
            home_advanced=home_advanced,
            away_advanced=away_advanced,
            four_factors=four_factors,
            travel_adj=travel,
            sharp_lean=sharp_lean,
            ref_total_adj=ref_total + sharp_lean.get("total_adj", 0.0),
        )
        bets = find_value_bets(prediction, game, min_edge=settings.min_edge)
        best_bet = bets[0] if bets else None
        trust = evaluate_game_trust(
            home_form=home_form,
            away_form=away_form,
            home_advanced=home_advanced,
            away_advanced=away_advanced,
            sharp_lean=sharp_lean,
            prediction=prediction,
            game=game,
        )

        recommendation = None
        if best_bet:
            recommendation = enrich_game_bet(
                bet=best_bet,
                bankroll=bankroll,
                confidence=prediction["confidence"],
                factors=prediction["factors"],
                trust=trust,
                home_team=home,
                away_team=away,
                game_id=game["game_id"],
            )

        return {
            "game_id": game["game_id"],
            "commence_time": game["commence_time"],
            "home_team": home,
            "away_team": away,
            "home_win_prob": prediction["home_win_prob"],
            "away_win_prob": prediction["away_win_prob"],
            "predicted_margin": prediction["predicted_margin"],
            "predicted_total": prediction["predicted_total"],
            "confidence": prediction["confidence"],
            "odds": {
                "moneyline_home": game.get("h2h_home"),
                "moneyline_away": game.get("h2h_away"),
                "spread_line": game.get("spread_line"),
                "spread_home": game.get("spread_home"),
                "spread_away": game.get("spread_away"),
                "total_line": game.get("total_line"),
                "total_over": game.get("total_over"),
                "total_under": game.get("total_under"),
            },
            "recommendation": recommendation,
            "factors": prediction["factors"],
            "top_factors": top_factors(prediction["factors"]),
            "trust_level": trust["level"],
            "trust_summary": trust["summary"],
            "caution_flags": trust["flags"],
        }

    analyzed_games: list[dict[str, Any]] = []
    if games:
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(analyze_game, game) for game in games]
            for future in as_completed(futures):
                try:
                    analyzed_games.append(future.result())
                except Exception:
                    continue
    analyzed_games.sort(key=lambda game: game["commence_time"])

    props: list[dict[str, Any]] = []
    prop_inputs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    prop_status = "ok"
    for game in games[: settings.max_prop_games]:
        try:
            prop_odds = get_player_prop_odds(settings.odds_api_key, game["game_id"])
            prop_inputs.extend((prop, game) for prop in prop_odds)
        except Exception as exc:
            prop_status = f"partial: {exc}"
    source_status["props"] = prop_status

    def analyze_prop(item: tuple[dict[str, Any], dict[str, Any]]) -> list[dict[str, Any]]:
        prop, game = item
        player_stats = get_player_recent_stats(prop["player_name"])
        if not player_stats:
            return []
        bets = find_prop_value(
            player_name=prop["player_name"],
            market_key=prop["market_key"],
            line=prop["line"],
            over_odds=prop["over_odds"],
            under_odds=prop["under_odds"],
            player_stats=player_stats,
            game_id=game["game_id"],
            home_team=game["home_team"],
            away_team=game["away_team"],
            min_edge=settings.min_edge,
        )
        results = []
        for bet in bets:
            trust = evaluate_prop_trust(player_stats, bet)
            results.append(
                {
                    "game_id": game["game_id"],
                    "home_team": game["home_team"],
                    "away_team": game["away_team"],
                    "player": bet["player"],
                    "market": bet["market"],
                    "stat_key": bet["stat_key"],
                    "side": bet["side"],
                    "line": bet["line"],
                    "odds": bet["odds"],
                    "edge": bet["edge"],
                    "confidence": round(min(0.99, 0.45 + bet["edge"] + abs(0.5 - bet["our_prob"])), 4),
                    "projection": bet["avg_stat"],
                    "volatility": bet["std_stat"],
                    "rationale": explain_prop_bet(bet, game["home_team"], game["away_team"]),
                    "stake": kelly_stake(
                        bet["edge"],
                        bet["decimal"],
                        bankroll,
                        half_kelly=settings.half_kelly,
                        max_pct=settings.max_bet_pct,
                    ),
                    "trust_level": trust["level"],
                    "trust_summary": trust["summary"],
                    "caution_flags": trust["flags"],
                }
            )
        return results

    if prop_inputs:
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(analyze_prop, item) for item in prop_inputs]
            for future in as_completed(futures):
                try:
                    props.extend(future.result())
                except Exception:
                    continue
    props.sort(key=lambda prop: (prop["edge"], prop["confidence"]), reverse=True)

    picks = compile_pick_board(analyzed_games, props)
    insights = build_model_insights(analyzed_games, props, generated_at, source_status)
    summary_cards = build_summary_cards(analyzed_games, picks, bankroll)

    return {
        "generated_at": generated_at,
        "games": analyzed_games,
        "props": props,
        "picks": picks,
        "summary_cards": summary_cards,
        "source_status": source_status,
        "insights": insights,
    }


def top_factors(factors: dict[str, float], limit: int = 4) -> list[dict[str, Any]]:
    strongest = sorted(factors.items(), key=lambda item: abs(item[1]), reverse=True)[:limit]
    return [{"factor": key, "impact": round(value, 4)} for key, value in strongest]


def format_bet_label(bet: dict[str, Any]) -> str:
    if bet["type"] == "moneyline":
        return f"{bet['team']} moneyline"
    if bet["type"] == "spread":
        sign = "+" if (bet.get("line") or 0) > 0 else ""
        return f"{bet['team']} {sign}{bet['line']}"
    if bet["type"] == "total":
        return f"{bet['side'].upper()} {bet['line']}"
    return f"{bet['team']} {bet['side'].upper()} {bet.get('line', '')}".strip()


def explain_game_bet(bet: dict[str, Any], confidence: float, factors: dict[str, float]) -> str:
    strongest = top_factors(factors, limit=3)
    drivers = ", ".join(f"{factor['factor']} ({factor['impact']:+.3f})" for factor in strongest) or "balanced model inputs"
    return (
        f"{format_bet_label(bet)} clears the edge threshold at {bet['edge'] * 100:.1f}% with "
        f"{confidence * 100:.1f}% model confidence. Strongest drivers: {drivers}."
    )


def explain_prop_bet(bet: dict[str, Any], home_team: str, away_team: str) -> str:
    market_labels = {
        "player_points": "points",
        "player_rebounds": "rebounds",
        "player_assists": "assists",
        "player_threes": "3-pointers",
    }
    label = market_labels.get(bet["market"], bet["market"])
    return (
        f"{bet['player']} {bet['side'].upper()} {bet['line']} {label} projects at {bet['avg_stat']:.1f} "
        f"across recent form with a {bet['edge'] * 100:.1f}% edge for {away_team} at {home_team}."
    )


def enrich_game_bet(
    bet: dict[str, Any],
    bankroll: float,
    confidence: float,
    factors: dict[str, float],
    trust: dict[str, Any],
    home_team: str,
    away_team: str,
    game_id: str,
) -> dict[str, Any]:
    settings = get_settings()
    stake = kelly_stake(
        bet["edge"],
        bet["decimal"],
        bankroll,
        half_kelly=settings.half_kelly,
        max_pct=settings.max_bet_pct,
    )
    return {
        "type": bet["type"],
        "label": format_bet_label(bet),
        "side": bet["side"],
        "team": bet["team"],
        "line": bet.get("line"),
        "odds": bet["odds"],
        "edge": bet["edge"],
        "confidence": confidence,
        "rationale": explain_game_bet(bet, confidence, factors),
        "stake": stake,
        "game_id": game_id,
        "home_team": home_team,
        "away_team": away_team,
        "trust_level": trust["level"],
        "trust_summary": trust["summary"],
        "caution_flags": trust["flags"],
    }


def compile_pick_board(games: list[dict[str, Any]], props: list[dict[str, Any]]) -> list[dict[str, Any]]:
    settings = get_settings()
    candidates: list[dict[str, Any]] = []
    for game in games:
        recommendation = game.get("recommendation")
        if recommendation:
            candidates.append(
                {
                    "category": "game",
                    "title": recommendation["label"],
                    "subtitle": f"{game['away_team']} @ {game['home_team']}",
                    "stake": recommendation["stake"] or 0.0,
                    "edge": recommendation["edge"],
                    "confidence": recommendation["confidence"],
                    "odds": recommendation["odds"],
                    "rationale": recommendation["rationale"],
                    "source": game,
                    "trust_level": recommendation["trust_level"],
                    "trust_summary": recommendation["trust_summary"],
                    "caution_flags": recommendation["caution_flags"],
                }
            )

    for prop in props:
        candidates.append(
            {
                "category": "prop",
                "title": f"{prop['player']} {prop['side'].upper()} {prop['line']}",
                "subtitle": f"{prop['away_team']} @ {prop['home_team']}",
                "stake": prop["stake"] or 0.0,
                "edge": prop["edge"],
                "confidence": prop["confidence"],
                "odds": prop["odds"],
                "rationale": prop["rationale"],
                "source": prop,
                "trust_level": prop["trust_level"],
                "trust_summary": prop["trust_summary"],
                "caution_flags": prop["caution_flags"],
            }
        )

    candidates.sort(key=lambda item: (item["edge"], item["confidence"]), reverse=True)
    picks = candidates[: settings.max_daily_bets]
    for index, pick in enumerate(picks, start=1):
        pick["rank"] = index
    return picks


def build_summary_cards(games: list[dict[str, Any]], picks: list[dict[str, Any]], bankroll: float) -> list[dict[str, Any]]:
    best_edge = max((pick["edge"] for pick in picks), default=0.0)
    high_confidence = sum(1 for game in games if game["confidence"] >= 0.1)
    return [
        {
            "label": "Today's Games",
            "value": str(len(games)),
            "detail": f"{high_confidence} with elevated confidence",
        },
        {
            "label": "Recommended Bets",
            "value": str(len(picks)),
            "detail": f"Best edge {best_edge * 100:.1f}%",
            "tone": "positive" if picks else "default",
        },
        {
            "label": "Bankroll",
            "value": f"${bankroll:,.2f}",
            "detail": "Available cash before new wagers",
        },
        {
            "label": "Last Refresh",
            "value": datetime.now(ET).strftime("%I:%M %p"),
            "detail": "America/New_York",
        },
    ]


def build_model_insights(
    games: list[dict[str, Any]],
    props: list[dict[str, Any]],
    generated_at: str,
    source_status: dict[str, str],
) -> dict[str, Any]:
    aggregates: dict[str, list[float]] = defaultdict(list)
    strongest: dict[str, tuple[str, float]] = {}
    for game in games:
        matchup = f"{game['away_team']} @ {game['home_team']}"
        for factor, impact in game["factors"].items():
            aggregates[factor].append(impact)
            current = strongest.get(factor)
            if current is None or abs(impact) > abs(current[1]):
                strongest[factor] = (matchup, impact)

    factor_summary = []
    for factor, impacts in aggregates.items():
        factor_summary.append(
            {
                "factor": factor,
                "average_impact": round(sum(impacts) / len(impacts), 4),
                "average_absolute_impact": round(sum(abs(value) for value in impacts) / len(impacts), 4),
                "strongest_game": strongest.get(factor, (None, 0.0))[0],
            }
        )
    factor_summary.sort(key=lambda item: item["average_absolute_impact"], reverse=True)

    return {
        "generated_at": generated_at,
        "total_games": len(games),
        "total_props": len(props),
        "factor_summary": factor_summary,
        "source_status": source_status,
    }


def evaluate_game_trust(
    home_form: dict[str, Any],
    away_form: dict[str, Any],
    home_advanced: dict[str, Any],
    away_advanced: dict[str, Any],
    sharp_lean: dict[str, Any],
    prediction: dict[str, Any],
    game: dict[str, Any],
) -> dict[str, Any]:
    flags: list[str] = []
    score = 0

    home_games = home_form.get("games", 0)
    away_games = away_form.get("games", 0)
    if home_games >= 8 and away_games >= 8:
        score += 2
    else:
        flags.append("Recent-form sample is small.")

    advanced_available = bool(home_advanced) and bool(away_advanced)
    if advanced_available:
        defaults = {114.0, 0.0, 100.0}
        if home_advanced.get("net_rtg") not in defaults and away_advanced.get("net_rtg") not in defaults:
            score += 2
        else:
            flags.append("Advanced team metrics may be fallback values.")
    else:
        flags.append("Advanced team metrics unavailable, using simpler fallbacks.")

    if game.get("h2h_home") is None or game.get("h2h_away") is None:
        flags.append("Moneyline odds incomplete.")
    else:
        score += 1

    if sharp_lean.get("home_adj") or sharp_lean.get("away_adj") or sharp_lean.get("total_adj"):
        flags.append("Sharp-money overlay is scraped and should be treated as directional only.")

    if "h2h" in prediction.get("factors", {}):
        flags.append("Head-to-head effect is heuristic and weakly predictive.")

    if "travel" in prediction.get("factors", {}):
        flags.append("Travel fatigue is research-inspired but not calibrated to this model.")

    if prediction.get("confidence", 0) >= 0.18:
        score += 1
    elif prediction.get("confidence", 0) < 0.08:
        flags.append("Win probability edge is close to a coin flip.")

    if score >= 5:
        level = "medium"
    elif score >= 3:
        level = "low"
    else:
        level = "low"

    if level == "medium":
        summary = "Useful directional signal with decent underlying inputs, but still heuristic."
    else:
        summary = "Exploratory model output only; do not treat this as a calibrated forecast."

    return {"level": level, "summary": summary, "flags": dedupe_flags(flags)}


def evaluate_prop_trust(player_stats: dict[str, Any], bet: dict[str, Any]) -> dict[str, Any]:
    flags: list[str] = []
    score = 0

    games = player_stats.get("games", 0)
    if games >= 8:
        score += 2
    elif games >= 5:
        score += 1
        flags.append("Projection is built from a modest recent sample.")
    else:
        flags.append("Projection sample is thin.")

    if bet.get("std_stat", 0) <= 0:
        flags.append("Volatility estimate is weak.")
    elif bet.get("std_stat", 0) > max(1.0, bet.get("avg_stat", 0) * 0.45):
        flags.append("Player variance is high relative to the projection.")
    else:
        score += 1

    if bet.get("edge", 0) < 0.06:
        flags.append("Prop edge is near the minimum threshold.")
    else:
        score += 1

    flags.append("Props are modeled from recent averages, not opponent-specific matchup simulations.")

    level = "medium" if score >= 4 else "low"
    summary = (
        "Reasonable prop signal, but still a lightweight projection model."
        if level == "medium"
        else "Lightweight prop estimate only; use caution."
    )
    return {"level": level, "summary": summary, "flags": dedupe_flags(flags)}


def dedupe_flags(flags: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for flag in flags:
        if flag not in seen:
            ordered.append(flag)
            seen.add(flag)
    return ordered
