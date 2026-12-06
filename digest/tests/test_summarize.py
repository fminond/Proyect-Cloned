from types import SimpleNamespace

import pytest

from src.summarize import Summary, summarize


class FakeClient:
    def __init__(self, text="Diario listo", in_t=1200, out_t=300):
        self.calls = []
        self._resp = SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=in_t, output_tokens=out_t),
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
    assert call["max_tokens"] == 2500


def test_summarize_empty_response_raises():
    with pytest.raises(RuntimeError, match="vacía"):
        summarize("b", "s", "m", client=FakeClient(text="   "))
