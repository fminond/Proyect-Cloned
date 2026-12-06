from __future__ import annotations

import requests

TELEGRAM_LIMIT = 4096


def split_message(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    parts: list[str] = []
    rest = text.strip()
    while len(rest) > limit:
        window = rest[: limit + 1]
        cut = window.rfind("\n")
        if cut <= 0:
            cut = window.rfind(" ")
        if cut <= 0:
            cut = limit  # palabra más larga que el límite: corte duro
        chunk = rest[:cut].rstrip()
        if chunk:
            parts.append(chunk)
        rest = rest[cut:].lstrip()
    if rest:
        parts.append(rest)
    return parts


def send(text: str, token: str, chat_id: str, post=requests.post, limit: int = TELEGRAM_LIMIT) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for chunk in split_message(text, limit):
        try:
            resp = post(
                url,
                json={"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True},
                timeout=20,
            )
        except requests.RequestException as exc:
            # el mensaje de requests incluye la URL (y con ella el token): no lo propagamos
            raise RuntimeError(f"Telegram: error de red ({type(exc).__name__})") from None
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram rechazó el mensaje (HTTP {resp.status_code}): {data.get('description')}")
