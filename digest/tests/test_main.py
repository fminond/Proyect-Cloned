from datetime import datetime, timedelta, timezone

from src.main import Deps, run
from src.models import Item, Source
from src.summarize import Summary

NOW = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)
ENV = {"TELEGRAM_BOT_TOKEN": "TOK", "TELEGRAM_CHAT_ID": "42"}
GMAIL_ENV = {**ENV, "GMAIL_USER": "u@g.com", "GMAIL_APP_PASSWORD": "pw"}


def fresh(title="Noticia", url="http://a.com/1"):
    return Item("S", title, url, "texto", NOW - timedelta(hours=2))


class Rec:
    def __init__(self, items=None, failed=None, summary=None, summarize_exc=None, mail=None, mail_exc=None):
        self.sent, self.summarize_calls = [], []
        self._items = [fresh()] if items is None else items
        self._failed = failed or []
        self._summary = summary or Summary("DIARIO", 100, 50)
        self._summarize_exc = summarize_exc
        self._mail, self._mail_exc = mail or [], mail_exc

    def deps(self, n_sources=2):
        def fetch_all(sources):
            return list(self._items), list(self._failed)

        def fetch_newsletters(user, pw, label, since):
            if self._mail_exc:
                raise self._mail_exc
            return list(self._mail)

        def summarize(block, prompt, model):
            self.summarize_calls.append((block, prompt, model))
            if self._summarize_exc:
                raise self._summarize_exc
            return self._summary

        def send(text, token, chat_id):
            self.sent.append(text)

        return Deps(
            sources=[Source(f"s{i}", f"http://s{i}") for i in range(n_sources)],
            prompt="PROMPT",
            fetch_all=fetch_all,
            fetch_newsletters=fetch_newsletters,
            summarize=summarize,
            send=send,
        )


def test_happy_path_sends_summary_with_footer():
    r = Rec()
    code = run(NOW, 24, False, ENV, r.deps())
    assert code == 0
    assert len(r.sent) == 1
    assert r.sent[0].startswith("DIARIO")
    assert "Tokens: 100/50" in r.sent[0]
    assert "Fuentes caídas" not in r.sent[0]
    block, prompt, model = r.summarize_calls[0]
    assert "Noticia" in block and prompt == "PROMPT" and model == "claude-haiku-5-5"


def test_model_overridable_by_env():
    r = Rec()
    run(NOW, 24, False, {**ENV, "DIGEST_MODEL": "otro-modelo"}, r.deps())
    assert r.summarize_calls[0][2] == "otro-modelo"


def test_no_items_sends_no_news_and_skips_llm():
    r = Rec(items=[])
    code = run(NOW, 24, False, ENV, r.deps())
    assert code == 0
    assert r.summarize_calls == []
    assert "Sin novedades en las últimas 24 h" in r.sent[0]


def test_all_sources_failed_alerts_and_returns_1():
    r = Rec(items=[], failed=["s0", "s1"])
    code = run(NOW, 24, False, ENV, r.deps(n_sources=2))
    assert code == 1
    assert r.summarize_calls == []
    assert "⚠️" in r.sent[0] and "s0" in r.sent[0]


def test_llm_failure_sends_alert_and_returns_1():
    r = Rec(summarize_exc=RuntimeError("boom"))
    code = run(NOW, 24, False, ENV, r.deps())
    assert code == 1
    assert len(r.sent) == 1 and r.sent[0].startswith("⚠️ Diario falló")
    assert "RuntimeError" in r.sent[0]


def test_failed_sources_listed_in_footer():
    r = Rec(failed=["r/ROS"])
    run(NOW, 24, False, ENV, r.deps(n_sources=3))
    assert "Fuentes caídas: r/ROS" in r.sent[0]


def test_imap_failure_does_not_stop_digest():
    r = Rec(mail_exc=RuntimeError("login fail"))
    code = run(NOW, 24, False, GMAIL_ENV, r.deps())
    assert code == 0
    assert "Fuentes caídas: gmail:IA-Digest" in r.sent[0]


def test_newsletters_are_included_when_gmail_configured():
    mail = Item("Rundown", "Edición", "", "contenido mail", NOW - timedelta(hours=1))
    r = Rec(mail=[mail])
    run(NOW, 24, False, GMAIL_ENV, r.deps())
    assert "Edición" in r.summarize_calls[0][0]


def test_gmail_skipped_without_credentials():
    r = Rec(mail_exc=RuntimeError("no debería llamarse"))
    code = run(NOW, 24, False, ENV, r.deps())
    assert code == 0 and "gmail" not in r.sent[0]


def test_dry_run_does_not_send(capsys):
    r = Rec()
    code = run(NOW, 24, True, {}, r.deps())
    assert code == 0 and r.sent == []
    assert "DIARIO" in capsys.readouterr().out


def test_dry_run_in_actions_does_not_print_content(capsys):
    r = Rec()
    code = run(NOW, 24, True, {"GITHUB_ACTIONS": "true"}, r.deps())
    out = capsys.readouterr().out
    assert code == 0 and "DIARIO" not in out and "caracteres" in out


def test_missing_telegram_config_returns_1_without_sending(capsys):
    r = Rec()
    code = run(NOW, 24, False, {}, r.deps())
    assert code == 1 and r.sent == [] and r.summarize_calls == []
    assert "TELEGRAM" in capsys.readouterr().err


def test_llm_failure_detail_goes_to_stderr(capsys):
    r = Rec(summarize_exc=RuntimeError("boom detalle"))
    run(NOW, 24, False, ENV, r.deps())
    assert "boom detalle" in capsys.readouterr().err


def test_imap_failure_detail_goes_to_stderr(capsys):
    r = Rec(mail_exc=RuntimeError("login fail detalle"))
    run(NOW, 24, False, GMAIL_ENV, r.deps())
    assert "login fail detalle" in capsys.readouterr().err


def test_newsletters_come_before_feed_items_in_block():
    mail = Item("Rundown", "EdicionMail", "", "contenido", NOW - timedelta(hours=1))
    r = Rec(mail=[mail])
    run(NOW, 24, False, GMAIL_ENV, r.deps())
    block = r.summarize_calls[0][0]
    assert block.index("EdicionMail") < block.index("Noticia")


def test_empty_env_overrides_fall_back_to_defaults():
    r = Rec(mail=[])
    run(NOW, 24, False, {**GMAIL_ENV, "DIGEST_MODEL": "", "GMAIL_LABEL": ""}, r.deps())
    assert r.summarize_calls[0][2] == "claude-haiku-5-5"
