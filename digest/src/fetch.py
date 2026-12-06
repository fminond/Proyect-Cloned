from __future__ import annotations

import calendar
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import feedparser
import requests

from src.models import Item, Source
from src.textutil import html_to_text

USER_AGENT = "diario-tecnico/1.0 (personal feed digest)"


def _published(entry) -> datetime | None:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if not t:
        return None
    return datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc)


def fetch_source(source: Source, get=requests.get, timeout: int = 15) -> list[Item]:
    resp = get(source.url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(f"{source.name}: HTTP {resp.status_code}")
    feed = feedparser.parse(resp.content)
    if not feed.entries:
        raise RuntimeError(f"{source.name}: feed vacío o ilegible")
    items = []
    for e in feed.entries[: source.max_items]:
        summary = e.get("summary") or (e.get("content") or [{}])[0].get("value", "")
        items.append(
            Item(
                source=source.name,
                title=html_to_text(e.get("title", "")),
                url=e.get("link", ""),
                text=html_to_text(summary),
                published=_published(e),
            )
        )
    return items


def fetch_all(sources: list[Source], get=requests.get) -> tuple[list[Item], list[str]]:
    def one(s: Source):
        try:
            return s, fetch_source(s, get=get), None
        except Exception as exc:  # una fuente caída no frena a las demás
            return s, [], exc

    items: list[Item] = []
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for s, got, err in pool.map(one, sources):
            if err is not None:
                print(f"[fuente caída] {s.name}: {type(err).__name__}: {err}", file=sys.stderr)
                failed.append(s.name)
            items.extend(got)
    return items, failed
