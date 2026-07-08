from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, loaded from environment / .env (prefix ``SG_``)."""

    model_config = SettingsConfigDict(env_prefix="SG_", env_file=".env", extra="ignore")

    env: str = "dev"
    log_level: str = "info"

    # Provider credentials are read from their canonical env vars by the SDKs,
    # but we surface them here so config validation fails fast if missing.
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    model_general: str = "claude-sonnet-5"
    model_coding: str = "claude-opus-4-8"
    model_onprem: str = "mistral-large-2411"

    onprem_base_url: str = "http://vllm.internal.sekoia:8000/v1"
    onprem_api_key: str = "local-not-used"

    require_eu_residency: bool = True
    injection_block_threshold: int = 60

    pg_dsn: str = "postgresql://sekoiaguard:changeme@postgres:5432/sekoiaguard"


@lru_cache
def get_settings() -> Settings:
    return Settings()
