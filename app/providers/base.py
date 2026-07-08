from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class ProviderResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int


class ModelProvider(Protocol):
    """Uniform surface over hosted and on-prem models.

    The gateway only ever sees this interface, so swapping Claude for an on-prem
    model (or adding Bedrock/Vertex) is a config change, not a code change.
    """

    async def complete(self, prompt: str, *, model: str, max_tokens: int = 1024) -> ProviderResult: ...
