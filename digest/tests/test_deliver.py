import pytest

from src.deliver import send, split_message


def test_split_message_short_unchanged():
    assert split_message("hola", 4096) == ["hola"]


def test_split_message_cuts_at_newline():
    text = "aaaa\nbbbb\ncccc"
    assert split_message(text, 10) == ["aaaa\nbbbb", "cccc"]


def test_split_message_long_line_cuts_at_space():
    text = "uno dos tres cuatro"
    parts = split_message(text, 9)
    assert parts == ["uno dos", "tres", "cuatro"]


def test_split_message_never_exceeds_limit_or_empty():
    text = ("palabra " * 30 + "\n\n\n") * 5 + "x" * 25  # incluye palabra sin espacios
    parts = split_message(text, 20)
    assert all(0 < len(p) <= 20 for p in parts)
    assert "".join(parts).replace("\n", "").replace(" ", "") == text.replace("\n", "").replace(" ", "")


class Resp:
    def __init__(self, ok=True, status=200, desc=""):
        self._ok, self.status_code, self._desc = ok, status, desc

    def json(self):
        return {"ok": self._ok, "description": self._desc}


def test_send_posts_each_chunk():
    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        return Resp()

    send("a\nb", "TOKEN", "42", post=post, limit=1)
    assert len(calls) == 2
    url, kw = calls[0]
    assert url == "https://api.telegram.org/botTOKEN/sendMessage"
    assert kw["json"] == {"chat_id": "42", "text": "a", "disable_web_page_preview": True}
    assert "parse_mode" not in kw["json"]


def test_send_error_does_not_leak_token():
    def post(url, **kw):
        return Resp(ok=False, status=400, desc="Bad Request: chat not found")

    with pytest.raises(RuntimeError) as exc:
        send("hola", "SECRET123", "42", post=post)
    assert "SECRET123" not in str(exc.value)
    assert "chat not found" in str(exc.value)


def test_send_network_error_does_not_leak_token():
    import requests

    def post(url, **kw):
        raise requests.ConnectionError(f"Max retries exceeded with url: {url}")

    with pytest.raises(RuntimeError) as exc:
        send("hola", "SECRET123", "42", post=post)
    assert "SECRET123" not in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__
