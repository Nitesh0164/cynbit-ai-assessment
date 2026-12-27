"""Builds the application's shared objects from settings."""

from __future__ import annotations

from dataclasses import dataclass

from agentgauge.budget import BudgetGuard, PriceTable
from agentgauge.cases import Pack, load_pack
from agentgauge.config import Settings, get_settings
from agentgauge.providers.base import Provider
from agentgauge.providers.mock_provider import MockProvider
from agentgauge.recorded import FILE_NAME, load_recorded
from agentgauge.runner import RunConfig, Runner
from agentgauge.store import Store
from refagent.retrieve import KnowledgeBase


@dataclass
class Services:
    settings: Settings
    store: Store
    provider: Provider
    guard: BudgetGuard
    kb: KnowledgeBase
    runner: Runner

    def pack(self) -> Pack:
        return load_pack(self.settings.cases_dir)

    def run_config(
        self,
        faults: list[str] | None = None,
        judge: str = "llm",
        agent_model: str | None = None,
        judge_model: str | None = None,
        label: str | None = None,
    ) -> RunConfig:
        s = self.settings
        return RunConfig(
            agent_model=agent_model or s.agent_model,
            expensive_model=s.default_expensive_model,
            judge=judge,
            judge_model=judge_model or s.default_judge_model,
            faults=frozenset(faults or []),
            label=label,
        )


def build_provider(settings: Settings) -> Provider:
    if settings.live:
        from agentgauge.providers.openai_provider import OpenAIProvider

        assert settings.openai_api_key is not None
        return OpenAIProvider(
            settings.openai_api_key.get_secret_value(), settings.openai_base_url, settings.request_timeout_s
        )
    return MockProvider()


def build_services(settings: Settings | None = None, store: Store | None = None) -> Services:
    settings = settings or get_settings()
    store = store or Store(settings.db_path)
    load_recorded(store, settings.results_dir / FILE_NAME)
    provider = build_provider(settings)
    guard = BudgetGuard(provider, PriceTable.load(settings.prices_path), store, settings.budget_usd)
    kb = KnowledgeBase.load(settings.kb_path)
    return Services(settings, store, provider, guard, kb, Runner(settings, store, guard, kb))
