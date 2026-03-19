"""Shared email sending utility."""

import smtplib
import os
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "..", "config.json")


def load_config() -> dict:
    env = {
        "email":              os.environ.get("BOT_EMAIL"),
        "email_password":     os.environ.get("BOT_EMAIL_PASSWORD"),
        "recipient":          os.environ.get("BOT_RECIPIENT"),
        "preview_recipients": os.environ.get("BOT_RECIPIENTS_PREVIEW", ""),
        "odds_api_key":       os.environ.get("ODDS_API_KEY"),
        "min_edge":           float(os.environ.get("MIN_EDGE", 0.04)),
        "half_kelly":         os.environ.get("HALF_KELLY", "true").lower() == "true",
        "max_bet_pct":        float(os.environ.get("MAX_BET_PCT", 0.20)),
    }
    if env["email"] and env["email_password"] and env["recipient"]:
        return env
    with open(CONFIG_FILE) as f:
        cfg = json.load(f)
        # Allow env override of preview_recipients even when using config file
        if env["preview_recipients"]:
            cfg["preview_recipients"] = env["preview_recipients"]
        return cfg


def send_email(subject: str, html_body: str):
    config    = load_config()
    sender    = config["email"]
    password  = config["email_password"]
    recipient = config["recipient"]

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = sender
    msg["To"]      = recipient
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.ehlo()
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, recipient, msg.as_string())


def send_preview_email(subject: str, html_body: str):
    """Send the suggested picks email to preview recipients."""
    config    = load_config()
    raw       = config.get("preview_recipients", "")
    recipients = [r.strip() for r in raw.split(",") if r.strip()]
    if not recipients:
        return

    sender   = config["email"]
    password = config["email_password"]

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.ehlo()
        server.starttls()
        server.login(sender, password)
        for addr in recipients:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"]    = sender
            msg["To"]      = addr
            msg.attach(MIMEText(html_body, "html"))
            server.sendmail(sender, addr, msg.as_string())
