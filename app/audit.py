"""Append-only audit writer. Stores the redacted-prompt hash, never the raw prompt."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

import asyncpg

from app.schemas import Action, Classification, Tier


@dataclass
class AuditRecord:
    request_id: str
    actor: str
    team: str | None
    classification: Classification
    action: Action
    tier: Tier
    model: str | None
    redactions: int
    injection_score: int
    entities: list[dict[str, int | str]]
    redacted_prompt: str
    input_tokens: int | None
    output_tokens: int | None
    cost_eur: float
    latency_ms: int | None
    reasons: list[str]

    @property
    def prompt_sha256(self) -> str:
        return hashlib.sha256(self.redacted_prompt.encode()).hexdigest()


_INSERT = """
INSERT INTO audit_log (
    request_id, actor, team, classification, action, tier, model,
    redactions, injection_score, entities, prompt_sha256,
    input_tokens, output_tokens, cost_eur, latency_ms, reasons
) VALUES (
    $1,$2,$3,$4,$5,$6,$7,$8,$9,$10::jsonb,$11,$12,$13,$14,$15,$16::jsonb
)
"""


class AuditStore:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    @classmethod
    async def connect(cls, dsn: str) -> "AuditStore":
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=8)
        return cls(pool)

    async def write(self, rec: AuditRecord) -> None:
        await self._pool.execute(
            _INSERT,
            rec.request_id, rec.actor, rec.team, rec.classification, rec.action,
            rec.tier, rec.model, rec.redactions, rec.injection_score,
            json.dumps(rec.entities), rec.prompt_sha256,
            rec.input_tokens, rec.output_tokens, rec.cost_eur, rec.latency_ms,
            json.dumps(rec.reasons),
        )

    async def aclose(self) -> None:
        await self._pool.close()
