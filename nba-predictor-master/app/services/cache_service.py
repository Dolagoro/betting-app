"""Filesystem cache helpers for analysis snapshots."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings


def load_analysis_cache() -> dict[str, Any] | None:
    path = get_settings().analysis_cache_dir / "legacy_nba_analysis.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save_analysis_cache(payload: dict[str, Any]) -> None:
    path = get_settings().analysis_cache_dir / "legacy_nba_analysis.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
