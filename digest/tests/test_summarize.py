from types import SimpleNamespace

import pytest

from src.summarize import Summary, summarize


class FakeClient:
    def __init__(self, text="Diario listo", in_t=1200, out_t=300, stop="end_turn"):
        self.calls = []
        self._resp = SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=in_t, output_tokens=out_t),
            stop_reason=stop,
        )
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        return self._resp


def test_summarize_returns_text_and_usage():
    out = summarize("bloque", "sistema", "claude-haiku-5-5", client=FakeClient())
    assert out == Summary("Diario listo", 1200, 300)


def test_summarize_wraps_block_in_fuentes_tags():
    c = FakeClient()
    summarize("bloque", "sistema", "claude-haiku-5-5", client=c)
    call = c.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert call["system"] == "sistema"
    assert call["messages"] == [
        {"role": "user", "content": "<fuentes>\nbloque\n</fuentes>"}
    ]
    assert call["max_tokens"] == 8000


def test_summarize_empty_response_raises():
    with pytest.raises(RuntimeError, match="vacía"):
        summarize("b", "s", "m", client=FakeClient(text="   "))


def test_summarize_warns_when_truncated():
    out = summarize("b", "s", "m", client=FakeClient(text="Parcial", stop="max_tokens"))
    assert out.text.startswith("Parcial")
    assert "incompleto" in out.text


def test_summarize_refusal_raises():
    with pytest.raises(RuntimeError, match="rechaz"):
        summarize("b", "s", "m", client=FakeClient(text="no puedo", stop="refusal"))


def test_default_client_has_timeout(monkeypatch):
    import anthropic

    seen = {}

    class Spy:
        def __init__(self, **kw):
            seen.update(kw)
            self.messages = FakeClient().messages

    monkeypatch.setattr(anthropic, "Anthropic", Spy)
    summarize("b", "s", "m")
    assert seen == {"timeout": 120, "max_retries": 2}
