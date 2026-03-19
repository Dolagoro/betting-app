# Multi-Sport Predictor Web App

This project started as an NBA-only predictor bot. It now supports a shared multi-sport web architecture with:

- NBA support preserved
- La Liga added as the first soccer integration
- shared dashboard, picks, bankroll, history, and refresh flows
- sport-aware backend routes and frontend filtering

## Repo Analysis

- Original NBA-only assumptions lived in:
  - `predictor/*`
  - `app/services/analysis_service.py`
  - a single flat router
  - frontend pages that assumed NBA-shaped payloads
- Bankroll and history already existed in `bankroll_state.json`, but records did not consistently carry `sport` / `league`.
- The existing app had reusable value in:
  - NBA prediction logic
  - bankroll tracking
  - result settlement
  - trust-label work already added for heuristic model outputs

## Multi-Sport Refactor

The backend is now split into shared infrastructure plus sport adapters:

- `app/api/routes/`
  - `health.py`
  - `bankroll.py`
  - `picks.py`
  - `nba.py`
  - `soccer.py`
- `app/services/`
  - `bankroll/`
  - `history/`
  - `odds/`
  - `predictions/`
- `app/sports/`
  - `nba/service.py`
  - `soccer/service.py`
  - `soccer/leagues.py`

### Current sport adapters

- NBA
  - Wrapped behind `NBAAdapter`
  - Reuses the existing NBA analysis flow instead of rewriting predictor logic
- Soccer / La Liga
  - Wrapped behind `LaLigaAdapter`
  - Uses `SOCCER_API_KEY` for fixture/standings data
  - Uses `ODDS_API_KEY` for odds
  - Produces normalized events/picks for the shared app

## Shared Data Model

The app now uses a normalized cross-sport shape for picks/history/events, including:

- `sport`
- `league`
- `event_id`
- `event_time`
- `home_team`
- `away_team`
- `market_type`
- `selection`
- `odds`
- `implied_probability`
- `model_probability`
- `edge`
- `confidence`
- `recommended_stake`
- `rationale`
- `status`
- `result`
- `profit_loss`

This lets the dashboard, bankroll, and history screens work across sports.

## La Liga Support Added

### Backend

- fixtures
- standings-backed context
- recent form derivation
- odds normalization
- pick generation for:
  - Match Winner
  - Over/Under Goals
  - Both Teams To Score
  - Double Chance display scaffolding when derivable from market data

### Frontend

- sport selector: `All Sports / NBA / La Liga`
- combined dashboard filtering
- combined games filtering
- combined picks filtering
- bankroll/history sport filtering
- sport/league badges on picks and history

## API Endpoints

### Shared

- `GET /api/health`
- `GET /api/dashboard?sport=all|nba|soccer`
- `GET /api/games/today?sport=all|nba|soccer`
- `GET /api/picks/today?sport=all|nba|soccer`
- `GET /api/props/today?sport=all|nba`
- `GET /api/bankroll?sport=all|nba|soccer`
- `GET /api/bets/history?sport=all|nba|soccer`
- `GET /api/model/insights?sport=all|nba|soccer`
- `GET /api/settings`
- `POST /api/refresh?sport=all|nba|soccer`

### NBA

- `GET /api/nba/games`
- `GET /api/nba/picks`
- `GET /api/nba/insights`

### Soccer / La Liga

- `GET /api/soccer/la-liga/fixtures`
- `GET /api/soccer/la-liga/picks`
- `GET /api/soccer/la-liga/insights`

## Environment / Config

Create `.env` from `.env.example` and configure:

```bash
copy .env.example .env
```

Required for NBA:

- `ODDS_API_KEY`
- `BALLDONTLIE_API_KEY`

Required for La Liga:

- `SOCCER_API_KEY`

Optional:

- `SOCCER_ENABLED=true`
- `SOCCER_DEFAULT_LEAGUE=la-liga`
- email settings for the legacy CLI flow

## Run Instructions

### Backend

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend runs at `http://127.0.0.1:8000`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://127.0.0.1:5173`.

## What Was Refactored

- Converted the backend from a flat NBA-only routing layer into shared route modules.
- Added a multi-sport prediction registry and sport adapters.
- Preserved NBA while isolating it behind an adapter.
- Added a new La Liga soccer adapter.
- Normalized bankroll/history records to include sport and league metadata.
- Updated the frontend to support multi-sport filtering without duplicating pages.

## What Was Added

- Multi-sport shared API surface
- La Liga fixtures/picks/insights
- sport selector in the UI
- combined all-sports dashboard views
- sport-aware bankroll/history presentation
- `SOCCER_API_KEY` configuration support

## Known Issues / Next Steps

- Soccer markets depend on upstream odds coverage; Double Chance is currently displayed only when derivable and is not fully priced independently.
- Soccer prediction logic is intentionally simple and transparent, not calibrated or backtested.
- NBA prop support remains NBA-only.
- `bankroll_state.json` is still a single shared file, so concurrent writers remain a risk.
- The legacy CLI still exists and still targets NBA flows.
- Several data sources remain scrape/API dependent and may drift:
  - Basketball Reference
  - ESPN injuries
  - Action Network
  - football-data.org availability/coverage
- I could not fully execute backend/frontend runtime verification here because Python and Node executables are not available in this shell environment.
