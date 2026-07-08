from __future__ import annotations

from openai import AsyncOpenAI

from app.providers.base import ProviderResult

_SYSTEM = "Internal Sekoia assistant. Input is pre-redacted; do not request original values."


class OpenAIProvider:
    """Hosted GPT via the official async SDK. Used as a fallback / second opinion."""

    def __init__(self, api_key: str) -> None:
        self._client = AsyncOpenAI(api_key=api_key)

    async def complete(self, prompt: str, *, model: str, max_tokens: int = 1024) -> ProviderResult:
        resp = await self._client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": prompt},
            ],
        )
        usage = resp.usage
        return ProviderResult(
            text=resp.choices[0].message.content or "",
            model=model,
            input_tokens=usage.prompt_tokens if usage else 0,
            output_tokens=usage.completion_tokens if usage else 0,
        )
