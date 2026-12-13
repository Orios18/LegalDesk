"""Mock case registry (data-model.md Case): which fictional cases exist and who is assigned.

Read from ``data/cases/registry.json``; re-read when the file changes.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings


@dataclass(frozen=True)
class Case:
    case_id: str
    title: str
    assigned_lawyers: tuple[str, ...]


_cache: dict[tuple[str, float], dict[str, Case]] = {}


def _registry_path(data_dir: Path | None) -> Path:
    return (data_dir or get_settings().data_dir) / "cases" / "registry.json"


def all_cases(data_dir: Path | None = None) -> dict[str, Case]:
    path = _registry_path(data_dir)
    key = (str(path), path.stat().st_mtime)
    if key not in _cache:
        raw = json.loads(path.read_text(encoding="utf-8"))
        cases = {
            c["case_id"]: Case(c["case_id"], c["title"], tuple(c.get("assigned_lawyers", [])))
            for c in raw["cases"]
        }
        _cache.clear()
        _cache[key] = cases
    return _cache[key]


def get_case(case_id: str, data_dir: Path | None = None) -> Case | None:
    return all_cases(data_dir).get(case_id)


def is_assigned(username: str, case_id: str, data_dir: Path | None = None) -> bool:
    case = get_case(case_id, data_dir)
    return case is not None and username in case.assigned_lawyers
