"""Results email with P&L summary and all-time progress chart."""

import base64
import io
from datetime import datetime
from notifier.email_client import send_email


def send_results_report(settled: list[dict], bankroll: float,
                        snapshots: list[dict], date_str: str):
    wins   = [b for b in settled if b.get("result") == "win"]
    losses = [b for b in settled if b.get("result") == "loss"]
    pushes = [b for b in settled if b.get("result") == "push"]
    daily_pnl = sum(b.get("pnl", 0) for b in settled)
    total_pnl = round(bankroll - 1_000.0, 2)

    sign  = "+" if daily_pnl >= 0 else ""
    subj  = f"NBA Predictor — {date_str} Results | {len(wins)}W {len(losses)}L | {sign}${daily_pnl:,.2f}"
    html  = _build_html(settled, wins, losses, pushes, daily_pnl, total_pnl, bankroll, snapshots, date_str)
    send_email(subj, html)


def _plain_english(settled, wins, losses, pushes, daily_pnl, total_pnl, bankroll) -> str:
    if not settled:
        return "<p style='margin:0 0 10px'>No bets were settled today — either no games were played or results aren't in yet.</p>"

    lines = []
    record = f"{len(wins)}W / {len(losses)}L" + (f" / {len(pushes)}P" if pushes else "")

    if daily_pnl > 0:
        mood = f"Great day! We went {record} and made <strong>${daily_pnl:,.2f}</strong>. The model found real edges and they paid off — like finding a vending machine that gives you $1.20 back for every $1 you put in."
    elif daily_pnl < 0:
        mood = f"Tough day — we went {record} and lost <strong>${abs(daily_pnl):,.2f}</strong>. Even the best models lose days. What matters is that every bet we placed had a mathematical edge. Over hundreds of bets, edges compound in our favor. Today was just variance."
    else:
        mood = f"Break-even day — {record}. Every push gave us our money back. We live to fight another day."
    lines.append(mood)

    for b in settled:
        ticker = f"{b['away_team']} @ {b['home_team']}"
        pnl    = b.get("pnl", 0)
        result = b.get("result", "").upper()
        score  = f"{b.get('home_score','?')}-{b.get('away_score','?')}"
        color  = "🟢" if pnl > 0 else "🔴" if pnl < 0 else "⚪"

        if b["bet_type"] == "moneyline":
            desc = f"bet on <strong>{b['team']}</strong> to win"
        elif b["bet_type"] == "spread":
            desc = f"bet on <strong>{b['team']}</strong> {b.get('line',0):+.1f}"
        elif b["bet_type"] == "player_prop":
            stat_labels = {"player_points": "PTS", "player_rebounds": "REB",
                           "player_assists": "AST", "player_threes": "3PM"}
            stat_label = stat_labels.get(b.get("market", ""), "STAT")
            desc = f"prop — <strong>{b['team']}</strong> {b['side'].upper()} {b.get('line', 0)} {stat_label}"
        else:
            desc = f"bet the <strong>{b['side'].upper()}</strong> {b.get('line',0)} total"

        lines.append(f"<p style='margin:0 0 8px'>{color} <strong>{ticker}</strong> (Final: {score}) — {desc} → <strong>{result}</strong> | {'+'if pnl>=0 else ''}${pnl:,.2f}</p>")

    if total_pnl > 0:
        overall = f"Overall since day one, we're <strong>UP ${total_pnl:,.2f}</strong>. Our bankroll has grown from $1,000 to ${bankroll:,.2f}. The system is working."
    elif total_pnl < 0:
        overall = f"Overall we're <strong>DOWN ${abs(total_pnl):,.2f}</strong> from our $1,000 start. Current bankroll: ${bankroll:,.2f}. Stay patient — edge betting is a long game."
    else:
        overall = f"We're exactly even from our $1,000 start. Bankroll: ${bankroll:,.2f}."
    lines.append(f"<p style='margin:12px 0 0'>{overall}</p>")

    return "".join(lines)


def _build_chart(snapshots: list) -> str | None:
    if len(snapshots) < 2:
        return None
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
        from datetime import datetime as dt

        dates  = [dt.strptime(s["date"], "%Y-%m-%d") for s in snapshots]
        values = [s["value"] for s in snapshots]
        start  = 1_000.0
        final  = values[-1]
        color  = "#27ae60" if final >= start else "#e74c3c"

        fig, ax = plt.subplots(figsize=(8, 3), dpi=130)
        fig.patch.set_facecolor("#ffffff")
        ax.set_facecolor("#f8f9fa")
        ax.plot(dates, values, color=color, linewidth=2.5, zorder=3)
        ax.fill_between(dates, values, start,
                        where=[v >= start for v in values], alpha=0.15, color="#27ae60", interpolate=True)
        ax.fill_between(dates, values, start,
                        where=[v < start for v in values],  alpha=0.15, color="#e74c3c", interpolate=True)
        ax.axhline(start, color="#aaaaaa", linewidth=1, linestyle="--", zorder=2)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        fig.autofmt_xdate(rotation=30, ha="right")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x:,.0f}"))
        ax.set_title("All-Time Bankroll", fontsize=12, fontweight="bold", color="#2c3e50", pad=10)
        ax.tick_params(colors="#555555", labelsize=8)
        for spine in ax.spines.values():
            spine.set_edgecolor("#dddddd")
        ax.grid(axis="y", color="#dddddd", linewidth=0.7, zorder=1)
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode("utf-8")
    except Exception:
        return None


def _build_html(settled, wins, losses, pushes, daily_pnl, total_pnl,
                bankroll, snapshots, date_str) -> str:
    now      = datetime.now().strftime("%B %d, %Y — %I:%M %p ET")
    sign     = "+" if daily_pnl >= 0 else ""
    pnl_color = "#27ae60" if daily_pnl >= 0 else "#e74c3c"
    tot_color = "#27ae60" if total_pnl >= 0 else "#e74c3c"
    summary  = _plain_english(settled, wins, losses, pushes, daily_pnl, total_pnl, bankroll)

    chart_b64 = _build_chart(snapshots)
    chart_section = ""
    if chart_b64:
        chart_section = f"""
    <h3 style="color:#2c3e50;margin-top:30px">All-Time Bankroll Progress</h3>
    <div style="background:#f8f9fa;border-radius:8px;padding:16px;text-align:center">
      <img src="data:image/png;base64,{chart_b64}" style="max-width:100%;border-radius:6px" alt="Bankroll chart"/>
    </div>"""

    def row_bg(i): return "#f9f9f9" if i % 2 == 0 else "#ffffff"

    rows = ""
    for i, b in enumerate(settled):
        pnl    = b.get("pnl", 0)
        result = b.get("result", "").upper()
        rc     = {"WIN": "#27ae60", "LOSS": "#e74c3c", "PUSH": "#888"}.get(result, "#888")
        bt     = {"moneyline": "ML", "spread": "SPREAD", "total": "TOTAL", "player_prop": "PROP"}.get(b["bet_type"], b["bet_type"].upper())
        rows += f"""
        <tr style="background:{row_bg(i)}">
          <td style="padding:8px 12px">{b['away_team']} @ {b['home_team']}</td>
          <td style="padding:8px 12px">{b.get('home_score','?')}-{b.get('away_score','?')}</td>
          <td style="padding:8px 12px;color:#2980b9;font-weight:bold">{bt}</td>
          <td style="padding:8px 12px">{b['team']}</td>
          <td style="padding:8px 12px">{b.get('line') or '—'}</td>
          <td style="padding:8px 12px">{'+' if b['odds']>0 else ''}{b['odds']}</td>
          <td style="padding:8px 12px">${b['amount']:,.2f}</td>
          <td style="padding:8px 12px;font-weight:bold;color:{rc}">{result}</td>
          <td style="padding:8px 12px;font-weight:bold;color:{pnl_color if pnl!=0 else '#888'}">{'+'if pnl>=0 else ''}${pnl:,.2f}</td>
        </tr>"""

    table = f"""
    <h3 style="color:#2c3e50;margin-top:30px">Today's Results ({len(settled)} bets)</h3>
    {"<p style='color:#888;font-style:italic'>No bets settled today.</p>" if not settled else f'''
    <div style="overflow-x:auto">
    <table style="width:100%;border-collapse:collapse;font-size:13px">
      <thead><tr style="background:#1a3a2f;color:#fff">
        <th style="padding:8px 12px;text-align:left">Game</th>
        <th style="padding:8px 12px;text-align:left">Score</th>
        <th style="padding:8px 12px;text-align:left">Type</th>
        <th style="padding:8px 12px;text-align:left">Pick</th>
        <th style="padding:8px 12px;text-align:left">Line</th>
        <th style="padding:8px 12px;text-align:left">Odds</th>
        <th style="padding:8px 12px;text-align:left">Wagered</th>
        <th style="padding:8px 12px;text-align:left">Result</th>
        <th style="padding:8px 12px;text-align:left">P&L</th>
      </tr></thead>
      <tbody>{rows}</tbody>
    </table></div>'''}"""

    return f"""
<!DOCTYPE html><html>
<body style="font-family:Arial,sans-serif;margin:0;padding:0;background:#f0f2f5">
<div style="max-width:900px;margin:20px auto;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,0.1)">
  <div style="background:#1a3a2f;color:#fff;padding:24px 30px">
    <h1 style="margin:0;font-size:22px">NBA Betting Bot — Results</h1>
    <p style="margin:6px 0 0;color:#aaa;font-size:13px">{now}</p>
  </div>
  <div style="display:flex;gap:0;border-bottom:1px solid #eee">
    <div style="flex:1;padding:20px 24px;border-right:1px solid #eee">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Bankroll</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:#2c3e50">${bankroll:,.2f}</p>
    </div>
    <div style="flex:1;padding:20px 24px;border-right:1px solid #eee">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Today's P&L</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:{pnl_color}">{sign}${daily_pnl:,.2f}</p>
    </div>
    <div style="flex:1;padding:20px 24px;border-right:1px solid #eee">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">All-Time P&L</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:{tot_color}">{'+'if total_pnl>=0 else ''}${total_pnl:,.2f}</p>
    </div>
    <div style="flex:1;padding:20px 24px">
      <p style="margin:0;color:#888;font-size:12px;text-transform:uppercase">Record Today</p>
      <p style="margin:4px 0 0;font-size:26px;font-weight:bold;color:#2c3e50">{len(wins)}W / {len(losses)}L</p>
    </div>
  </div>
  <div style="padding:24px 30px">
    <div style="background:#f0f7ff;border-left:4px solid #2980b9;border-radius:0 6px 6px 0;padding:18px 22px;margin-bottom:24px">
      <h3 style="margin:0 0 12px;color:#1a252f;font-size:15px">Results — Plain & Simple</h3>
      <div style="color:#34495e;font-size:13px;line-height:1.7">{summary}</div>
    </div>
    {chart_section}
    {table}
  </div>
  <div style="background:#f8f9fa;padding:16px 30px;border-top:1px solid #eee;font-size:12px;color:#aaa">
    Simulated paper betting only. No real money involved.
  </div>
</div>
</body></html>"""
