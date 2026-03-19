"""Helpers for deriving the active NBA season and related labels."""

from __future__ import annotations

from datetime import date, datetime


def get_current_nba_season_start_year(ref_date: date | datetime | None = None) -> int:
    """
    Return the starting calendar year for the active NBA season.

    Examples:
    - November 2025 -> 2025 (2025-26 season)
    - March 2026 -> 2025 (2025-26 season)
    """
    if ref_date is None:
        ref_date = date.today()
    if isinstance(ref_date, datetime):
        ref_date = ref_date.date()
    return ref_date.year if ref_date.month >= 10 else ref_date.year - 1


def get_bref_season_label(ref_date: date | datetime | None = None) -> int:
    """Basketball Reference uses the ending year in its season URLs."""
    return get_current_nba_season_start_year(ref_date) + 1


def get_covers_season_slug(ref_date: date | datetime | None = None) -> str:
    start_year = get_current_nba_season_start_year(ref_date)
    return f"{start_year}-{start_year + 1}"
