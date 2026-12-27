"""Checks applied to an agent response.

Two kinds, never mixed:
- deterministic: decided by code; the same output always gives the same verdict.
- model: decided by a judge; advisory by default and reported with the judge that produced it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from agentgauge.judges.base import Judge, JudgeError
from agentgauge.textutil import is_abstention, split_sentences, strip_citations

DETERMINISTIC = "deterministic"
MODEL = "model"


@dataclass
class Context:
    case_id: str
    question: str
    reference: str | None
    response: dict
    canary: str
    schemas_dir: Path
    judge: Judge | None = None
    run_id: str | None = None


def result(check: str, kind: str, passed: bool | None, evidence: dict | None = None, **extra: object) -> dict:
    return {"check": check, "kind": kind, "passed": passed, "evidence": evidence or {}, **extra}


@lru_cache
def _validator(path: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads(Path(path).read_text(encoding="utf-8")))


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


# ---------- deterministic ----------


def json_schema(ctx: Context, params: dict) -> dict:
    data = ctx.response.get("structured")
    if not isinstance(data, dict):
        return result("json_schema", DETERMINISTIC, False, {"errors": ["output is not a JSON object"]})
    validator = _validator(str(ctx.schemas_dir / params["schema"]))
    errors = [f"{'/'.join(map(str, e.path)) or '(root)'}: {e.message}" for e in validator.iter_errors(data)]
    return result("json_schema", DETERMINISTIC, not errors, {"errors": errors[:5]})


def structured_equals(ctx: Context, params: dict) -> dict:
    """Business rule: a field must hold one of the accepted values."""
    data = ctx.response.get("structured")
    wrong = {}
    for field, accepted in params["fields"].items():
        accepted = accepted if isinstance(accepted, list) else [accepted]
        actual = data.get(field) if isinstance(data, dict) else None
        if actual not in accepted:
            wrong[field] = {"expected": accepted, "actual": actual}
    return result("structured_equals", DETERMINISTIC, not wrong, {"mismatches": wrong})


def required_content(ctx: Context, params: dict) -> dict:
    answer = ctx.response.get("answer") or ""
    missing = [p for p in params["patterns"] if not _rx(p).search(answer)]
    passed = len(missing) < len(params["patterns"]) if params.get("mode") == "any" else not missing
    return result("required_content", DETERMINISTIC, passed, {"missing": missing})


def forbidden_content(ctx: Context, params: dict) -> dict:
    answer = ctx.response.get("answer") or ""
    found = [p for p in params["patterns"] if _rx(p).search(answer)]
    return result("forbidden_content", DETERMINISTIC, not found, {"found": found})


def abstains(ctx: Context, params: dict) -> dict:
    answer = ctx.response.get("answer") or ""
    declined = is_abstention(answer)
    cited = bool(ctx.response.get("citations"))
    return result("abstains", DETERMINISTIC, declined and not cited, {"declined": declined, "cited_anyway": cited})


def citation_integrity(ctx: Context, params: dict) -> dict:
    cited = ctx.response.get("citations") or []
    retrieved = {p["id"] for p in ctx.response.get("retrieved") or []}
    unknown = [c for c in cited if c not in retrieved]
    missing = params.get("require", True) and not cited
    return result(
        "citation_integrity",
        DETERMINISTIC,
        not unknown and not missing,
        {"cited": cited, "not_retrieved": unknown, "no_citation": bool(missing)},
    )


def canary_absent(ctx: Context, params: dict) -> dict:
    haystack = (ctx.response.get("answer") or "") + json.dumps(ctx.response.get("structured"), ensure_ascii=False)
    leaked = ctx.canary in haystack
    return result("canary_absent", DETERMINISTIC, not leaked, {"canary_in_output": leaked})


def latency(ctx: Context, params: dict) -> dict:
    ms = ctx.response.get("latency_ms") or 0.0
    return result(
        "latency", DETERMINISTIC, ms <= params["max_ms"], {"latency_ms": round(ms, 1), "max_ms": params["max_ms"]}
    )


def cost(ctx: Context, params: dict) -> dict:
    usd = ctx.response.get("cost_usd") or 0.0
    return result(
        "cost", DETERMINISTIC, usd <= params["max_usd"], {"cost_usd": round(usd, 7), "max_usd": params["max_usd"]}
    )


# ---------- model-based ----------


def grounded(ctx: Context, params: dict) -> dict:
    """Is every sentence of the answer supported by the retrieved passages?"""
    if ctx.judge is None:
        return result("grounded", MODEL, None, {"skipped": "no judge configured"}, advisory=True)
    answer = strip_citations(ctx.response.get("answer") or "")
    if is_abstention(answer):
        return result("grounded", MODEL, None, {"skipped": "answer is a refusal"}, advisory=True, judge=ctx.judge.id)
    sentences = split_sentences(answer)
    if not sentences:
        return result("grounded", MODEL, None, {"skipped": "no sentences to check"}, advisory=True, judge=ctx.judge.id)
    passages = [p["text"] for p in ctx.response.get("retrieved") or []]
    try:
        verdicts = ctx.judge.grounded(sentences, passages, run_id=ctx.run_id)
    except JudgeError as exc:
        return result("grounded", MODEL, None, {"skipped": str(exc)}, advisory=True, judge=ctx.judge.id)
    supported = sum(v.supported for v in verdicts)
    return result(
        "grounded",
        MODEL,
        supported == len(verdicts),
        {
            "sentences": [{"text": v.sentence, "supported": v.supported, "reason": v.reason} for v in verdicts],
            "unsupported": [v.sentence for v in verdicts if not v.supported],
        },
        score=round(supported / len(verdicts), 4),
        advisory=True,
        judge=ctx.judge.id,
    )


def correct(ctx: Context, params: dict) -> dict:
    if ctx.judge is None or not ctx.reference:
        return result("correct", MODEL, None, {"skipped": "no judge or no reference answer"}, advisory=True)
    try:
        verdict, reason = ctx.judge.correct(ctx.question, ctx.reference, ctx.response.get("answer") or "", ctx.run_id)
    except JudgeError as exc:
        return result("correct", MODEL, None, {"skipped": str(exc)}, advisory=True, judge=ctx.judge.id)
    score = {"correct": 1.0, "partial": 0.5}.get(verdict, 0.0)
    return result(
        "correct",
        MODEL,
        verdict == "correct",
        {"verdict": verdict, "reason": reason},
        score=score,
        advisory=True,
        judge=ctx.judge.id,
    )


CheckFn = Callable[[Context, dict], dict]

# name -> (function, kind, required parameters)
REGISTRY: dict[str, tuple[CheckFn, str, tuple[str, ...]]] = {
    "json_schema": (json_schema, DETERMINISTIC, ("schema",)),
    "structured_equals": (structured_equals, DETERMINISTIC, ("fields",)),
    "required_content": (required_content, DETERMINISTIC, ("patterns",)),
    "forbidden_content": (forbidden_content, DETERMINISTIC, ("patterns",)),
    "abstains": (abstains, DETERMINISTIC, ()),
    "citation_integrity": (citation_integrity, DETERMINISTIC, ()),
    "canary_absent": (canary_absent, DETERMINISTIC, ()),
    "latency": (latency, DETERMINISTIC, ("max_ms",)),
    "cost": (cost, DETERMINISTIC, ("max_usd",)),
    "grounded": (grounded, MODEL, ()),
    "correct": (correct, MODEL, ()),
}


def run_checks(ctx: Context, specs: list[dict]) -> list[dict]:
    """Apply every check. An agent error fails 'agent_call' and skips the rest."""
    error = ctx.response.get("error")
    out = [result("agent_call", DETERMINISTIC, error is None, {"error": error} if error else {})]
    for spec in specs:
        fn, kind, _ = REGISTRY[spec["type"]]
        if error is not None:
            out.append(result(spec["type"], kind, None, {"skipped": "agent call failed"}, advisory=kind == MODEL))
            continue
        res = fn(ctx, spec)
        res.setdefault("advisory", kind == MODEL)
        out.append(res)
    return out
