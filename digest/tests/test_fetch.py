from datetime import timezone
from pathlib import Path

import pytest

from src.fetch import fetch_all, fetch_source
from src.models import Source

XML = (Path(__file__).parent / "fixtures" / "sample.xml").read_bytes()


class Resp:
    def __init__(self, status=200, content=XML):
        self.status_code = status
        self.content = content


def ok_get(url, **kw):
    return Resp()


def test_fetch_source_parses_entries():
    items = fetch_source(Source("S", "http://s/rss"), get=ok_get)
    assert [i.title for i in items] == ["Uno", "Dos", "Tres sin fecha"]
    first = items[0]
    assert first.source == "S"
    assert first.url == "http://x.com/1"
    assert first.text == "Hola mundo"
    assert first.published.tzinfo == timezone.utc
    assert first.published.day == 6
    assert items[2].published is None


def test_fetch_source_respects_max_items():
    items = fetch_source(Source("S", "http://s/rss", max_items=2), get=ok_get)
    assert len(items) == 2


def test_fetch_source_sends_user_agent():
    seen = {}

    def get(url, **kw):
        seen.update(kw)
        return Resp()

    fetch_source(Source("S", "http://s/rss"), get=get)
    ua = seen["headers"]["User-Agent"]
    assert "python-requests" not in ua.lower() and ua


def test_fetch_source_raises_on_http_error():
    with pytest.raises(RuntimeError, match="403"):
        fetch_source(Source("S", "http://s/rss"), get=lambda u, **k: Resp(403, b""))


def test_fetch_all_isolates_failures():
    def get(url, **kw):
        return Resp(403, b"") if "bad" in url else Resp()

    items, failed = fetch_all(
        [Source("good", "http://good/rss"), Source("bad", "http://bad/rss")], get=get
    )
    assert failed == ["bad"]
    assert len(items) == 3 and {i.source for i in items} == {"good"}


def test_fetch_all_treats_unparseable_feed_as_failed():
    items, failed = fetch_all(
        [Source("junk", "http://j/rss")], get=lambda u, **k: Resp(200, b"<html>no feed</html>")
    )
    assert items == [] and failed == ["junk"]


def test_fetch_all_logs_failure_detail(capsys):
    fetch_all([Source("bad", "http://bad/rss")], get=lambda u, **k: Resp(403, b""))
    err = capsys.readouterr().err
    assert "bad" in err and "403" in err
