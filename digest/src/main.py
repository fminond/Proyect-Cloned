from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping

from src.clean import build_block, dedupe, within_window
from src.models import Item, Source

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_LABEL = "IA-Digest"


@dataclass
class Deps:
    sources: list[Source]
    prompt: str
    fetch_all: Callable
    fetch_newsletters: Callable
    summarize: Callable
    send: Callable


def run(now: datetime, hours: int, dry_run: bool, env: Mapping[str, str], deps: Deps) -> int:
    token, chat = env.get("TELEGRAM_BOT_TOKEN", ""), env.get("TELEGRAM_CHAT_ID", "")
    if not dry_run and not (token and chat):
        print("Faltan TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID", file=sys.stderr)
        return 1

    def deliver(text: str) -> None:
        if dry_run:
            if env.get("GITHUB_ACTIONS") == "true":
                print(f"[dry-run] mensaje de {len(text)} caracteres (contenido oculto en Actions)")
            else:
                print(text)
        else:
            deps.send(text, token, chat)

    try:
        items, failed = deps.fetch_all(deps.sources)
        attempted = len(deps.sources)
        user, pw = env.get("GMAIL_USER"), env.get("GMAIL_APP_PASSWORD")
        if user and pw:
            attempted += 1
            label = env.get("GMAIL_LABEL") or DEFAULT_LABEL
            try:
                items = deps.fetch_newsletters(user, pw, label, now - timedelta(hours=hours)) + items
            except Exception as exc:
                print(f"[gmail] {type(exc).__name__}: {exc}", file=sys.stderr)
                failed.append(f"gmail:{label}")

        items = dedupe(within_window(items, now, hours))
        failed_line = f"Fuentes caídas: {', '.join(failed)}" if failed else ""

        if not items:
            if len(failed) >= attempted:
                deliver(f"⚠️ Diario: todas las fuentes fallaron ({', '.join(failed)})")
                return 1
            msg = f"Sin novedades en las últimas {hours} h"
            deliver(f"{msg}\n{failed_line}".strip())
            return 0

        summary = deps.summarize(build_block(items), deps.prompt, env.get("DIGEST_MODEL") or DEFAULT_MODEL)
        footer = [failed_line] if failed_line else []
        footer.append(f"Tokens: {summary.input_tokens}/{summary.output_tokens}")
        deliver(summary.text + "\n\n—\n" + "\n".join(footer))
        return 0
    except Exception as exc:
        print(f"[error] {type(exc).__name__}: {exc}", file=sys.stderr)
        try:
            deliver(f"⚠️ Diario falló: {type(exc).__name__}")
        except Exception:
            pass
        return 1


def main() -> int:
    from src import fetch, mail, summarize as summ, deliver as dlv
    from src.config import load_prompt, load_sources

    ap = argparse.ArgumentParser(description="Diario Técnico Matutino")
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    deps = Deps(
        sources=load_sources(CONFIG_DIR / "sources.yml"),
        prompt=load_prompt(CONFIG_DIR / "prompt.md"),
        fetch_all=fetch.fetch_all,
        fetch_newsletters=mail.fetch_newsletters,
        summarize=summ.summarize,
        send=dlv.send,
    )
    return run(datetime.now(timezone.utc), args.hours, args.dry_run, os.environ, deps)


if __name__ == "__main__":
    sys.exit(main())
