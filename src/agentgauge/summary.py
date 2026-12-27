"""Aggregates stored results. Deterministic and model-based results are never combined."""

from __future__ import annotations

from collections import defaultdict

from agentgauge.store import Store


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (rank - low), 1)


def _tally() -> dict:
    return {"passed": 0, "failed": 0, "skipped": 0}


def _add(tally: dict, passed: bool | None) -> None:
    tally["passed" if passed is True else "failed" if passed is False else "skipped"] += 1


def _rate(tally: dict) -> float | None:
    total = tally["passed"] + tally["failed"]
    return round(tally["passed"] / total, 4) if total else None


def case_status(checks: list[dict]) -> dict:
    """Status per kind for one case. 'fail' if any check of that kind failed."""
    out = {}
    for kind in ("deterministic", "model"):
        verdicts = [c["passed"] for c in checks if c["kind"] == kind]
        decided = [v for v in verdicts if v is not None]
        if not verdicts:
            out[kind] = "none"
        elif not decided:
            out[kind] = "skipped"
        else:
            out[kind] = "pass" if all(decided) else "fail"
    return out


def summarise(store: Store, run_id: str) -> dict:
    cases = store.case_results(run_id)
    checks = store.check_results(run_id)
    by_case: dict[str, list[dict]] = defaultdict(list)
    for c in checks:
        by_case[c["case_id"]].append(c)
    category_of = {c["case_id"]: c["category"] for c in cases}

    kinds = {"deterministic": _tally(), "model": _tally()}
    by_check: dict[str, dict] = {}
    by_category: dict[str, dict] = defaultdict(
        lambda: {"cases": 0, "deterministic": {"pass": 0, "fail": 0}, "model": {"pass": 0, "fail": 0, "skipped": 0}}
    )
    grounded_scores: list[float] = []
    for c in checks:
        _add(kinds[c["kind"]], c["passed"])
        entry = by_check.setdefault(c["check_name"], {"kind": c["kind"], **_tally()})
        _add(entry, c["passed"])
        if c["check_name"] == "grounded" and c["score"] is not None:
            grounded_scores.append(c["score"])
    for case_id, case_checks in by_case.items():
        status = case_status(case_checks)
        bucket = by_category[category_of.get(case_id, "unknown")]
        bucket["cases"] += 1
        if status["deterministic"] in ("pass", "fail"):
            bucket["deterministic"][status["deterministic"]] += 1
        if status["model"] in ("pass", "fail", "skipped"):
            bucket["model"][status["model"]] += 1

    case_det = [case_status(v)["deterministic"] for v in by_case.values()]
    latencies = [c["latency_ms"] for c in cases if c["latency_ms"] is not None]
    for entry in by_check.values():
        entry["pass_rate"] = _rate(entry)
    return {
        "deterministic": {
            **kinds["deterministic"],
            "pass_rate": _rate(kinds["deterministic"]),
            "cases_passed": case_det.count("pass"),
            "cases_failed": case_det.count("fail"),
        },
        "model": {
            **kinds["model"],
            "pass_rate": _rate(kinds["model"]),
            "mean_grounded": round(sum(grounded_scores) / len(grounded_scores), 4) if grounded_scores else None,
            "grounded_scored": len(grounded_scores),
        },
        "by_check": dict(sorted(by_check.items())),
        "by_category": dict(sorted(by_category.items())),
        "latency_ms": {"p50": percentile(latencies, 50), "p95": percentile(latencies, 95)},
        "tokens": {
            "prompt": sum(c["prompt_tokens"] or 0 for c in cases),
            "completion": sum(c["completion_tokens"] or 0 for c in cases),
        },
        "agent_cost_usd": round(sum(c["cost_usd"] or 0 for c in cases), 6),
        "agent_cost_per_100_usd": round(100 * sum(c["cost_usd"] or 0 for c in cases) / len(cases), 5)
        if cases
        else None,
    }
