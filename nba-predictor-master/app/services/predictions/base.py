"""Shared protocol for sport adapters."""

from __future__ import annotations

from typing import Any, Protocol


class SportAdapter(Protocol):
    sport: str
    league: str
    label: str

    def get_analysis(self, force_refresh: bool = False) -> dict[str, Any]:
        ...
