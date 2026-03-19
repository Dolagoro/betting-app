"""
Launch announcement email for waitlist subscribers.

Usage:
    python -c "from notifier.launch_email import send_launch_email; send_launch_email()"

Before sending:
    1. Set PAYMENT_LINK below to your Stripe payment link
    2. Set WAITLIST_EMAILS below to your list of waitlist addresses
"""

from notifier.email_client import load_config
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ── Configure before sending ──────────────────────────────────────────────────
PAYMENT_LINK  = "https://your-stripe-payment-link-here"   # TODO: replace with Stripe link
WAITLIST_EMAILS = [
    # "friend@gmail.com",
    # "another@example.com",
]
# ─────────────────────────────────────────────────────────────────────────────


def send_launch_email():
    if not WAITLIST_EMAILS:
        print("No waitlist emails configured. Add addresses to WAITLIST_EMAILS in launch_email.py")
        return
    if "your-stripe-payment-link-here" in PAYMENT_LINK:
        print("Warning: PAYMENT_LINK is still a placeholder. Update it before sending.")
        return

    config   = load_config()
    sender   = config["email"]
    password = config["email_password"]
    subject  = "NBA Picks Bot — We're Live 🏀"
    html     = _build_html()

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.ehlo()
        server.starttls()
        server.login(sender, password)
        for addr in WAITLIST_EMAILS:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"]    = sender
            msg["To"]      = addr
            msg.attach(MIMEText(html, "html"))
            server.sendmail(sender, addr, msg.as_string())
            print(f"  Sent to {addr}")

    print(f"Launch email sent to {len(WAITLIST_EMAILS)} recipient(s).")


def _build_html() -> str:
    return f"""
<!DOCTYPE html><html>
<body style="font-family:Arial,sans-serif;margin:0;padding:0;background:#f0f2f5">
<div style="max-width:620px;margin:30px auto;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,0.1)">

  <!-- Header -->
  <div style="background:#1a3a2f;color:#fff;padding:32px 36px">
    <h1 style="margin:0;font-size:24px;letter-spacing:-0.3px">NBA Picks Bot is Live</h1>
    <p style="margin:8px 0 0;color:#8fbc9f;font-size:14px">You signed up for early access — it's time.</p>
  </div>

  <!-- Body -->
  <div style="padding:32px 36px;color:#333">

    <p style="margin:0 0 18px;font-size:15px;line-height:1.7">
      Hey — a while back you showed interest in getting NBA picks from our prediction model.
      We're officially ready to open it up.
    </p>

    <!-- What it is -->
    <div style="background:#f7f9f7;border-radius:8px;padding:22px 26px;margin-bottom:24px">
      <h2 style="margin:0 0 14px;font-size:16px;color:#1a3a2f">What is this exactly?</h2>
      <p style="margin:0 0 12px;font-size:14px;line-height:1.7;color:#444">
        Every day before NBA games tip off, our model analyzes every game on the slate — team form,
        rest days, travel fatigue, injuries, sharp money, referee tendencies, and more — and identifies
        bets where the math gives us a real edge over the sportsbook.
      </p>
      <p style="margin:0;font-size:14px;line-height:1.7;color:#444">
        You get an email with the day's top picks: the game, the bet, the odds, and a plain-English
        explanation of why the model likes it. No fluff, no hype — just the edge.
      </p>
    </div>

    <!-- What you get -->
    <h2 style="margin:0 0 14px;font-size:16px;color:#1a3a2f">What you get</h2>
    <table style="width:100%;border-collapse:collapse;margin-bottom:24px">
      <tr>
        <td style="padding:10px 0;border-bottom:1px solid #eee;font-size:14px;color:#444">
          <span style="color:#1a7a4a;font-weight:bold;margin-right:10px">✓</span>
          Daily picks email before games tip off
        </td>
      </tr>
      <tr>
        <td style="padding:10px 0;border-bottom:1px solid #eee;font-size:14px;color:#444">
          <span style="color:#1a7a4a;font-weight:bold;margin-right:10px">✓</span>
          Spread, moneyline, totals, and player props
        </td>
      </tr>
      <tr>
        <td style="padding:10px 0;border-bottom:1px solid #eee;font-size:14px;color:#444">
          <span style="color:#1a7a4a;font-weight:bold;margin-right:10px">✓</span>
          Plain-English reasoning behind every pick
        </td>
      </tr>
      <tr>
        <td style="padding:10px 0;font-size:14px;color:#444">
          <span style="color:#1a7a4a;font-weight:bold;margin-right:10px">✓</span>
          Model powered by stats, travel, injuries, sharp money & more
        </td>
      </tr>
    </table>

    <!-- Pricing -->
    <div style="background:#1a3a2f;color:#fff;border-radius:8px;padding:22px 26px;margin-bottom:24px;text-align:center">
      <p style="margin:0 0 4px;font-size:13px;color:#8fbc9f;text-transform:uppercase;letter-spacing:0.8px">Monthly Subscription</p>
      <p style="margin:0;font-size:42px;font-weight:bold;letter-spacing:-1px">$10<span style="font-size:18px;font-weight:normal;color:#8fbc9f">/mo</span></p>
      <p style="margin:10px 0 0;font-size:13px;color:#8fbc9f;line-height:1.6">
        Subscription automatically pauses at the end of the NBA season<br>
        and resumes when the next season tips off — you only pay when picks are live.
      </p>
    </div>

    <!-- CTA -->
    <div style="text-align:center;margin-bottom:28px">
      <a href="{PAYMENT_LINK}"
         style="display:inline-block;background:#1a7a4a;color:#fff;text-decoration:none;
                font-size:16px;font-weight:bold;padding:16px 40px;border-radius:8px;
                letter-spacing:0.2px">
        Subscribe — $10/month
      </a>
      <p style="margin:12px 0 0;font-size:12px;color:#aaa">Picks start the day after you subscribe.</p>
    </div>

    <p style="margin:0;font-size:13px;color:#888;line-height:1.7">
      Questions? Just reply to this email. Thanks for your early interest — we built this for people
      who want the edge without doing all the math themselves.
    </p>

  </div>

  <!-- Footer -->
  <div style="background:#f8f9fa;padding:16px 36px;border-top:1px solid #eee;font-size:11px;color:#bbb;line-height:1.6">
    You're receiving this because you signed up for early access to NBA Picks Bot.
    These are suggested picks only — not financial advice. Always bet responsibly.
  </div>

</div>
</body></html>"""
