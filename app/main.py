"""FastAPI surface. Thin by design — all decisions live in the pipeline modules."""
from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException

from app.audit import AuditStore
from app.config import get_settings
from app.gateway import Gateway
from app.schemas import ChatRequest, ChatResponse

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    audit = await AuditStore.connect(settings.pg_dsn)
    app.state.gateway = Gateway(settings, audit)
    app.state.audit = audit
    log.info("sekoiaguard.started", env=settings.env)
    try:
        yield
    finally:
        await app.state.gateway.aclose()
        await audit.aclose()


app = FastAPI(title="SekoiaGuard", version="0.3.0", lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    gateway: Gateway = app.state.gateway
    try:
        resp = await gateway.process(req)
    except Exception as exc:  # noqa: BLE001 — surface upstream failures as 502, still audited upstream
        log.error("gateway.error", request_id=str(req.request_id), error=str(exc))
        raise HTTPException(status_code=502, detail="upstream model error") from exc

    if resp.action == "block":
        # 200 with an explicit blocked verdict — the client shows the reason to the user.
        log.warning("request.blocked", request_id=str(req.request_id), score=resp.injection_score)
    return resp
