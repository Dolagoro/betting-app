"""Application settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Multi-Sport Predictor Dashboard API"
    environment: str = Field(default="development", alias="APP_ENV")
    api_prefix: str = "/api"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    odds_api_key: str = Field(default="", alias="ODDS_API_KEY")
    balldontlie_api_key: str = Field(default="", alias="BALLDONTLIE_API_KEY")
    soccer_api_key: str = Field(default="", alias="SOCCER_API_KEY")
    bot_email: str = Field(default="", alias="BOT_EMAIL")
    bot_email_password: str = Field(default="", alias="BOT_EMAIL_PASSWORD")
    bot_recipient: str = Field(default="", alias="BOT_RECIPIENT")
    bot_recipients_preview: str = Field(default="", alias="BOT_RECIPIENTS_PREVIEW")

    min_edge: float = Field(default=0.04, alias="MIN_EDGE")
    half_kelly: bool = Field(default=True, alias="HALF_KELLY")
    max_bet_pct: float = Field(default=0.05, alias="MAX_BET_PCT")
    max_daily_bets: int = Field(default=3, alias="MAX_DAILY_BETS")
    max_daily_pct: float = Field(default=0.15, alias="MAX_DAILY_PCT")
    max_prop_games: int = Field(default=5, alias="MAX_PROP_GAMES")
    soccer_enabled: bool = Field(default=True, alias="SOCCER_ENABLED")
    soccer_default_league: str = Field(default="la-liga", alias="SOCCER_DEFAULT_LEAGUE")

    bankroll_state_file: Path = ROOT_DIR / "bankroll_state.json"
    analysis_cache_dir: Path = ROOT_DIR / "data"

    def masked_configuration(self) -> dict[str, object]:
        def mask(value: str) -> str:
            if not value:
                return "missing"
            if len(value) <= 6:
                return "*" * len(value)
            return f"{value[:3]}{'*' * (len(value) - 6)}{value[-3:]}"

        return {
            "environment": self.environment,
            "min_edge": self.min_edge,
            "half_kelly": self.half_kelly,
            "max_bet_pct": self.max_bet_pct,
            "max_daily_bets": self.max_daily_bets,
            "max_daily_pct": self.max_daily_pct,
            "max_prop_games": self.max_prop_games,
            "soccer_enabled": self.soccer_enabled,
            "soccer_default_league": self.soccer_default_league,
            "odds_api_key": mask(self.odds_api_key),
            "balldontlie_api_key": mask(self.balldontlie_api_key),
            "soccer_api_key": mask(self.soccer_api_key),
            "bot_email": self.bot_email or "missing",
            "bot_recipient": self.bot_recipient or "missing",
            "preview_recipients": self.bot_recipients_preview or "missing",
            "analysis_cache_dir": str(self.analysis_cache_dir),
            "bankroll_state_file": str(self.bankroll_state_file),
        }


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    settings = AppSettings()
    settings.analysis_cache_dir.mkdir(parents=True, exist_ok=True)
    return settings
