from __future__ import annotations

import email
import imaplib
import sys
from datetime import datetime, timezone
from email import policy
from email.utils import parsedate_to_datetime

from src.models import Item
from src.textutil import html_to_text

IMAP_HOST = "imap.gmail.com"


def _body(msg) -> str:
    plain = msg.get_body(preferencelist=("plain",))
    if plain is not None:
        return plain.get_content().strip()
    html = msg.get_body(preferencelist=("html",))
    return html_to_text(html.get_content()) if html is not None else ""


def fetch_newsletters(
    user: str,
    app_password: str,
    label: str,
    since: datetime,
    imap_factory=imaplib.IMAP4_SSL,
) -> list[Item]:
    imap = imap_factory(IMAP_HOST, timeout=30)
    try:
        imap.login(user, app_password)
        typ, _ = imap.select(f'"{label}"', readonly=True)
        if typ != "OK":
            raise RuntimeError(f"no se pudo abrir la etiqueta de Gmail '{label}'")
        typ, data = imap.search(None, "SINCE", since.strftime("%d-%b-%Y"))
        if typ != "OK":
            raise RuntimeError(f"búsqueda IMAP falló en '{label}'")
        items: list[Item] = []
        for num in data[0].split():
            typ, parts = imap.fetch(num, "(RFC822)")
            if typ != "OK":
                continue
            try:
                msg = email.message_from_bytes(parts[0][1], policy=policy.default)
                when = parsedate_to_datetime(msg["Date"]).astimezone(timezone.utc)
                if when < since:
                    continue
                items.append(
                    Item(
                        source=str(msg["From"] or "newsletter"),
                        title=str(msg["Subject"] or "(sin asunto)"),
                        url="",
                        text=_body(msg),
                        published=when,
                    )
                )
            except Exception as exc:  # un correo roto no tira los demás
                print(f"[correo omitido] {type(exc).__name__}: {exc}", file=sys.stderr)
                continue
        return items
    finally:
        try:
            imap.logout()
        except Exception:
            pass
