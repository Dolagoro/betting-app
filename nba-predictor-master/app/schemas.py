"""Shared API schemas for the multi-sport dashboard."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


SportKey = Literal["all", "nba", "soccer"]
LeagueKey = Literal["nba", "la-liga"]
TrustLevel = Literal["high", "medium", "low"]


class HealthResponse(BaseModel):
    status: str
    generated_at: str | None = None
    cache_available: bool
    dependencies: dict[str, bool]
    sports: list[dict[str, Any]]


class SummaryCard(BaseModel):
    label: str
    value: str
    detail: str | None = None
    tone: Literal["default", "positive", "warning", "danger"] = "default"


class MarketOutcome(BaseModel):
    label: str
    odds: int | None = None
    line: float | None = None


class EventMarket(BaseModel):
    market_type: str
    label: str
    outcomes: list[MarketOutcome]


class FactorInsight(BaseModel):
    factor: str
    impact: float | str


class NormalizedPick(BaseModel):
    sport: str
    league: str
    event_id: str
    event_time: str
    home_team: str
    away_team: str
    market_type: str
    selection: str
    odds: int
    implied_probability: float | None = None
    model_probability: float | None = None
    edge: float
    confidence: float
    recommended_stake: float
    rationale: str
    trust_level: TrustLevel = "low"
    trust_summary: str
    caution_flags: list[str] = []
    status: str | None = None
    result: str | None = None
    profit_loss: float | None = None
    rank: int | None = None
    tags: list[str] = []


class NormalizedEvent(BaseModel):
    sport: str
    league: str
    event_id: str
    event_time: str
    home_team: str
    away_team: str
    status: str = "scheduled"
    confidence: float
    trust_level: TrustLevel = "low"
    trust_summary: str
    caution_flags: list[str] = []
    markets: list[EventMarket] = []
    insights: list[FactorInsight] = []
    recommendation: NormalizedPick | None = None
    model_snapshot: dict[str, Any] = {}


class SportInsightsResponse(BaseModel):
    sport: str
    league: str
    generated_at: str | None = None
    total_events: int
    total_picks: int
    factor_summary: list[dict[str, Any]]
    source_status: dict[str, str]
    notes: list[str] = []


class BankrollPoint(BaseModel):
    date: str
    value: float


class BankrollSummary(BaseModel):
    current_cash: float
    pending_exposure: float
    total_value: float
    starting_bankroll: float
    settled_bets: int
    pending_bets: int
    wins: int
    losses: int
    pushes: int
    win_rate: float
    roi: float
    profit: float
    by_type: list[dict[str, Any]]
    by_day: list[dict[str, Any]]
    by_sport: list[dict[str, Any]]
    snapshots: list[BankrollPoint]


class BetRecord(BaseModel):
    id: int | None = None
    sport: str
    league: str
    event_id: str
    event_time: str | None = None
    game_date: str | None = None
    home_team: str
    away_team: str
    market_type: str
    selection: str
    odds: int
    line: float | None = None
    amount: float
    implied_probability: float | None = None
    model_probability: float | None = None
    edge: float | None = None
    confidence: float | None = None
    recommended_stake: float | None = None
    rationale: str | None = None
    status: str | None = None
    result: str | None = None
    profit_loss: float | None = None
    placed_at: str | None = None
    settled_at: str | None = None
    tags: list[str] = []


class DashboardResponse(BaseModel):
    generated_at: str | None = None
    selected_sport: str
    summary_cards: list[SummaryCard]
    featured_picks: list[NormalizedPick]
    featured_events: list[NormalizedEvent]
    bankroll: BankrollSummary
    available_sports: list[dict[str, str]]


class SettingsResponse(BaseModel):
    configuration: dict[str, Any]
    environment_variables: list[str]
    notes: list[str]


class RefreshResponse(BaseModel):
    status: str
    generated_at: str
    sports: list[dict[str, Any]]
