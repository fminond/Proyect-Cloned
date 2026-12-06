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

        client = anthropic.Anthropic(timeout=120, max_retries=2)
    resp = client.messages.create(
        model=model,
        max_tokens=8000,
        system=system_prompt,
        messages=[{"role": "user", "content": f"<fuentes>\n{block}\n</fuentes>"}],
    )
    stop = getattr(resp, "stop_reason", None)
    if stop == "refusal":
        raise RuntimeError("el modelo rechazó la solicitud")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    if not text:
        raise RuntimeError("respuesta vacía del modelo")
    if stop == "max_tokens":
        text += "\n\n⚠️ Diario incompleto (se alcanzó el límite de tokens de salida)."
    return Summary(text, resp.usage.input_tokens, resp.usage.output_tokens)
