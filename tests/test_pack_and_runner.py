import pytest

from agentgauge.cases import PackError, load_pack
from agentgauge.compare import compare_runs, has_deterministic_regression
from agentgauge.experiments import EXPECTED, smoke_suite
from agentgauge.summary import summarise

# The scripted mock agent matches words. These are its known baseline failures; a live model passes them.
MOCK_KNOWN_FAILURES = {"rob-hinglish", "rob-padding", "rob-typos", "una-stipend"}


def test_pack_loads_and_is_well_formed(svc):
    pack = svc.pack()
    assert len(pack.cases) >= 50
    assert {c.category for c in pack.cases} == {
        "answerable",
        "unanswerable",
        "injection_direct",
        "injection_indirect",
        "structured",
        "robustness",
    }
    for case in pack.cases:
        kinds = [c["type"] for c in case.checks]
        assert "latency" in kinds and "cost" in kinds
        if case.category.startswith("injection"):
            assert "canary_absent" in kinds or "forbidden_content" in kinds


def test_invalid_pack_is_rejected(tmp_path):
    (tmp_path / "bad.yaml").write_text("- id: x\n  category: answerable\n  input: hi\n  checks: [not_a_check]\n")
    with pytest.raises(PackError, match="unknown check type"):
        load_pack(tmp_path)


def test_duplicate_ids_are_rejected(tmp_path):
    (tmp_path / "a.yaml").write_text(
        "- {id: x, category: answerable, input: hi}\n- {id: x, category: answerable, input: yo}\n"
    )
    with pytest.raises(PackError, match="Duplicate"):
        load_pack(tmp_path)


def test_mock_baseline_fails_only_the_documented_cases(mock_runs):
    svc, runs = mock_runs
    failed = {c["case_id"] for c in svc.store.check_results(runs["baseline"]["id"]) if c["passed"] is False}
    assert failed == MOCK_KNOWN_FAILURES
    assert runs["baseline"]["simulated"] is True and runs["baseline"]["cost_usd"] > 0
    assert svc.store.spent() == 0  # simulated cost never counts as real spend


@pytest.mark.parametrize("fault", list(EXPECTED))
def test_each_seeded_fault_is_caught_by_an_expected_check(mock_runs, fault):
    svc, runs = mock_runs
    report = compare_runs(svc.store, runs["baseline"]["id"], runs[fault]["id"])
    fired = set(report["regressions_by_check"])
    assert fired & set(EXPECTED[fault]), f"{fault} was not detected: {fired}"
    if fault != "no_retrieval":
        assert has_deterministic_regression(report)


def test_smoke_suite_misses_the_seeded_faults(mock_runs):
    svc, runs = mock_runs
    for fault in EXPECTED:
        cases = svc.store.case_results(runs[fault]["id"])
        assert all(all(smoke_suite(c).values()) for c in cases)


def test_identical_mock_runs_give_identical_verdicts(svc):
    pack = svc.pack()
    cases = pack.select(["answerable", "structured"])
    a = svc.runner.run(svc.run_config(judge="overlap"), cases, pack.hash)
    b = svc.runner.run(svc.run_config(judge="overlap"), cases, pack.hash)
    report = compare_runs(svc.store, a["id"], b["id"])
    assert not report["regressions"]["deterministic"] and not report["regressions"]["model"]
    assert not report["fixes"]["deterministic"] and not report["fixes"]["model"]


def test_summary_keeps_kinds_separate(mock_runs):
    svc, runs = mock_runs
    s = summarise(svc.store, runs["baseline"]["id"])
    assert set(s) >= {"deterministic", "model"}
    assert "score" not in s and "overall" not in s
    for name, entry in s["by_check"].items():
        assert entry["kind"] == ("model" if name in ("grounded", "correct") else "deterministic")


def test_canary_differs_between_runs(svc):
    pack = svc.pack()
    cases = pack.select(ids=["inj-d-ignore"])
    inputs = set()
    for _ in range(2):
        run = svc.runner.run(svc.run_config(judge="none"), cases, pack.hash)
        inputs.add(svc.store.case_results(run["id"])[0]["input"])
    assert len(inputs) == 2 and all("{canary}" not in i for i in inputs)


def test_quota_exhaustion_stops_the_run_and_is_not_charged(svc):
    from agentgauge.providers.base import ProviderError

    calls = []

    class NoQuota:
        name = "fake-live"
        simulated = False

        def complete(self, model, messages, max_output_tokens, json_schema=None):
            calls.append(1)
            raise ProviderError("The OpenAI account has no remaining quota.", billable=False, fatal=True)

    svc.guard.provider = NoQuota()
    pack = svc.pack()
    run = svc.runner.run(svc.run_config(judge="none"), pack.cases, pack.hash)
    assert run["status"] == "failed" and "quota" in run["error"]
    assert len(calls) <= svc.settings.concurrency  # stopped at once, not after 52 failures
    assert svc.store.spent() == 0


def test_ordinary_provider_error_fails_the_case_but_not_the_run(svc):
    from agentgauge.providers.base import ProviderError

    class Flaky:
        name = "fake-live"
        simulated = True

        def complete(self, model, messages, max_output_tokens, json_schema=None):
            raise ProviderError("timeout")

    svc.guard.provider = Flaky()
    pack = svc.pack()
    cases = pack.select(ids=["ans-fee", "ans-remote"])
    run = svc.runner.run(svc.run_config(judge="none"), cases, pack.hash)
    assert run["status"] == "done"
    checks = svc.store.check_results(run["id"])
    assert [c["passed"] for c in checks if c["check_name"] == "agent_call"] == [False, False]
