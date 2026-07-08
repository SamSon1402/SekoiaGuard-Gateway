#!/usr/bin/env bash
set -euo pipefail
echo "[entrypoint] SekoiaGuard ${SG_ENV:-dev} starting"
exec uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers "${SG_WORKERS:-2}"
