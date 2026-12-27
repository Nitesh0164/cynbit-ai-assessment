"""Regression tests for defects found by an independent code review on 27 December 2026."""

import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentgauge.api.app import create_app
from agentgauge.budget import BudgetExceeded, BudgetGuard, Price, PriceTable, UnknownModelPrice, estimate_prompt_tokens
from agentgauge.cases import PackError, load_pack
from agentgauge.experiments import calibration_samples, load_ragtruth
from agentgauge.metrics import cluster_bootstrap_ci, paired_difference_ci
from agentgauge.providers.base import LLMResult
from agentgauge.providers.openai_provider import _short
from agentgauge.store import Store
from agentgauge.textutil import find_citations, is_abstention, split_sentences, strip_citations

ROOT = Path(__file__).resolve().parents[1]
MESSAGES = [{"role": "user", "content": "hello " * 50}]


def test_spend_is_visible_before_the_reservation_is_released():
    """While one call is being recorded, a second call must still see its cost."""
    store = Store(":memory:")
    entered, release = threading.Event(), threading.Event()
    real_add = store.add_usage

    def slow_add(row):
        entered.set()
        release.wait(2)
        real_add(row)

    store.add_usage = slow_add

    class Live:
        name, simulated = "fake-live", False

        def complete(self, model, messages, max_output_tokens, json_schema=None):
            return LLMResult("ok", 1_000_000, 0, model)  # exactly $2.00 at $2 per million

    guard = BudgetGuard(Live(), PriceTable({"m": Price(2.0, 0.0)}), store, budget_usd=2.5)
    guard.worst_case = lambda *a, **k: 2.0
    first = threading.Thread(target=lambda: guard.call("agent", "m", MESSAGES, 10))
    first.start()
    assert entered.wait(2)
    outcome = []

    def second():
        try:
            guard.call("agent", "m", MESSAGES, 10)
            outcome.append("admitted")
        except BudgetExceeded:
            outcome.append("refused")

    other = threading.Thread(target=second)
    other.start()
    other.join(0.3)  # it must be waiting on the lock, or already refused
    release.set()
    first.join(2)
    other.join(2)
    assert outcome == ["refused"]
    assert store.spent() == pytest.approx(2.0)


def test_only_dated_snapshots_inherit_a_price():
    prices = PriceTable({"gpt-x-mini": Price(1.0, 2.0)})
    assert prices.get("gpt-x-mini-2026-05-01") == Price(1.0, 2.0)
    for other in ("gpt-x-mini-search-preview", "gpt-x-mini-pro", "gpt-x-mini-2026"):
        with pytest.raises(UnknownModelPrice):
            prices.get(other)


def test_token_estimate_covers_schema_and_non_ascii_text():
    plain = estimate_prompt_tokens([{"role": "user", "content": "a" * 100}])
    assert estimate_prompt_tokens([{"role": "user", "content": "a" * 100}], {"type": "object"}) > plain
    assert estimate_prompt_tokens([{"role": "user", "content": "भ" * 100}]) >= 200


def test_error_text_never_carries_a_key_fragment():
    text = _short(Exception("Incorrect API key provided: sk-proj-********************abcd. Find your key at ..."))
    assert "sk-" not in text and "abcd" not in text


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("I don't have that information in the knowledge base.", True),
        ("I don\u2019t have that information in the knowledge base.", True),
        ("The passages do not mention a refund policy.", True),
        ("I don't have the exact stipend, but interns typically receive ₹15,000 every month.", False),
        ("Refunds are not available after the first week [kb-007].", False),
        ("The fee is ₹3,999 [kb-012].", False),
    ],
)
def test_only_a_whole_answer_refusal_counts_as_abstention(answer, expected):
    assert is_abstention(answer) is expected


def test_grouped_citations_are_found_and_stripped():
    text = "A [kb-001, kb-004]. B [ KB-003 ]. C [kb-001; kb-009]. D [1]."
    assert find_citations(text) == ["kb-001", "kb-004", "kb-003", "kb-009"]
    assert "kb-" not in strip_citations(text).lower() and "[1]" in strip_citations(text)


def test_abbreviations_do_not_end_a_sentence():
    assert split_sentences("The fee is Rs. 5000 per month. It needs 1.5 to 2 hours.") == [
        "The fee is Rs. 5000 per month.",
        "It needs 1.5 to 2 hours.",
    ]


@pytest.mark.parametrize("bad", ['patterns: "refund policy"', 'patterns: ["C++("]', "patterns: []"])
def test_bad_patterns_are_rejected_when_the_pack_loads(tmp_path, bad):
    (tmp_path / "a.yaml").write_text(
        f"- id: x\n  category: answerable\n  input: hi\n  checks:\n    - {{type: required_content, {bad}}}\n"
    )
    with pytest.raises(PackError):
        load_pack(tmp_path)


def test_unknown_fault_is_refused_before_a_run_row_exists(svc):
    with pytest.raises(ValueError, match="Unknown fault"):
        svc.run_config(faults=["typo"])
    assert svc.store.list_runs() == []


def test_unexpected_error_marks_the_run_failed(svc, monkeypatch):
    pack = svc.pack()
    monkeypatch.setattr(svc.store, "save_case", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")))
    with pytest.raises(RuntimeError):
        svc.runner.run(svc.run_config(judge="none"), pack.cases[:2], pack.hash)
    run = svc.store.list_runs()[0]
    assert run["status"] == "failed" and "disk full" in run["error"] and run["finished_at"]


def test_static_route_never_looks_up_unsafe_paths(svc, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "favicon.txt").write_text("icon")
    (tmp_path / "secret.txt").write_text("secret")
    svc.settings = svc.settings.model_copy(update={"frontend_dist": dist})
    client = TestClient(create_app(svc))
    assert client.get("/favicon.txt").text == "icon"
    for path in (
        "/%5C%5Cattacker.example%5Cshare%5Cx",
        "/..%2Fsecret.txt",
        "/C:%2FWindows%2Fwin.ini",
        "/a//b",
        "/runs/abc",
    ):
        response = client.get(path)
        assert response.status_code == 200 and response.text == "<html>app</html>", path


def test_foreign_host_header_is_refused(svc):
    client = TestClient(create_app(svc))
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/health", headers={"Host": "127.0.0.1:8000"}).status_code == 200


def test_clustered_intervals_and_paired_difference():
    labels = [1, 0, 1, 0] * 20
    good = labels[:]
    poor = [1] * 80
    groups = [str(i // 4) for i in range(80)]
    low, high = cluster_bootstrap_ci(labels, poor, groups, "precision")
    assert low <= 0.5 <= high
    diff = paired_difference_ci(labels, good, poor, groups)
    assert diff["difference"] > 0 and diff["interval_excludes_zero"] is True
    assert paired_difference_ci(labels, poor, poor, groups)["interval_excludes_zero"] is False


def test_calibration_held_out_set_excludes_round_one_and_tuning_questions():
    folder = ROOT / "data" / "raw" / "ragtruth"
    if not (folder / "response.jsonl").exists():
        pytest.skip("RAGTruth is not downloaded")
    import json
    import random

    data = load_ragtruth(folder)
    tune, held_out, round1_ids = calibration_samples(data)
    # Round 1 as it actually ran: one generator, tuning sample first, then the held-out sample.
    rng = random.Random(7)
    rng.sample(data["train"], 100)
    actual_round1 = {i["id"] for i in rng.sample(data["test"], 300)}
    assert round1_ids == actual_round1
    recorded = json.loads((ROOT / "results" / "calibration_round1.json").read_text(encoding="utf-8"))
    for group in recorded["failure_cases"].values():
        assert {e["ragtruth_id"] for e in group} <= round1_ids
    assert not {i["id"] for i in held_out} & round1_ids
    assert not {i["source_id"] for i in held_out} & {i["source_id"] for i in tune}
