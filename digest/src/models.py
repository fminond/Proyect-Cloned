from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Item:
    source: str
    title: str
    url: str
    text: str
    published: datetime | None


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    max_items: int = 15
