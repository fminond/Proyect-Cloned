import pytest

from src.config import load_prompt, load_sources
from src.models import Source


def test_load_sources_parses_yaml(tmp_path):
    f = tmp_path / "s.yml"
    f.write_text(
        "sources:\n"
        "  - {name: A, url: 'http://a/rss'}\n"
        "  - {name: B, url: 'http://b/rss', max_items: 5}\n"
    )
    assert load_sources(f) == [
        Source("A", "http://a/rss", 15),
        Source("B", "http://b/rss", 5),
    ]


def test_load_sources_rejects_missing_url(tmp_path):
    f = tmp_path / "s.yml"
    f.write_text("sources:\n  - {name: A}\n")
    with pytest.raises(ValueError):
        load_sources(f)


def test_load_prompt_returns_text(tmp_path):
    f = tmp_path / "p.md"
    f.write_text("hola\n")
    assert load_prompt(f) == "hola"
