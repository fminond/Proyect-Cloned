from __future__ import annotations

from pathlib import Path

import yaml

from src.models import Source


def load_sources(path: Path) -> list[Source]:
    data = yaml.safe_load(Path(path).read_text()) or {}
    out = []
    for entry in data.get("sources", []):
        if not entry.get("url") or not entry.get("name"):
            raise ValueError(f"fuente inválida (falta name/url): {entry!r}")
        out.append(Source(entry["name"], entry["url"], int(entry.get("max_items", 15))))
    return out


def load_prompt(path: Path) -> str:
    return Path(path).read_text().strip()
