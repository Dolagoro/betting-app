"""Pre-game picks email."""

from datetime import datetime
from notifier.email_client import send_email


def send_pregame_report(picks: list[dict], bankroll: float, date_str: str):
    n     = len(picks)
    total = sum(p["amount"] for p in picks)
    subj  = f"NBA Predictor — {date_str} | {n} bet(s) placed · ${total:,.2f} wagered"
    html  = _build_html(picks, bankroll, date_str)
    send_email(subj, html)


def _plain_english(picks: list[dict], bankroll: float) -> str:
    if not picks:
        return "<p style='margin:0 0 10px'>The bot looked at every NBA game today and didn't find any bets where the odds were good enough in our favor. Think of it like a card player folding when they have a bad hand — sometimes NOT betting is the smartest move. Our $" + f"{bankroll:,.2f} stays safe for a better opportunity.</p>"

    lines = [f"<p style='margin:0 0 10px'>The bot analyzed today's {len(set(p['home_team']+p['away_team'] for p in picks))} NBA game(s) and found <strong>{len(picks)} bet(s)</strong> where our math gives us an edge over the house. Here's the breakdown:</p>"]

    for p in picks:
        bt   = p["bet_type"]
        edge = p["edge"] * 100

        if bt == "moneyline":
            desc = f"We're betting <strong>{p['team']}</strong> to WIN outright."
            why  = f"Our model gives them a {p['our_prob']*100:.1f}% chance, but the sportsbook only prices them at {p['mkt_prob']*100:.1f}%. That's a {edge:.1f}% edge — like getting paid more than the true odds of a coin flip."
        elif bt == "spread":
            desc = f"We're betting <strong>{p['team']}</strong> to cover the {p['line']:+.1f} point spread."
            why  = f"We think they'll win by enough to beat the line. Our edge over the market: {edge:.1f}%."
        elif bt == "player_prop":
            stat_labels = {"player_points": "points", "player_rebounds": "rebounds",
                           "player_assists": "assists", "player_threes": "3-pointers"}
            stat_name = stat_labels.get(p.get("market", ""), "stat")
            desc = f"We're betting <strong>{p['team']}</strong> goes <strong>{p['side'].upper()}</strong> {p['line']} {stat_name}."
            why  = f"Their rolling average is {p.get('avg_stat', '?')} with a {edge:.1f}% edge over DraftKings."
        else:
            desc = f"We're betting the <strong>{p['side'].upper()}</strong> on total points ({p['line']} line) in {p['team']}."
            why  = f"Our scoring model predicts this game goes {'over' if p['side']=='over' else 'under'} that number. Edge: {edge:.1f}%."

        lines.append(f"<p style='margin:0 0 10px'><strong>Bet:</strong> {desc} <strong>Why:</strong> {why} We're wagering <strong>${p['amount']:,.2f}</strong> on this one.</p>")

    total_wagered = sum(p["amount"] for p in picks)
    lines.append(f"<p style='margin:0 0 10px'>Total wagered today: <strong>${total_wagered:,.2f}</strong>. Bankroll after bets: <strong>${bankroll:,.2f}</strong>. We'll send you the results email once all games finish tonight.</p>")
    return "".join(lines)


def _build_html(picks: list[dict], bankroll: float, date_str: str) -> str:
    now      = datetime.now().strftime("%B %d, %Y — %I:%M %p ET")
    total    = sum(p["amount"] for p in picks)
    summary  = _plain_english(picks, bankroll)

    def row_bg(i): return "#f9f9f9" if i % 2 == 0 else "#ffffff"

    rows = ""
    for i, p in enumerate(picks):
        edge_color = "#27ae60" if p["edge"] >= 0.06 else "#e67e22"
        type_label = {"moneyline": "ML", "spread": "SPREAD", "total": "TOTAL", "player_prop": "PROP"}.get(p["bet_type"], p["bet_type"].upper())
        rows += f"""
        <tr style="background:{row_bg(i)}">
          <td style="padding:8px 12px">{p['away_team']} @ {p['home_team']}</td>
          <td style="padding:8px 12px;font-weight:bold;color:#2980b9">{type_label}</td>
          <td style="padding:8px 12px;font-weight:bold">{p['team']}</td>
          <td style="padding:8px 12px">{p['line'] if p.get('line') else '—'}</td>
          <td style="padding:8px 12px">{'+' if p['odds']>0 else ''}{p['odds']}</td>
          <td style="padding:8px 12px">{p['our_prob']*100:.1f}%</td>
          <td style="padding:8px 12px">{p['mkt_prob']*100:.1f}%</td>
          <td style="padding:8px 12px;color:{edge_color};font-weight:bold">+{p['edge']*100:.1f}%</td>
          <td style="padding:8px 12px;font-weight:bold">${p['amount']:,.2f}</td>
        </tr>"""

    table = f"""
    <h3 style="color:#2c3e50;margin-top:30px">Today's Bets ({len(picks)})</h3>
    {"<p style='color:#888;font-style:italic'>No value bets found today.</p>" if not picks else f'''
    <div style="overflow-x:auto">
    <table style="width:100%;border-collapse:collapse;font-size:13px">
      <thead><tr style="background:#1a3a2f;color:#fff">
        <th style="padding:8px 12px;text-align:left">Game</th>
        <th style="padding:8px 12px;text-align:left">Type</th>
        <th style="padding:8px 12px;text-align:left">Pick</th>
        <th style="padding:8px 12px;text-align:left">Line</th>
        <th style="padding:8px 12px;text-align:left">Odds</th>
        <th style="padding:8px 12px;text-align:left">Our %</th>
        <th style="padding:8px 12px;text-align:left">Market %</th>
        <th style="padding:8px 12px;text-align:left">Edge</th>
        <th style="padding:8px 12px;text-align:left">Wager</th>
      </tr></thead>
      <tbody>{rows}</tbody>
    </table></div>'''}"""

    return f"""
<!DOCTYPE html><html>
<body style="font-family:Arial,sans-serif;margin:0;padding:0;background:#f0f2f5">
<div style="max-width:900px;margin:20px auto;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,0.1)">
  <div style="background:#1a3a2f;color:#fff;padding:24px 30px">
    <h1 style="margin:0;font-size:22px">NBA Betting Bot — Pre-Game Picks</h1>
    <p style="margin:6px 0 0;color:#aaa;font-size:13px">{now}</p>
  </div>
  <div style="display:flex;gap:0;border-bottom:1px solid #eee">
    <div style="flex:1;padding:20px 24px;border-right:1px solid #eee">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Bankroll</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:#2c3e50">${bankroll:,.2f}</p>
    </div>
    <div style="flex:1;padding:20px 24px;border-right:1px solid #eee">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Bets Today</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:#2c3e50">{len(picks)}</p>
    </div>
    <div style="flex:1;padding:20px 24px">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Total Wagered</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:#8e44ad">${total:,.2f}</p>
    </div>
  </div>
  <div style="padding:24px 30px">
    <div style="background:#f0f7ff;border-left:4px solid #2980b9;border-radius:0 6px 6px 0;padding:18px 22px;margin-bottom:24px">
      <h3 style="margin:0 0 12px;color:#1a252f;font-size:15px">Today's Picks — Plain & Simple</h3>
      <div style="color:#34495e;font-size:13px;line-height:1.7">{summary}</div>
    </div>
    {table}
  </div>
  <div style="background:#f8f9fa;padding:16px 30px;border-top:1px solid #eee;font-size:12px;color:#aaa">
    Simulated paper betting only. No real money involved. Results email tonight after games finish.
  </div>
</div>
</body></html>"""
