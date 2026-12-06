from __future__ import annotations

import re
from datetime import datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from src.models import Item

_TRACKING = ("utm_",)
_TRACKING_EXACT = {"ref", "fbclid", "gclid"}


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.startswith(_TRACKING) and k not in _TRACKING_EXACT
    ]
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def within_window(items: list[Item], now: datetime, hours: int) -> list[Item]:
    cutoff = now - timedelta(hours=hours)
    out = []
    for i in items:
        if i.url == "":  # newsletter: ya filtrado por fecha al leer el correo
            out.append(i)
        elif i.published is not None and i.published >= cutoff:
            out.append(i)
    return out


def _title_key(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip().lower()


def dedupe(items: list[Item]) -> list[Item]:
    seen: set[tuple[str, str]] = set()
    out = []
    for i in items:
        key = ("url", normalize_url(i.url)) if i.url else ("mail", i.source + "|" + _title_key(i.title))
        if key in seen:
            continue
        seen.add(key)
        out.append(i)
    return out


def _format(i: Item, per_item_chars: int) -> str:
    head = f"[{i.source}] {i.title}"
    if i.url:
        head += f"\n{i.url}"
    return f"{head}\n{i.text[:per_item_chars]}\n"


def build_block(items: list[Item], max_chars: int = 60000, per_item_chars: int = 1500) -> str:
    chunks: list[str] = []
    total = 0
    for i in items:
        chunk = _format(i, per_item_chars)
        added = len(chunk) + (1 if chunks else 0)  # "\n" entre ítems
        if total + added > max_chars:
            continue
        chunks.append(chunk)
        total += added
    return "\n".join(chunks)
