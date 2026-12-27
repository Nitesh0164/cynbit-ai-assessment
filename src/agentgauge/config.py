"""Application settings, read from the environment and an optional .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

MOCK_MODEL = "mock-small"
MOCK_EXPENSIVE_MODEL = "mock-large"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # SecretStr masks the value in repr() and logs. Only providers call get_secret_value().
    openai_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    openai_model: str = ""
    judge_model: str = ""
    expensive_model: str = ""
    compare_models: str = ""  # comma-separated agent models for the model comparison experiment
    root: Path = ROOT

    budget_usd: float = 2.00
    demo_mode: bool = False
    force_mock: bool = False

    max_output_tokens: int = 500
    request_timeout_s: float = 60.0
    concurrency: int = 4

    db_path: Path = ROOT / "data" / "agentgauge.db"
    cases_dir: Path = ROOT / "cases"
    kb_path: Path = ROOT / "kb" / "knowledge_base.yaml"
    schemas_dir: Path = ROOT / "schemas"
    prices_path: Path = ROOT / "config" / "prices.yaml"
    results_dir: Path = ROOT / "results"
    frontend_dist: Path = ROOT / "frontend" / "dist"

    @property
    def key_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key.get_secret_value().strip())

    @property
    def live(self) -> bool:
        """Live mode needs a key and a model, and is disabled in demo mode."""
        return self.key_configured and bool(self.openai_model) and not self.demo_mode and not self.force_mock

    @property
    def mode(self) -> str:
        return "live" if self.live else "mock"

    @property
    def agent_model(self) -> str:
        return self.openai_model if self.live else MOCK_MODEL

    @property
    def default_judge_model(self) -> str:
        if not self.live:
            return MOCK_MODEL
        return self.judge_model or self.openai_model

    @property
    def default_expensive_model(self) -> str:
        if not self.live:
            return MOCK_EXPENSIVE_MODEL
        return self.expensive_model or self.openai_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
