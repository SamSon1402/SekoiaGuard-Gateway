"""The orchestration pipeline: redact -> scan -> decide -> route -> call -> audit."""
from __future__ import annotations

import time

from app.audit import AuditRecord, AuditStore
from app.config import Settings
from app.injection import InjectionScanner
from app.policy import PolicyEngine
from app.redaction import Redactor
from app.router import ModelRouter
from app.schemas import ChatRequest, ChatResponse, EntityCount

# Names that deterministic regex can't catch — sourced from the directory in prod.
_DIRECTORY_NAMES = ["Freddy Milesi", "Marc Dubois"]


class Gateway:
    def __init__(self, settings: Settings, audit: AuditStore) -> None:
        self._redactor = Redactor(denylist_names=_DIRECTORY_NAMES)
        self._scanner = InjectionScanner()
        self._policy = PolicyEngine(
            injection_block_threshold=settings.injection_block_threshold,
            require_eu_residency=settings.require_eu_residency,
        )
        self._router = ModelRouter(settings)
        self._audit = audit

    async def process(self, req: ChatRequest) -> ChatResponse:
        started = time.perf_counter()

        redaction = self._redactor.redact(req.prompt)
        injection = self._scanner.scan(req.prompt)
        decision = self._policy.decide(
            original_prompt=req.prompt,
            redaction=redaction,
            injection=injection,
            prefer_coding_model=req.prefer_coding_model,
        )

        entities = [EntityCount(type=t, count=c) for t, c in redaction.counts_by_type().items()]

        completion: str | None = None
        model: str | None = None
        in_tok = out_tok = None
        cost = 0.0

        if decision.action != "block":
            route = self._router.resolve(decision.tier)
            model = route.model
            result = await route.provider.complete(redaction.text, model=route.model)
            completion = result.text
            in_tok, out_tok = result.input_tokens, result.output_tokens
            cost = ModelRouter.price(route.model, in_tok, out_tok)

        latency_ms = int((time.perf_counter() - started) * 1000)

        await self._audit.write(
            AuditRecord(
                request_id=str(req.request_id),
                actor=req.actor,
                team=req.team,
                classification=decision.classification,
                action=decision.action,
                tier=decision.tier,
                model=model,
                redactions=redaction.count,
                injection_score=injection.score,
                entities=[{"type": e.type, "count": e.count} for e in entities],
                redacted_prompt=redaction.text,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cost_eur=cost,
                latency_ms=latency_ms,
                reasons=decision.reasons,
            )
        )

        return ChatResponse(
            request_id=req.request_id,
            action=decision.action,
            classification=decision.classification,
            tier=decision.tier,
            model=model,
            completion=completion,
            redactions=redaction.count,
            injection_score=injection.score,
            entities=entities,
            reasons=decision.reasons,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_eur=cost,
            latency_ms=latency_ms,
        )

    async def aclose(self) -> None:
        await self._router.aclose()
