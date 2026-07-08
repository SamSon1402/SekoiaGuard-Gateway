from __future__ import annotations

import httpx

from app.providers.base import ProviderResult

_SYSTEM = "Internal Sekoia assistant running on-prem. Input may contain confidential data."


class OnPremProvider:
    """OpenAI-compatible on-prem endpoint (vLLM / TGI) that never leaves the VPC.

    This is where Confidential-classified traffic is routed. The wire format is
    OpenAI-compatible, so the same request shape works against a self-hosted
    Mistral / Llama deployment.
    """

    def __init__(self, base_url: str, api_key: str, *, timeout: float = 60.0) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self._headers = {"Authorization": f"Bearer {api_key}"}

    async def complete(self, prompt: str, *, model: str, max_tokens: int = 1024) -> ProviderResult:
        resp = await self._client.post(
            "/chat/completions",
            headers=self._headers,
            json={
                "model": model,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": _SYSTEM},
                    {"role": "user", "content": prompt},
                ],
            },
        )
        resp.raise_for_status()
        data = resp.json()
        usage = data.get("usage", {})
        return ProviderResult(
            text=data["choices"][0]["message"]["content"],
            model=model,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
        )

    async def aclose(self) -> None:
        await self._client.aclose()
