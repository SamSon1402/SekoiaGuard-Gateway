.PHONY: install dev test lint db up down fmt
install: ; pip install -e ".[dev]"
dev:     ; uvicorn app.main:app --reload --port 8080
test:    ; pytest -q
lint:    ; ruff check app tests && mypy app
db:      ; psql "$$SG_PG_DSN" -f sql/001_audit.sql
up:      ; docker compose up --build
down:    ; docker compose down -v
fmt:     ; ruff format app tests
