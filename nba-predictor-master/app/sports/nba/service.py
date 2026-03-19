"""NBA adapter built on top of the existing analysis flow."""

from __future__ import annotations

from typing import Any

from app.services.analysis_service import get_latest_analysis as get_legacy_nba_analysis
from app.services.predictions.cache import load_cache, save_cache


class NBAAdapter:
    sport = "nba"
    league = "nba"
    label = "NBA"
    cache_slug = "nba"

    def get_analysis(self, force_refresh: bool = False) -> dict[str, Any]:
        if not force_refresh:
            cached = load_cache(self.cache_slug)
            if cached:
                return cached

        legacy = get_legacy_nba_analysis(force_refresh=force_refresh)
        legacy_insights = legacy.get("insights", {})
        normalized = {
            "sport": self.sport,
            "league": self.league,
            "label": self.label,
            "generated_at": legacy.get("generated_at"),
            "events": [self._normalize_game(game) for game in legacy.get("games", [])],
            "picks": [self._normalize_pick(pick) for pick in legacy.get("picks", [])],
            "summary_cards": legacy.get("summary_cards", []),
            "insights": {
                "sport": self.sport,
                "league": self.league,
                "generated_at": legacy_insights.get("generated_at", legacy.get("generated_at")),
                "total_events": legacy_insights.get("total_events", legacy_insights.get("total_games", len(legacy.get("games", [])))),
                "total_picks": legacy_insights.get("total_picks", len(legacy.get("picks", []))),
                "factor_summary": legacy_insights.get("factor_summary", []),
                "source_status": legacy_insights.get("source_status", legacy.get("source_status", {})),
                "notes": [
                    "NBA game and prop outputs reuse the original predictor modules.",
                    "Trust labels downgrade heuristic overlays such as travel and sharp-money signals.",
                ],
            },
            "source_status": legacy.get("source_status", {}),
            "props": [self._normalize_prop(prop) for prop in legacy.get("props", [])],
        }
        save_cache(self.cache_slug, normalized)
        return normalized

    def _normalize_game(self, game: dict[str, Any]) -> dict[str, Any]:
        markets = []
        odds = game.get("odds", {})
        if odds:
            markets.extend(
                [
                    {
                        "market_type": "moneyline",
                        "label": "Moneyline",
                        "outcomes": [
                            {"label": game["away_team"], "odds": odds.get("moneyline_away"), "line": None},
                            {"label": game["home_team"], "odds": odds.get("moneyline_home"), "line": None},
                        ],
                    },
                    {
                        "market_type": "spread",
                        "label": "Spread",
                        "outcomes": [
                            {"label": game["away_team"], "odds": odds.get("spread_away"), "line": -(odds.get("spread_line") or 0)},
                            {"label": game["home_team"], "odds": odds.get("spread_home"), "line": odds.get("spread_line")},
                        ],
                    },
                    {
                        "market_type": "total",
                        "label": "Total",
                        "outcomes": [
                            {"label": "Over", "odds": odds.get("total_over"), "line": odds.get("total_line")},
                            {"label": "Under", "odds": odds.get("total_under"), "line": odds.get("total_line")},
                        ],
                    },
                ]
            )

        recommendation = game.get("recommendation")
        normalized_pick = None
        if recommendation:
            normalized_pick = {
                "sport": self.sport,
                "league": self.league,
                "event_id": game["game_id"],
                "event_time": game["commence_time"],
                "home_team": game["home_team"],
                "away_team": game["away_team"],
                "market_type": recommendation["type"],
                "selection": recommendation["label"],
                "odds": recommendation["odds"],
                "implied_probability": None,
                "model_probability": None,
                "edge": recommendation["edge"],
                "confidence": recommendation["confidence"],
                "recommended_stake": recommendation.get("stake") or 0.0,
                "rationale": recommendation["rationale"],
                "trust_level": recommendation.get("trust_level", "low"),
                "trust_summary": recommendation.get("trust_summary", ""),
                "caution_flags": recommendation.get("caution_flags", []),
                "tags": ["NBA", recommendation["type"]],
            }

        return {
            "sport": self.sport,
            "league": self.league,
            "event_id": game["game_id"],
            "event_time": game["commence_time"],
            "home_team": game["home_team"],
            "away_team": game["away_team"],
            "status": "scheduled",
            "confidence": game["confidence"],
            "trust_level": game.get("trust_level", "low"),
            "trust_summary": game.get("trust_summary", ""),
            "caution_flags": game.get("caution_flags", []),
            "markets": markets,
            "insights": game.get("top_factors", []),
            "recommendation": normalized_pick,
            "model_snapshot": {
                "home_probability": game.get("home_win_prob"),
                "away_probability": game.get("away_win_prob"),
                "predicted_margin": game.get("predicted_margin"),
                "predicted_total": game.get("predicted_total"),
            },
        }

    def _normalize_pick(self, pick: dict[str, Any]) -> dict[str, Any]:
        source = pick.get("source", {})
        return {
            "sport": self.sport,
            "league": self.league,
            "event_id": source.get("event_id", source.get("game_id", "")),
            "event_time": source.get("event_time", source.get("commence_time")),
            "home_team": source.get("home_team", ""),
            "away_team": source.get("away_team", ""),
            "market_type": pick.get("category", "game"),
            "selection": pick["title"],
            "odds": pick["odds"],
            "implied_probability": None,
            "model_probability": None,
            "edge": pick["edge"],
            "confidence": pick["confidence"],
            "recommended_stake": pick["stake"],
            "rationale": pick["rationale"],
            "trust_level": pick.get("trust_level", "low"),
            "trust_summary": pick.get("trust_summary", ""),
            "caution_flags": pick.get("caution_flags", []),
            "rank": pick.get("rank"),
            "tags": ["NBA", pick.get("category", "pick")],
        }

    def _normalize_prop(self, prop: dict[str, Any]) -> dict[str, Any]:
        market_label = prop.get("market", "player_prop")
        selection = f"{prop['player']} {prop['side'].upper()} {prop['line']}"
        return {
            "sport": self.sport,
            "league": self.league,
            "event_id": prop["game_id"],
            "event_time": "",
            "home_team": prop["home_team"],
            "away_team": prop["away_team"],
            "market_type": market_label,
            "selection": selection,
            "odds": prop["odds"],
            "implied_probability": None,
            "model_probability": None,
            "edge": prop["edge"],
            "confidence": prop["confidence"],
            "recommended_stake": prop["stake"],
            "rationale": prop["rationale"],
            "trust_level": prop.get("trust_level", "low"),
            "trust_summary": prop.get("trust_summary", ""),
            "caution_flags": prop.get("caution_flags", []),
            "tags": ["NBA", "prop", market_label],
        }
