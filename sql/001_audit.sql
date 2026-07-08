-- Immutable-by-convention audit trail for every request that crosses the gateway.
-- One row per request. The raw prompt is NEVER stored; only the redacted prompt
-- hash, so the audit log itself cannot become a source of leaked secrets.

CREATE TABLE IF NOT EXISTS audit_log (
    id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id        UUID          NOT NULL UNIQUE,
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT now(),
    actor             TEXT          NOT NULL,          -- employee / service principal
    team              TEXT,
    classification    TEXT          NOT NULL,          -- Public | Internal | Confidential
    action            TEXT          NOT NULL,          -- allow | redact_and_allow | block
    tier              TEXT          NOT NULL,          -- general | coding | onprem | none
    model             TEXT,                            -- null when blocked
    redactions        INT           NOT NULL DEFAULT 0,
    injection_score   INT           NOT NULL DEFAULT 0,
    entities          JSONB         NOT NULL DEFAULT '[]',
    prompt_sha256     CHAR(64)      NOT NULL,
    input_tokens      INT,
    output_tokens     INT,
    cost_eur          NUMERIC(10,5) NOT NULL DEFAULT 0,
    latency_ms        INT,
    reasons           JSONB         NOT NULL DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_audit_actor_time ON audit_log (actor, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_classification ON audit_log (classification);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log (action);

-- Reporting view for the IT & Security dashboard.
CREATE OR REPLACE VIEW audit_daily AS
SELECT date_trunc('day', created_at) AS day,
       count(*)                       AS requests,
       sum(redactions)                AS redactions,
       count(*) FILTER (WHERE action = 'block') AS blocked,
       round(sum(cost_eur), 2)        AS spend_eur
FROM audit_log
GROUP BY 1
ORDER BY 1 DESC;
