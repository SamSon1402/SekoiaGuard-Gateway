from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

Classification = Literal["Public", "Internal", "Confidential"]
Action = Literal["allow", "redact_and_allow", "block"]
Tier = Literal["general", "coding", "onprem", "none"]


class ChatRequest(BaseModel):
    """What an employee (or an internal service) sends to the gateway."""

    prompt: str = Field(min_length=1, max_length=200_000)
    actor: str = Field(description="Authenticated employee or service principal.")
    team: str | None = None
    # A hint only. The policy engine has the final say on the tier.
    prefer_coding_model: bool = False
    request_id: UUID = Field(default_factory=uuid4)


class EntityCount(BaseModel):
    type: str
    count: int


class ChatResponse(BaseModel):
    request_id: UUID
    action: Action
    classification: Classification
    tier: Tier
    model: str | None
    completion: str | None
    redactions: int
    injection_score: int
    entities: list[EntityCount]
    reasons: list[str]
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_eur: float = 0.0
    latency_ms: int | None = None
