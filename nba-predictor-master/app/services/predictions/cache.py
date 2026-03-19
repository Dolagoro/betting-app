"""Per-sport analysis cache helpers."""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings


def cache_path(slug: str):
    return get_settings().analysis_cache_dir / f"analysis_{slug}.json"


def load_cache(slug: str) -> dict[str, Any] | None:
    path = cache_path(slug)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save_cache(slug: str, payload: dict[str, Any]) -> None:
    path = cache_path(slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
