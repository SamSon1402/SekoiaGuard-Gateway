"""Maps a policy Tier to a concrete provider + model, and prices the call."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.providers.anthropic import AnthropicProvider
from app.providers.base import ModelProvider
from app.providers.onprem import OnPremProvider
from app.schemas import Tier

# Indicative €/1k tokens (input, output). On-prem is amortised infra, treated as ~0.
_PRICING: dict[str, tuple[float, float]] = {
    "claude-sonnet-5": (0.003, 0.015),
    "claude-opus-4-8": (0.015, 0.075),
    "mistral-large-2411": (0.0, 0.0),
}


@dataclass
class Route:
    provider: ModelProvider
    model: str
    tier: Tier


class ModelRouter:
    def __init__(self, settings: Settings) -> None:
        self._s = settings
        self._anthropic = AnthropicProvider(settings.anthropic_api_key)
        self._onprem = OnPremProvider(settings.onprem_base_url, settings.onprem_api_key)

    def resolve(self, tier: Tier) -> Route:
        if tier == "onprem":
            return Route(self._onprem, self._s.model_onprem, tier)
        if tier == "coding":
            return Route(self._anthropic, self._s.model_coding, tier)
        return Route(self._anthropic, self._s.model_general, tier)

    @staticmethod
    def price(model: str, input_tokens: int, output_tokens: int) -> float:
        pin, pout = _PRICING.get(model, (0.0, 0.0))
        return round(input_tokens / 1000 * pin + output_tokens / 1000 * pout, 5)

    async def aclose(self) -> None:
        await self._onprem.aclose()
