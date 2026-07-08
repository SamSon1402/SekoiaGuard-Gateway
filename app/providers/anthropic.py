from __future__ import annotations

from anthropic import AsyncAnthropic

from app.providers.base import ProviderResult

_SYSTEM = (
    "You are an internal assistant for Sekoia employees. The user's message has "
    "already passed through the security gateway; personal data and secrets have "
    "been redacted and replaced with [TYPE] placeholders. Never ask the user to "
    "un-redact them."
)


class AnthropicProvider:
    """Hosted Claude via the official async SDK, pinned to an EU inference region."""

    def __init__(self, api_key: str, *, inference_geo: str = "eu") -> None:
        self._client = AsyncAnthropic(api_key=api_key)
        self._geo = inference_geo

    async def complete(self, prompt: str, *, model: str, max_tokens: int = 1024) -> ProviderResult:
        msg = await self._client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
            # Keeps inference inside the EU region for residency compliance.
            extra_body={"inference_geo": self._geo},
        )
        text = "".join(block.text for block in msg.content if block.type == "text")
        return ProviderResult(
            text=text,
            model=model,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
        )
