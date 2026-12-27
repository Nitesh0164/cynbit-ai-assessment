"""Regression detection between two stored runs."""

from __future__ import annotations

from agentgauge.store import Store
from agentgauge.summary import summarise


def compare_runs(store: Store, base_id: str, candidate_id: str) -> dict:
    base_run, cand_run = store.get_run(base_id), store.get_run(candidate_id)
    if base_run is None or cand_run is None:
        raise KeyError("run not found")
    base = {(c["case_id"], c["check_name"]): c for c in store.check_results(base_id)}
    cand = {(c["case_id"], c["check_name"]): c for c in store.check_results(candidate_id)}

    regressions, fixes, unchanged = [], [], 0
    for key in sorted(base.keys() & cand.keys()):
        before, after = base[key], cand[key]
        if before["passed"] is True and after["passed"] is False:
            target = regressions
        elif before["passed"] is False and after["passed"] is True:
            target = fixes
        else:
            unchanged += 1
            continue
        target.append(
            {
                "case_id": key[0],
                "check": key[1],
                "kind": after["kind"],
                "evidence": after["evidence"],
                "judge": after.get("judge"),
            }
        )

    def split(items: list[dict]) -> dict:
        return {
            "deterministic": [i for i in items if i["kind"] == "deterministic"],
            "model": [i for i in items if i["kind"] == "model"],
        }

    by_check: dict[str, int] = {}
    for item in regressions:
        by_check[item["check"]] = by_check.get(item["check"], 0) + 1
    return {
        "base": base_run,
        "candidate": cand_run,
        "pack_mismatch": base_run["pack_hash"] != cand_run["pack_hash"],
        # Model-based verdicts from two different judges are not comparable.
        "judge_mismatch": base_run["judge_model"] != cand_run["judge_model"],
        # A scripted mock run and a real model run measure different things.
        "mode_mismatch": bool(base_run["simulated"]) != bool(cand_run["simulated"]),
        "regressions": split(regressions),
        "fixes": split(fixes),
        "regressions_by_check": dict(sorted(by_check.items())),
        "unchanged": unchanged,
        "only_in_base": len(base.keys() - cand.keys()),
        "only_in_candidate": len(cand.keys() - base.keys()),
        "summary": {"base": summarise(store, base_id), "candidate": summarise(store, candidate_id)},
    }


def has_deterministic_regression(report: dict) -> bool:
    return bool(report["regressions"]["deterministic"])
