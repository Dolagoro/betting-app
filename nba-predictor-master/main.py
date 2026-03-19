"""
NBA Betting Predictor Bot

Usage:
  python main.py pregame   — run ~5:30 PM ET, fetch odds/stats, place bets, send picks email
  python main.py results   — run ~1:30 AM ET, settle bets from last night, send results email
"""

import sys
import json
import os
from datetime import date, datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

import pytz

from notifier.email_client import load_config
from predictor.odds import get_odds, get_player_prop_odds
from predictor.stats import get_recent_form, get_rest_days, get_head_to_head
from predictor.injuries import get_injury_report, estimate_injury_impact
from predictor.model import predict_game, find_value_bets, kelly_stake
from predictor.bankroll import load_state, save_state, place_bet, settle_bets, record_daily_snapshot
from predictor.schedule import get_results, match_odds_to_nba, get_player_box_scores
from predictor.player_stats import get_player_recent_stats
from predictor.player_props import find_prop_value
from predictor.advanced_stats import get_team_advanced_stats, get_four_factors_edge
from predictor.travel import get_travel_adjustment
from predictor.sharp_money import get_sharp_money, get_sharp_lean
from predictor.referees import get_ref_total_adjustment
from notifier.pregame import send_pregame_report
from notifier.picks_preview import send_picks_preview
from notifier.results import send_results_report

ET = pytz.timezone("America/New_York")


def run_pregame():
    config  = load_config()
    api_key = config.get("odds_api_key") or os.environ.get("ODDS_API_KEY", "")
    min_edge    = float(config.get("min_edge", 0.04))
    half_kelly  = bool(config.get("half_kelly", True))
    max_bet_pct = float(config.get("max_bet_pct", 0.20))

    today_str = datetime.now(ET).strftime("%B %d, %Y")
    print(f"\n=== NBA Predictor Pre-Game {datetime.now(ET).strftime('%Y-%m-%d %H:%M ET')} ===")

    # 1. Fetch today's odds
    print("Fetching today's odds...")
    try:
        games = get_odds(api_key)
    except Exception as e:
        print(f"Odds fetch failed: {e}")
        games = []

    if not games:
        print("No games found today. Sending no-bet email.")
        state = load_state()
        send_pregame_report([], state["cash"], today_str)
        return

    # Filter to only games tipping off TODAY in ET — Odds API returns future days too
    today_et = datetime.now(ET).date()
    games = [
        g for g in games
        if datetime.fromisoformat(g["commence_time"].replace("Z", "+00:00"))
           .astimezone(ET).date() == today_et
    ]
    print(f"Found {len(games)} game(s) tipping off today.")

    def _team_season(name: str) -> dict:
        # Derive season-level metrics from recent form (already cached from game analysis)
        form = get_recent_form(name)
        if not form:
            return {}
        return {
            "net_rating": form.get("avg_margin", 0.0),
            "pts":        form.get("avg_pts",    112.0),
            "opp_pts":    form.get("avg_opp_pts", 112.0),
        }

    # 3. Fetch injury report
    print("Fetching injury report...")
    try:
        injury_report = get_injury_report()
    except Exception as e:
        print(f"Injury fetch failed: {e}")
        injury_report = {}

    # 4. Fetch advanced stats from Basketball Reference (all teams, one call)
    print("Fetching advanced stats (Basketball Reference)...")
    _adv_cache: dict[str, dict] = {}
    def _get_advanced(name: str) -> dict:
        if name not in _adv_cache:
            try:
                _adv_cache[name] = get_team_advanced_stats(name)
            except Exception:
                _adv_cache[name] = {}
        return _adv_cache[name]

    # 5. Fetch sharp money data (Action Network — one call covers all games)
    print("Fetching sharp money signals...")
    try:
        sharp_data = get_sharp_money(games)
        print(f"  Sharp data loaded for {len(sharp_data)} game(s).")
    except Exception as e:
        print(f"  Sharp money fetch failed: {e}")
        sharp_data = {}

    # 6. Analyze each game — collect all candidates first
    state          = load_state()
    all_picks      = []
    game_date      = datetime.now(ET).date().isoformat()
    max_daily_bets = 3      # only take the top N bets by edge per day
    max_daily_pct  = 0.15   # never risk more than 15% of bankroll total in one day
    candidates     = []     # (edge, game, bet)

    def _analyze_game(g):
        home = g["home_team"]
        away = g["away_team"]
        print(f"  Analyzing {away} @ {home}...")
        try:
            home_form  = get_recent_form(home)
            away_form  = get_recent_form(away)
            home_rest  = get_rest_days(home)
            away_rest  = get_rest_days(away)
            h2h        = get_head_to_head(home, away)
            home_ssn   = _team_season(home)
            away_ssn   = _team_season(away)
            home_inj   = estimate_injury_impact(home, injury_report)
            away_inj   = estimate_injury_impact(away, injury_report)
            home_adv      = _get_advanced(home)
            away_adv      = _get_advanced(away)
            four_factors  = get_four_factors_edge(home_adv, away_adv) if home_adv and away_adv else {}
            travel_adj    = get_travel_adjustment(home, away)
            sharp_lean    = get_sharp_lean(home, away, sharp_data)
            ref_total_adj = get_ref_total_adjustment(home, away)
            prediction = predict_game(
                home, away,
                home_form, away_form,
                home_rest, away_rest,
                h2h,
                home_ssn, away_ssn,
                home_inj, away_inj,
                home_advanced=home_adv,
                away_advanced=away_adv,
                four_factors=four_factors,
                travel_adj=travel_adj,
                sharp_lean=sharp_lean,
                ref_total_adj=ref_total_adj,
            )
            value_bets = find_value_bets(prediction, g, min_edge=min_edge)
            print(f"    Pred: {home} {prediction['home_win_prob']*100:.1f}% | "
                  f"margin {prediction['predicted_margin']:+.1f} | "
                  f"total {prediction['predicted_total']:.0f} | "
                  f"{len(value_bets)} value bet(s)")
            if value_bets:
                return (value_bets[0]["edge"], g, value_bets[0])
        except Exception as e:
            print(f"    Error analyzing {away} @ {home}: {e}")
        return None

    with ThreadPoolExecutor(max_workers=4) as executor:
        for result in as_completed([executor.submit(_analyze_game, g) for g in games]):
            r = result.result()
            if r:
                candidates.append(r)

    # --- Collect player prop candidates ---
    MAX_PROP_GAMES = 5   # limit API calls to stay within free-tier quota
    print(f"\nFetching player props (up to {MAX_PROP_GAMES} games)...")

    all_game_props = []
    for g in games[:MAX_PROP_GAMES]:
        home = g["home_team"]
        away = g["away_team"]
        try:
            prop_odds = get_player_prop_odds(api_key, g["game_id"])
            for prop in prop_odds:
                all_game_props.append((prop, g))
        except Exception as e:
            print(f"  Props fetch failed ({away} @ {home}): {e}")

    print(f"  Analyzing {len(all_game_props)} player props...")

    def _analyze_prop(prop_game):
        prop, g = prop_game
        player_name = prop["player_name"]
        try:
            p_stats = get_player_recent_stats(player_name)
            if not p_stats:
                return None
            prop_bets = find_prop_value(
                player_name=player_name,
                market_key=prop["market_key"],
                line=prop["line"],
                over_odds=prop["over_odds"],
                under_odds=prop["under_odds"],
                player_stats=p_stats,
                game_id=g["game_id"],
                home_team=g["home_team"],
                away_team=g["away_team"],
                min_edge=min_edge,
            )
            if prop_bets:
                b = prop_bets[0]
                stat_labels = {"player_points": "PTS", "player_rebounds": "REB",
                               "player_assists": "AST", "player_threes": "3PM"}
                stat = stat_labels.get(prop["market_key"], prop["market_key"])
                print(f"  PROP VALUE: {player_name} {stat} {b['side'].upper()} "
                      f"{prop['line']} (edge: {b['edge']*100:.1f}%, avg: {p_stats.get('avg_' + stat.lower()[:3], '?')})")
                return (b["edge"], g, b)
        except Exception:
            pass
        return None

    prop_value_count = 0
    with ThreadPoolExecutor(max_workers=2) as executor:
        for result in as_completed([executor.submit(_analyze_prop, pg) for pg in all_game_props]):
            r = result.result()
            if r:
                candidates.append(r)
                prop_value_count += 1
    print(f"  Props complete: {prop_value_count} value bet(s) found out of {len(all_game_props)} props.")

    print(f"Total candidates (game + props): {len(candidates)}")

    # Sort all candidates by edge, pick top N — best bets win regardless of type
    candidates.sort(key=lambda x: x[0], reverse=True)
    candidates = candidates[:max_daily_bets]
    max_daily_exposure = state["cash"] * max_daily_pct
    daily_risked = 0.0

    for _, g, bet in candidates:
        home = g["home_team"]
        away = g["away_team"]
        state = load_state()
        remaining_exposure = max_daily_exposure - daily_risked
        if remaining_exposure <= 0:
            break
        amount = kelly_stake(
            bet["edge"], bet["decimal"],
            state["cash"],
            half_kelly=half_kelly,
            max_pct=max_bet_pct,
        )
        amount = min(amount, remaining_exposure)
        if amount < 5.0:
            continue
        record = place_bet(g["game_id"], home, away, bet, amount, game_date)
        if record:
            record.update(bet)
            record["amount"] = amount
            all_picks.append(record)
            daily_risked += amount
            print(f"  BET: {bet['type'].upper()} {bet['team']} {'+' if bet['odds']>0 else ''}{bet['odds']} -> ${amount:.2f}")

    state = load_state()
    print(f"\nPlaced {len(all_picks)} bet(s). Bankroll: ${state['cash']:,.2f}")
    print("Sending pre-game email...")
    try:
        send_pregame_report(all_picks, state["cash"], today_str)
        print("Pre-game email sent.")
    except Exception as e:
        print(f"Email failed: {e}")

    print("Sending suggested picks preview email...")
    try:
        send_picks_preview(all_picks, today_str)
        print("Preview email sent.")
    except Exception as e:
        print(f"Preview email failed: {e}")


def run_results():
    today_str = datetime.now(ET).strftime("%B %d, %Y")
    print(f"\n=== NBA Predictor Results {datetime.now(ET).strftime('%Y-%m-%d %H:%M ET')} ===")

    state = load_state()
    if not state["pending_bets"]:
        print("No pending bets to settle.")
        total_value = record_daily_snapshot()
        send_results_report([], state["cash"], state.get("daily_snapshots", []), today_str)
        return

    # Get results for yesterday (games placed yesterday)
    print("Fetching game results...")
    bet_dates = list(set(b["game_date"] for b in state["pending_bets"]))
    all_results = []
    for d_str in bet_dates:
        target = date.fromisoformat(d_str)
        results = get_results(target)
        all_results.extend(results)

    if not all_results:
        # Fallback: try yesterday ET (results job runs after midnight UTC)
        yesterday_et = (datetime.now(ET) - timedelta(days=1)).date()
        print(f"No results found for bet dates, trying yesterday ET ({yesterday_et})...")
        all_results = get_results(yesterday_et)

    print(f"Found {len(all_results)} completed game(s).")

    # Match game IDs (Odds API IDs → nba_api IDs)
    # Build a results map keyed by team name for fuzzy matching
    results_by_name = {}
    for r in all_results:
        key = (r["home_team"].lower().split()[-1], r["away_team"].lower().split()[-1])
        results_by_name[key] = r

    # Try to settle each pending bet by team name matching
    matched = []
    for bet in state["pending_bets"]:
        home_key = bet["home_team"].lower().split()[-1]
        away_key = bet["away_team"].lower().split()[-1]
        result   = results_by_name.get((home_key, away_key))
        if result:
            print(f"  Matched: {bet['away_team']} @ {bet['home_team']} → {result['away_score']}-{result['home_score']}")
            matched.append({
                "game_id":    bet["game_id"],
                "home_score": result["home_score"],
                "away_score": result["away_score"],
            })
        else:
            print(f"  No match found for: {bet['away_team']} @ {bet['home_team']} (keys: {away_key}, {home_key})")

    # Fetch player box scores for prop bet settlement
    print("Fetching player box scores...")
    player_stats_map: dict = {}
    for d_str in bet_dates:
        try:
            day_stats = get_player_box_scores(date.fromisoformat(d_str))
            player_stats_map.update(day_stats)
        except Exception as e:
            print(f"  Box score fetch failed for {d_str}: {e}")
    print(f"  Loaded stats for {len(player_stats_map)} players.")

    settled = settle_bets(matched, player_stats_map=player_stats_map)
    total_value = record_daily_snapshot()
    state = load_state()

    wins   = [b for b in settled if b.get("result") == "win"]
    losses = [b for b in settled if b.get("result") == "loss"]
    daily_pnl = sum(b.get("pnl", 0) for b in settled)
    print(f"Settled {len(settled)} bet(s): {len(wins)}W / {len(losses)}L | P&L: ${daily_pnl:+,.2f}")
    print(f"Bankroll: ${state['cash']:,.2f}")
    print("Sending results email...")
    try:
        send_results_report(settled, state["cash"], state.get("daily_snapshots", []), today_str)
        print("Results email sent.")
    except Exception as e:
        print(f"Email failed: {e}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "pregame"
    if mode == "pregame":
        run_pregame()
    elif mode == "results":
        run_results()
    else:
        print("Usage: python main.py [pregame|results]")
