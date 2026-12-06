from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import format_datetime

import pytest

from src.mail import fetch_newsletters

SINCE = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)


def make_msg(subject, when, plain=None, html=None, sender="Rundown <news@rundown.ai>"):
    m = EmailMessage()
    m["Subject"] = subject
    m["From"] = sender
    m["Date"] = format_datetime(when)
    if plain is not None:
        m.set_content(plain)
        if html is not None:
            m.add_alternative(html, subtype="html")
    else:
        m.set_content(html, subtype="html")
    return m.as_bytes()


class FakeIMAP:
    def __init__(self, messages, label_exists=True):
        self.messages = messages
        self.label_exists = label_exists
        self.select_args = None
        self.logged_in = None

    def login(self, user, pw):
        self.logged_in = (user, pw)

    def select(self, mailbox, readonly=False):
        self.select_args = (mailbox, readonly)
        return ("OK", [b"1"]) if self.label_exists else ("NO", [b"no such label"])

    def search(self, charset, *criteria):
        ids = b" ".join(str(i + 1).encode() for i in range(len(self.messages)))
        return ("OK", [ids])

    def fetch(self, num, parts):
        return ("OK", [(b"1 (RFC822 {n})", self.messages[int(num) - 1]), b")"])

    def logout(self):
        return ("BYE", [])


def run(messages, **kw):
    fake = FakeIMAP(messages, **kw)
    items = fetch_newsletters("u@g.com", "pw", "IA-Digest", SINCE, imap_factory=lambda host, **kw: fake)
    return fake, items


def test_fetch_newsletters_reads_label_readonly():
    now = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)
    fake, items = run([make_msg("Hola", now, plain="cuerpo")])
    assert fake.select_args[1] is True
    assert "IA-Digest" in fake.select_args[0]
    assert fake.logged_in == ("u@g.com", "pw")
    assert len(items) == 1
    it = items[0]
    assert it.title == "Hola" and it.url == "" and it.text == "cuerpo"
    assert "news@rundown.ai" in it.source
    assert it.published == now


def test_prefers_plain_text_part():
    now = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)
    _, items = run([make_msg("S", now, plain="texto plano", html="<p>html</p>")])
    assert items[0].text == "texto plano"


def test_html_only_message_is_cleaned():
    now = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)
    html = "<script>x()</script><p>Noticia <b>clave</b></p><img src='http://t/p.gif'>"
    _, items = run([make_msg("S", now, html=html)])
    assert items[0].text == "Noticia clave"


def test_filters_by_since():
    old = datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc)
    new = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)
    _, items = run([make_msg("viejo", old, plain="a"), make_msg("nuevo", new, plain="b")])
    assert [i.title for i in items] == ["nuevo"]


def test_missing_label_raises_clear_error():
    with pytest.raises(RuntimeError, match="IA-Digest"):
        run([], label_exists=False)


def test_one_malformed_message_does_not_drop_the_rest():
    now = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)
    bad = (
        b"From: x@y.com\r\nSubject: roto\r\nDate: " + format_datetime(now).encode() + b"\r\n"
        b"MIME-Version: 1.0\r\nContent-Type: text/plain; charset=charset-inexistente\r\n"
        b"Content-Transfer-Encoding: 8bit\r\n\r\ncuerpo \xff\xfe"
    )
    good = make_msg("bueno", now, plain="ok")
    _, items = run([bad, good])
    assert [i.title for i in items][-1] == "bueno"


def test_imap_connection_uses_timeout():
    seen = {}

    def factory(host, **kw):
        seen.update(kw)
        return FakeIMAP([])

    fetch_newsletters("u", "p", "IA-Digest", SINCE, imap_factory=factory)
    assert seen == {"timeout": 30}
