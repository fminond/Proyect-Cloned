from datetime import datetime, timedelta, timezone

from src.clean import build_block, dedupe, normalize_url, within_window
from src.models import Item

NOW = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)


def item(title="t", url="http://a.com/x", source="S", text="txt", published=NOW):
    return Item(source, title, url, text, published)


def test_normalize_url_strips_tracking():
    assert (
        normalize_url("HTTP://Example.com/post/?utm_source=x&id=7&ref=tw#frag")
        == "http://example.com/post?id=7"
    )


def test_within_window_excludes_old_and_undated_feed_items():
    fresh = item("fresh", published=NOW - timedelta(hours=3))
    old = item("old", url="http://a.com/o", published=NOW - timedelta(hours=30))
    undated = item("undated", url="http://a.com/u", published=None)
    mail = item("mail", url="", published=NOW - timedelta(hours=2))
    got = within_window([fresh, old, undated, mail], NOW, 24)
    assert [i.title for i in got] == ["fresh", "mail"]


def test_dedupe_same_article_two_feeds():
    a = item("A", url="http://x.com/p?utm_campaign=1", source="HN")
    b = item("A", url="http://x.com/p/", source="Reddit")
    assert len(dedupe([a, b])) == 1


def test_dedupe_keeps_mail_items_with_same_title_different_sender():
    a = item("Weekly", url="", source="Rundown")
    b = item("Weekly", url="", source="TLDR")
    assert len(dedupe([a, b])) == 2


def test_build_block_respects_max_chars_and_whole_items():
    items = [item(f"T{i}", url=f"http://a.com/{i}", text="x" * 100) for i in range(10)]
    block = build_block(items, max_chars=400, per_item_chars=100)
    assert len(block) <= 400
    assert block.count("[S]") >= 1
    assert block.endswith("x" * 100) or block.rstrip().endswith("x" * 100)
    # nunca un ítem cortado a la mitad: cada "[S]" tiene su URL completa
    for i in range(block.count("[S]")):
        assert f"http://a.com/{i}" in block


def test_build_block_truncates_long_item():
    block = build_block([item(text="y" * 5000)], max_chars=10000, per_item_chars=200)
    assert block.count("y") == 200


def test_build_block_skips_oversized_item_but_keeps_later_ones():
    big = item("BIG", url="http://a.com/big", text="z" * 1000)
    small = item("SMALL", url="http://a.com/small", text="s")
    block = build_block([big, small], max_chars=300, per_item_chars=1000)
    assert "SMALL" in block and "BIG" not in block
