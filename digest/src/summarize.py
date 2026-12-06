from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Summary:
    text: str
    input_tokens: int
    output_tokens: int


def summarize(block: str, system_prompt: str, model: str, client=None) -> Summary:
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    resp = client.messages.create(
        model=model,
        max_tokens=2500,
        system=system_prompt,
        messages=[{"role": "user", "content": f"<fuentes>\n{block}\n</fuentes>"}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    if not text:
        raise RuntimeError("respuesta vacía del modelo")
    return Summary(text, resp.usage.input_tokens, resp.usage.output_tokens)
