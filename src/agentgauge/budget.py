"""Price table, budget guard and usage accounting.

Every model call in the application goes through BudgetGuard.call. There is no other path to a
provider. The guard reserves the worst-case cost of a call before sending it and refuses the call
if that could take total spend past the budget.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import yaml

from agentgauge.providers.base import LLMResult, Message, Provider
from agentgauge.store import Store


class BudgetExceeded(RuntimeError):
    """Raised before a call is sent when it could exceed the budget."""


class UnknownModelPrice(RuntimeError):
    """Raised when a model has no entry in the price table. Unpriced models cannot be called."""


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float

    def cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (prompt_tokens * self.input_per_million + completion_tokens * self.output_per_million) / 1_000_000


class PriceTable:
    def __init__(self, prices: dict[str, Price]) -> None:
        self._prices = prices

    @classmethod
    def load(cls, path: Path) -> PriceTable:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return cls({name: Price(float(p["input"]), float(p["output"])) for name, p in raw.get("models", {}).items()})

    def get(self, model: str) -> Price:
        if model in self._prices:
            return self._prices[model]
        # Dated snapshots such as "name-2026-05-01" share the price of their base model.
        for name, price in self._prices.items():
            if model.startswith(name + "-"):
                return price
        raise UnknownModelPrice(f"No price for model '{model}' in the price table; it cannot be called.")

    def models(self) -> list[str]:
        return sorted(self._prices)


def estimate_prompt_tokens(messages: list[Message]) -> int:
    """Deliberate over-estimate: about 2.5 characters per token plus per-message overhead."""
    chars = sum(len(m["content"]) for m in messages)
    return int(chars / 2.5) + 8 * len(messages) + 16


class BudgetGuard:
    def __init__(self, provider: Provider, prices: PriceTable, store: Store, budget_usd: float) -> None:
        self.provider = provider
        self.prices = prices
        self.store = store
        self.budget_usd = budget_usd
        self._lock = threading.Lock()
        self._reserved = 0.0

    @property
    def spent(self) -> float:
        return self.store.spent()

    @property
    def remaining(self) -> float:
        return max(self.budget_usd - self.spent - self._reserved, 0.0)

    def worst_case(self, model: str, messages: list[Message], max_output_tokens: int) -> float:
        return self.prices.get(model).cost(estimate_prompt_tokens(messages), max_output_tokens)

    def call(
        self,
        purpose: str,
        model: str,
        messages: list[Message],
        max_output_tokens: int,
        json_schema: dict | None = None,
        run_id: str | None = None,
    ) -> tuple[LLMResult, float]:
        """Make one model call. Returns the result and its cost in US dollars."""
        price = self.prices.get(model)
        simulated = self.provider.simulated
        reserve = 0.0 if simulated else self.worst_case(model, messages, max_output_tokens)
        with self._lock:
            if not simulated and self.store.spent() + self._reserved + reserve > self.budget_usd:
                raise BudgetExceeded(
                    f"Refused: this call could cost up to ${reserve:.4f} and ${self.store.spent():.4f} of the "
                    f"${self.budget_usd:.2f} budget is already spent."
                )
            self._reserved += reserve
        try:
            result = self.provider.complete(model, messages, max_output_tokens, json_schema)
        except Exception as exc:
            # A failed call may still have been processed and billed, so charge the worst case,
            # unless the provider says the request was rejected before any processing.
            if not simulated and getattr(exc, "billable", True):
                self._record(
                    purpose, model, estimate_prompt_tokens(messages), max_output_tokens, reserve, False, run_id
                )
            raise
        finally:
            with self._lock:
                self._reserved -= reserve
        cost = price.cost(result.prompt_tokens, result.completion_tokens)
        self._record(purpose, model, result.prompt_tokens, result.completion_tokens, cost, simulated, run_id)
        return result, cost

    def _record(
        self, purpose: str, model: str, prompt: int, completion: int, cost: float, simulated: bool, run_id: str | None
    ) -> None:
        self.store.add_usage(
            {
                "run_id": run_id,
                "purpose": purpose,
                "provider": self.provider.name,
                "model": model,
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "cost_usd": cost,
                "simulated": simulated,
            }
        )

    def status(self) -> dict:
        spent = self.spent
        return {
            "budget_usd": self.budget_usd,
            "spent_usd": round(spent, 6),
            "remaining_usd": round(max(self.budget_usd - spent, 0.0), 6),
            **self.store.usage_summary(),
        }
