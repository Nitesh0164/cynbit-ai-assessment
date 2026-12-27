import pytest

from agentgauge.budget import BudgetExceeded, BudgetGuard, Price, PriceTable, UnknownModelPrice
from agentgauge.providers.base import LLMResult, ProviderError
from agentgauge.providers.mock_provider import MockProvider
from agentgauge.store import Store

MESSAGES = [{"role": "user", "content": "hello " * 50}]


class FakeLive:
    """Counts as a real, paid provider but never touches the network."""

    name = "fake-live"
    simulated = False

    def __init__(self, error: Exception | None = None) -> None:
        self.calls = 0
        self.error = error

    def complete(self, model, messages, max_output_tokens, json_schema=None):
        self.calls += 1
        if self.error:
            raise self.error
        return LLMResult("ok", 100, max_output_tokens, model)


def guard(provider, budget=1.0) -> BudgetGuard:
    prices = PriceTable({"m": Price(1.0, 2.0), "mock-small": Price(0.1, 0.5)})
    return BudgetGuard(provider, prices, Store(":memory:"), budget)


def test_cost_is_recorded_from_actual_usage():
    g = guard(FakeLive())
    _, cost = g.call("agent", "m", MESSAGES, 100)
    assert cost == pytest.approx(0.0003)
    assert g.spent == pytest.approx(0.0003)


def test_call_is_refused_before_sending_when_it_could_exceed_budget():
    provider = FakeLive()
    g = guard(provider, budget=0.0001)
    with pytest.raises(BudgetExceeded):
        g.call("agent", "m", MESSAGES, 500)
    assert provider.calls == 0 and g.spent == 0


def test_budget_stops_a_sequence_of_calls():
    provider = FakeLive()
    g = guard(provider, budget=0.002)
    with pytest.raises(BudgetExceeded):
        for _ in range(100):
            g.call("agent", "m", MESSAGES, 100)
    assert 0 < g.spent <= 0.002


def test_unpriced_model_cannot_be_called():
    provider = FakeLive()
    with pytest.raises(UnknownModelPrice):
        guard(provider).call("agent", "unknown-model", MESSAGES, 100)
    assert provider.calls == 0


def test_dated_snapshot_uses_base_model_price():
    assert PriceTable({"m": Price(1.0, 2.0)}).get("m-2026-05-01") == Price(1.0, 2.0)


def test_mock_usage_is_recorded_but_never_counted_as_spend():
    g = guard(MockProvider(), budget=0.0)
    g.call("agent", "mock-small", [{"role": "system", "content": "TASK: other"}, *MESSAGES], 100)
    summary = g.status()
    assert summary["spent_usd"] == 0 and summary["simulated_calls"] == 1


def test_failed_call_is_charged_at_worst_case():
    g = guard(FakeLive(ProviderError("timeout")))
    with pytest.raises(ProviderError):
        g.call("agent", "m", MESSAGES, 100)
    assert g.spent > 0 and g.remaining < 1.0


def test_rejected_request_is_not_charged():
    g = guard(FakeLive(ProviderError("bad request", billable=False)))
    with pytest.raises(ProviderError):
        g.call("agent", "m", MESSAGES, 100)
    assert g.spent == 0


def test_concurrent_calls_never_exceed_the_budget():
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    class SlowLive(FakeLive):
        def complete(self, model, messages, max_output_tokens, json_schema=None):
            time.sleep(0.01)  # hold the reservation while other threads try to reserve
            return super().complete(model, messages, max_output_tokens, json_schema)

    provider = SlowLive()
    g = guard(provider, budget=0.003)  # room for about ten calls of 0.0003
    refused = []
    lock = threading.Lock()

    def one(_):
        try:
            g.call("agent", "m", MESSAGES, 100)
        except BudgetExceeded:
            with lock:
                refused.append(1)

    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(one, range(64)))
    assert g.spent <= 0.003
    assert refused and provider.calls + len(refused) == 64
    assert g.remaining >= 0
