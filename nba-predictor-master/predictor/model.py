"""
Multi-factor NBA game prediction model.

Factors weighted to produce a home team win probability:
  1. Advanced Net Rating (ORtg-DRtg per 100 possessions)  — 20%
  2. Four Factors differential (eFG%, TOV%, ORB%, FTr)    — 20%
  3. Recent form (last 10 games win rate)                  — 15%
  4. Home court advantage                                  — 10%
  5. Rest advantage                                        — 10%
  6. Head-to-head history                                  — 10%
  7. Injury impact                                         — 10%
  8. Travel fatigue                                        — 5%  (new)
  9. Sharp money signal (RLM)                              — bonus overlay

Totals also adjusted by:
  - Pace-adjusted scoring expectations
  - Referee foul-rate tendency
  - Sharp money lean on total

Value bets found where our probability exceeds
the market implied probability by at least min_edge.
"""

import math
from predictor.odds import implied_prob, american_to_decimal


HOME_COURT_BOOST = 0.035   # ~3.5% home court win prob boost
REST_DAY_BOOST   = 0.015   # per extra rest day vs opponent (max 3 days)
BACK_TO_BACK_PEN = 0.055   # back-to-back penalty
SHARP_BOOST      = 0.025   # sharp money signal overlay


def _clamp(val: float, lo=0.10, hi=0.90) -> float:
    return max(lo, min(hi, val))


def predict_game(
    home_team:    str,
    away_team:    str,
    home_form:    dict,
    away_form:    dict,
    home_rest:    int,
    away_rest:    int,
    h2h:          dict,
    home_season:  dict,
    away_season:  dict,
    home_inj_adj: float,
    away_inj_adj: float,
    # New signals
    home_advanced: dict | None = None,
    away_advanced: dict | None = None,
    four_factors:  dict | None = None,
    travel_adj:    dict | None = None,
    sharp_lean:    dict | None = None,
    ref_total_adj: float = 0.0,
) -> dict:
    """
    Returns prediction dict:
    {home_win_prob, away_win_prob, predicted_margin, predicted_total,
     confidence, factors}
    """
    factors = {}

    home_adv = home_advanced or {}
    away_adv = away_advanced or {}
    ff       = four_factors  or {}
    trav     = travel_adj    or {}
    sharp    = sharp_lean    or {}

    # --- 1. Advanced Net Rating (per 100 possessions) ---
    home_net = home_adv.get("net_rtg", home_season.get("net_rating", 0.0))
    away_net = away_adv.get("net_rtg", away_season.get("net_rating", 0.0))
    net_diff = home_net - away_net
    # Each net rating point ≈ 1.5% win prob shift
    net_adj  = net_diff * 0.015
    factors["net_rating"] = round(net_adj, 4)

    # --- 2. Four Factors differential ---
    ff_adj = 0.0
    if ff:
        # eFG% edge: 1% eFG differential ≈ 0.8% win prob
        ff_adj += ff.get("efg_edge", 0.0) * 0.80
        # TOV% edge: fewer turnovers = more possessions
        ff_adj += ff.get("tov_edge", 0.0) * 0.50
        # ORB% edge: more second chances
        ff_adj += ff.get("orb_edge", 0.0) * 0.30
        # FT rate edge: getting to the line more
        ff_adj += ff.get("ftr_edge", 0.0) * 0.20
    factors["four_factors"] = round(ff_adj, 4)

    # --- 3. Recent Form ---
    home_wr = home_form.get("win_rate", 0.5)
    away_wr = away_form.get("win_rate", 0.5)
    form_adj = (home_wr - away_wr) * 0.15
    factors["recent_form"] = round(form_adj, 4)

    # --- 4. Home Court ---
    factors["home_court"] = HOME_COURT_BOOST

    # --- 5. Rest Advantage ---
    rest_diff = min(home_rest, 3) - min(away_rest, 3)
    rest_adj  = rest_diff * REST_DAY_BOOST
    if home_rest == 0:
        rest_adj -= BACK_TO_BACK_PEN
    if away_rest == 0:
        rest_adj += BACK_TO_BACK_PEN
    factors["rest"] = round(rest_adj, 4)

    # --- 6. Head-to-Head ---
    h2h_games = h2h.get("games", 0)
    if h2h_games > 0:
        h2h_wr  = h2h.get("team1_wins", 0) / h2h_games
        h2h_adj = (h2h_wr - 0.5) * 0.10
    else:
        h2h_adj = 0.0
    factors["h2h"] = round(h2h_adj, 4)

    # --- 7. Injury Impact ---
    inj_margin = home_inj_adj - away_inj_adj
    inj_adj    = inj_margin * 0.008
    factors["injuries"] = round(inj_adj, 4)

    # --- 8. Travel Fatigue ---
    travel_home_adj = trav.get("home_adj", 0.0)
    travel_away_adj = trav.get("away_adj", 0.0)
    # Away team penalty benefits the home team (and vice versa if home traveled)
    travel_net = travel_home_adj - travel_away_adj
    factors["travel"] = round(travel_net, 4)

    # --- 9. Sharp Money Overlay ---
    sharp_adj = sharp.get("home_adj", 0.0) - sharp.get("away_adj", 0.0)
    if sharp_adj != 0:
        factors["sharp_money"] = round(sharp_adj, 4)

    # --- Combine ---
    home_win_prob = (0.50
                     + net_adj
                     + ff_adj
                     + form_adj
                     + HOME_COURT_BOOST
                     + rest_adj
                     + h2h_adj
                     + inj_adj
                     + travel_net
                     + sharp_adj)
    home_win_prob = _clamp(home_win_prob)
    away_win_prob = round(1.0 - home_win_prob, 4)

    # --- Predicted Margin ---
    # Use pace-adjusted scoring when advanced stats available
    home_ortg = home_adv.get("ortg", 0)
    away_ortg = away_adv.get("ortg", 0)
    home_drtg = home_adv.get("drtg", 0)
    away_drtg = away_adv.get("drtg", 0)
    pace_avg  = ff.get("pace_avg", 100.0) if ff else 100.0

    if home_ortg and away_drtg and pace_avg:
        # Pace-adjusted expected scores per game
        pred_home_score = ((home_ortg + away_drtg) / 2) * (pace_avg / 100) * 1.0 + home_inj_adj + 2.5
        pred_away_score = ((away_ortg + home_drtg) / 2) * (pace_avg / 100) * 1.0 + away_inj_adj
    else:
        # Fallback to form-based scoring
        home_avg = home_form.get("avg_pts", home_season.get("pts", 112))
        away_avg = away_form.get("avg_pts", away_season.get("pts", 112))
        home_def = home_season.get("opp_pts", 112)
        away_def = away_season.get("opp_pts", 112)
        pred_home_score = (home_avg + away_def) / 2 + home_inj_adj + 2.5
        pred_away_score = (away_avg + home_def) / 2 + away_inj_adj

    pred_margin = round(pred_home_score - pred_away_score, 1)
    pred_total  = round(pred_home_score + pred_away_score + ref_total_adj, 1)

    # Confidence = how far we are from 50/50
    confidence = round(abs(home_win_prob - 0.50) * 2, 4)

    return {
        "home_team":        home_team,
        "away_team":        away_team,
        "home_win_prob":    round(home_win_prob, 4),
        "away_win_prob":    round(away_win_prob, 4),
        "predicted_margin": pred_margin,
        "predicted_total":  pred_total,
        "confidence":       confidence,
        "factors":          factors,
    }


def find_value_bets(prediction: dict, game_odds: dict, min_edge: float = 0.04) -> list[dict]:
    """
    Compares our probabilities against market odds to find value bets.
    Returns list of bet dicts sorted by edge descending.
    """
    bets = []
    home = prediction["home_team"]
    away = prediction["away_team"]

    # --- Moneyline ---
    if game_odds.get("h2h_home") and game_odds.get("h2h_away"):
        for team, our_prob, ml_odds in [
            (home, prediction["home_win_prob"], game_odds["h2h_home"]),
            (away, prediction["away_win_prob"], game_odds["h2h_away"]),
        ]:
            mkt_prob = implied_prob(ml_odds)
            edge     = our_prob - mkt_prob
            if edge >= min_edge:
                bets.append({
                    "type":     "moneyline",
                    "team":     team,
                    "side":     "home" if team == home else "away",
                    "odds":     ml_odds,
                    "our_prob": round(our_prob, 4),
                    "mkt_prob": round(mkt_prob, 4),
                    "edge":     round(edge, 4),
                    "decimal":  american_to_decimal(ml_odds),
                })

    # --- Spread ---
    spread_line = game_odds.get("spread_line")
    if spread_line is not None and prediction["predicted_margin"] is not None:
        pred_margin      = prediction["predicted_margin"]
        home_covers_prob = _margin_to_cover_prob(pred_margin, spread_line)
        away_covers_prob = 1.0 - home_covers_prob

        for side, prob, s_odds in [
            ("home", home_covers_prob, game_odds.get("spread_home")),
            ("away", away_covers_prob, game_odds.get("spread_away")),
        ]:
            if s_odds is None:
                continue
            mkt_prob = implied_prob(s_odds)
            edge     = prob - mkt_prob
            if edge >= min_edge:
                team = home if side == "home" else away
                bets.append({
                    "type":     "spread",
                    "team":     team,
                    "side":     side,
                    "line":     spread_line if side == "home" else -spread_line,
                    "odds":     s_odds,
                    "our_prob": round(prob, 4),
                    "mkt_prob": round(mkt_prob, 4),
                    "edge":     round(edge, 4),
                    "decimal":  american_to_decimal(s_odds),
                })

    # --- Totals ---
    total_line = game_odds.get("total_line")
    if total_line is not None and prediction["predicted_total"] is not None:
        pred_total = prediction["predicted_total"]
        over_prob  = _total_to_over_prob(pred_total, total_line)
        under_prob = 1.0 - over_prob

        for side, prob, t_odds in [
            ("over",  over_prob,  game_odds.get("total_over")),
            ("under", under_prob, game_odds.get("total_under")),
        ]:
            if t_odds is None:
                continue
            mkt_prob = implied_prob(t_odds)
            edge     = prob - mkt_prob
            if edge >= min_edge:
                bets.append({
                    "type":     "total",
                    "side":     side,
                    "team":     f"{away} @ {home}",
                    "line":     total_line,
                    "odds":     t_odds,
                    "our_prob": round(prob, 4),
                    "mkt_prob": round(mkt_prob, 4),
                    "edge":     round(edge, 4),
                    "decimal":  american_to_decimal(t_odds),
                })

    bets.sort(key=lambda x: x["edge"], reverse=True)
    return bets


def kelly_stake(edge: float, decimal_odds: float, bankroll: float,
                half_kelly: bool = True, max_pct: float = 0.05) -> float:
    """Kelly Criterion bet sizing."""
    b = decimal_odds - 1
    p = edge + (1 / decimal_odds)
    q = 1 - p
    if b <= 0:
        return 0.0
    kelly = (b * p - q) / b
    if half_kelly:
        kelly *= 0.5
    kelly = max(0.0, min(kelly, max_pct))
    return round(kelly * bankroll, 2)


def _margin_to_cover_prob(pred_margin: float, spread_line: float) -> float:
    """P(home covers spread). Uses normal dist approximation (std ~12 pts)."""
    needed = -spread_line
    diff   = pred_margin - needed
    std    = 12.0
    z      = diff / std
    prob   = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return _clamp(prob, 0.10, 0.90)


def _total_to_over_prob(pred_total: float, line: float) -> float:
    """P(game total goes over the line)."""
    diff = pred_total - line
    std  = 14.0
    z    = diff / std
    prob = 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return _clamp(prob, 0.10, 0.90)
