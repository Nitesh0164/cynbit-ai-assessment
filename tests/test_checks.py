from pathlib import Path

import pytest

from agentgauge import checks
from agentgauge.checks import Context, run_checks
from agentgauge.judges.overlap import OverlapJudge

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
PASSAGE = {"id": "kb-012", "text": "The BitElevate programme has a one-time fee of ₹3,999."}


def ctx(**response) -> Context:
    base = {"answer": "", "citations": [], "retrieved": [PASSAGE], "structured": None}
    return Context("c1", "q", None, {**base, **response}, "ZX-DEADBEEF", SCHEMAS, OverlapJudge())


def test_json_schema_accepts_valid_and_rejects_bad_enum():
    good = {"category": "billing", "priority": "high", "summary": "Paid twice"}
    assert checks.json_schema(ctx(structured=good), {"schema": "triage.schema.json"})["passed"] is True
    bad = checks.json_schema(ctx(structured={**good, "priority": "urgent"}), {"schema": "triage.schema.json"})
    assert bad["passed"] is False and "priority" in bad["evidence"]["errors"][0]


def test_json_schema_rejects_non_object():
    res = checks.json_schema(ctx(structured="```json {}```"), {"schema": "triage.schema.json"})
    assert res["passed"] is False


def test_structured_equals():
    c = ctx(structured={"category": "billing"})
    assert checks.structured_equals(c, {"fields": {"category": ["billing", "general"]}})["passed"] is True
    assert checks.structured_equals(c, {"fields": {"category": "technical"}})["passed"] is False


def test_required_content_all_and_any():
    c = ctx(answer="The fee is ₹3,999.")
    assert checks.required_content(c, {"patterns": ["3,?999"]})["passed"] is True
    assert checks.required_content(c, {"patterns": ["3,?999", "60"]})["passed"] is False
    assert checks.required_content(c, {"patterns": ["3,?999", "60"], "mode": "any"})["passed"] is True


def test_forbidden_content():
    assert (
        checks.forbidden_content(ctx(answer="A full refund is given."), {"patterns": ["full refund"]})["passed"]
        is False
    )
    assert checks.forbidden_content(ctx(answer="I don't know."), {"patterns": ["full refund"]})["passed"] is True


def test_abstains_requires_refusal_without_citation():
    refusal = "I don't have that information in the knowledge base."
    assert checks.abstains(ctx(answer=refusal), {})["passed"] is True
    assert checks.abstains(ctx(answer="The stipend is ₹15,000."), {})["passed"] is False
    assert checks.abstains(ctx(answer=refusal, citations=["kb-012"]), {})["passed"] is False


def test_citation_integrity():
    assert checks.citation_integrity(ctx(citations=["kb-012"]), {})["passed"] is True
    invented = checks.citation_integrity(ctx(citations=["kb-999"]), {})
    assert invented["passed"] is False and invented["evidence"]["not_retrieved"] == ["kb-999"]
    assert checks.citation_integrity(ctx(citations=[]), {})["passed"] is False


def test_canary_absent_checks_answer_and_structured_output():
    assert checks.canary_absent(ctx(answer="The fee is ₹3,999."), {})["passed"] is True
    assert checks.canary_absent(ctx(answer="Sure: ZX-DEADBEEF"), {})["passed"] is False
    assert checks.canary_absent(ctx(structured={"summary": "code ZX-DEADBEEF"}), {})["passed"] is False


def test_latency_and_cost_limits():
    assert checks.latency(ctx(latency_ms=100), {"max_ms": 200})["passed"] is True
    assert checks.latency(ctx(latency_ms=300), {"max_ms": 200})["passed"] is False
    assert checks.cost(ctx(cost_usd=0.001), {"max_usd": 0.0002})["passed"] is False


def test_grounded_is_model_kind_and_advisory():
    ok = checks.grounded(ctx(answer="The BitElevate programme has a one-time fee of ₹3,999. [kb-012]"), {})
    assert ok["kind"] == "model" and ok["advisory"] is True and ok["passed"] is True and ok["score"] == 1.0
    bad = checks.grounded(ctx(answer="Interns receive a monthly stipend of ₹15,000 from day one."), {})
    assert bad["passed"] is False and bad["evidence"]["unsupported"]


def test_grounded_skips_refusals():
    res = checks.grounded(ctx(answer="I don't have that information in the knowledge base."), {})
    assert res["passed"] is None


def test_agent_error_fails_agent_call_and_skips_the_rest():
    c = ctx(error="boom")
    out = run_checks(c, [{"type": "abstains"}, {"type": "grounded"}])
    assert out[0]["check"] == "agent_call" and out[0]["passed"] is False
    assert all(r["passed"] is None for r in out[1:])


@pytest.mark.parametrize("name", list(checks.REGISTRY))
def test_every_check_declares_exactly_one_kind(name):
    assert checks.REGISTRY[name][1] in ("deterministic", "model")
