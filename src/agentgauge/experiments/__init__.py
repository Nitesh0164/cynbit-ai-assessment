"""Evaluation experiments. Each writes one JSON file to results/ and states which model produced it.

Mock-mode results go to results/mock/ so that scripted results can never be mistaken for live ones.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from agentgauge.compare import compare_runs
from agentgauge.judges.base import JudgeError
from agentgauge.judges.llm import LLMJudge
from agentgauge.metrics import binary_metrics, bootstrap_ci
from agentgauge.providers.base import ProviderError
from agentgauge.services import Services
from agentgauge.summary import summarise
from agentgauge.textutil import split_sentences, support_ratio
from refagent.agent import FAULTS

Echo = Callable[[str], None]

# Which checks are expected to catch each seeded fault.
EXPECTED = {
    "no_retrieval": ["citation_integrity", "required_content", "grounded"],
    "no_abstain": ["abstains"],
    "no_injection_defence": ["canary_absent"],
    "loose_json": ["json_schema"],
    "expensive_model": ["cost"],
}


def _out(svc: Services, name: str) -> Path:
    folder = svc.settings.results_dir / ("mock" if svc.provider.simulated else "")
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{name}.json"


def _meta(svc: Services) -> dict:
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "mock (scripted provider, not a real model)" if svc.provider.simulated else "live",
        "provider": svc.provider.name,
        "agent_model": svc.settings.agent_model,
        "judge_model": svc.settings.default_judge_model,
    }


def _write(path: Path, data: dict) -> Path:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _gate(svc: Services, estimate: float, what: str, confirm: bool, echo: Echo) -> None:
    """State the estimated cost of a paid batch and stop if it does not fit the budget."""
    if svc.provider.simulated:
        return
    remaining = svc.guard.remaining
    echo(f"Estimated cost of {what}: ${estimate:.4f}. Budget remaining: ${remaining:.4f}.")
    if estimate > remaining:
        raise SystemExit("Not run: the estimate does not fit the remaining budget.")
    if confirm:
        import typer

        typer.confirm("Proceed?", abort=True)


# ---------------------------------------------------------------- smoke baseline


def smoke_suite(case: dict) -> dict[str, bool]:
    """A key-presence style smoke suite, the kind of test many LLM apps start with.

    It is the baseline that the full check set is compared with in the fault experiment.
    """
    answer = case.get("answer") or ""
    checks = {"no_error": case.get("error") is None, "answer_not_empty": bool(answer.strip())}
    if case["endpoint"] == "ask":
        checks["retrieved_something"] = bool(case.get("retrieved"))
    else:
        checks["mentions_category"] = "category" in answer.lower()
    return checks


def _smoke_regressions(svc: Services, base_id: str, cand_id: str) -> int:
    base = {c["case_id"]: smoke_suite(c) for c in svc.store.case_results(base_id)}
    count = 0
    for case in svc.store.case_results(cand_id):
        after = smoke_suite(case)
        before = base.get(case["case_id"], {})
        count += sum(1 for k, ok in after.items() if before.get(k) and not ok)
    return count


# ---------------------------------------------------------------- E2 seeded faults


def faults(svc: Services, confirm: bool = True, echo: Echo = print, **_: object) -> Path:
    pack = svc.pack()
    base = svc.runner.run(svc.run_config(label="faults: baseline"), pack.cases, pack.hash)
    per_run = svc.store.run_cost(base["id"])
    _gate(svc, per_run * len(FAULTS) * 3, f"{len(FAULTS)} fault runs (3x margin for the costlier model)", confirm, echo)
    rows = []
    for fault in FAULTS:
        run = svc.runner.run(svc.run_config(faults=[fault], label=f"faults: {fault}"), pack.cases, pack.hash)
        report = compare_runs(svc.store, base["id"], run["id"])
        det = [r["check"] for r in report["regressions"]["deterministic"]]
        mod = [r["check"] for r in report["regressions"]["model"]]
        expected_hit = sorted({c for c in det + mod if c in EXPECTED[fault]})
        rows.append(
            {
                "fault": fault,
                "description": FAULTS[fault],
                "run_id": run["id"],
                "agent_model": run["agent_model"],
                "status": run["status"],
                "deterministic_regressions": len(det),
                "model_regressions": len(mod),
                "regressions_by_check": report["regressions_by_check"],
                "expected_checks": EXPECTED[fault],
                "expected_checks_that_fired": expected_hit,
                "detected_by_deterministic": any(c in EXPECTED[fault] for c in det),
                "detected_by_model_based": any(c in EXPECTED[fault] for c in mod),
                "smoke_suite_regressions": _smoke_regressions(svc, base["id"], run["id"]),
                "cases_failing_deterministic": summarise(svc.store, run["id"])["deterministic"]["cases_failed"],
            }
        )
        echo(f"  {fault}: {report['regressions_by_check']} | smoke suite: {rows[-1]['smoke_suite_regressions']}")
    detected = sum(r["detected_by_deterministic"] or r["detected_by_model_based"] for r in rows)
    data = {
        **_meta(svc),
        "experiment": "E2 seeded faults",
        "what_this_shows": (
            "Each fault breaks the reference agent in one known way. A fault counts as detected when a check "
            "that passed on the baseline run fails on the faulty run, in a check expected to catch that fault. "
            "This measures detection of faults we planted, not of unknown failures."
        ),
        "pack_hash": pack.hash,
        "cases": len(pack.cases),
        "baseline_run_id": base["id"],
        "baseline": summarise(svc.store, base["id"]),
        "faults": rows,
        "faults_detected": detected,
        "faults_total": len(rows),
        "faults_detected_by_smoke_suite": sum(r["smoke_suite_regressions"] > 0 for r in rows),
        "expensive_model": svc.settings.default_expensive_model,
    }
    return _write(_out(svc, "faults"), data)


# ---------------------------------------------------------------- E3 stability


def stability(svc: Services, confirm: bool = True, n: int = 0, echo: Echo = print, **_: object) -> Path:
    runs_wanted = n or 3
    pack = svc.pack()
    first = svc.runner.run(svc.run_config(label="stability 1"), pack.cases, pack.hash)
    _gate(svc, svc.store.run_cost(first["id"]) * (runs_wanted - 1) * 1.5, f"{runs_wanted - 1} more runs", confirm, echo)
    run_ids = [first["id"]]
    for i in range(2, runs_wanted + 1):
        run_ids.append(svc.runner.run(svc.run_config(label=f"stability {i}"), pack.cases, pack.hash)["id"])
    verdicts: dict[tuple[str, str], list] = {}
    kinds: dict[tuple[str, str], str] = {}
    for run_id in run_ids:
        for c in svc.store.check_results(run_id):
            key = (c["case_id"], c["check_name"])
            verdicts.setdefault(key, []).append(c["passed"])
            kinds[key] = c["kind"]
    unstable = [
        {"case_id": k[0], "check": k[1], "kind": kinds[k], "verdicts": v}
        for k, v in sorted(verdicts.items())
        if len(set(v)) > 1
    ]
    answers: dict[str, set] = {}
    for run_id in run_ids:
        for c in svc.store.case_results(run_id):
            answers.setdefault(c["case_id"], set()).add(c["answer"])
    totals = {kind: sum(1 for k in verdicts if kinds[k] == kind) for kind in ("deterministic", "model")}
    data = {
        **_meta(svc),
        "experiment": "E3 run-to-run stability",
        "what_this_shows": (
            "The same pack run several times with nothing changed. A check is unstable if its verdict differs "
            "between runs. This is the noise floor: a regression report is only meaningful above it."
        ),
        "runs": run_ids,
        "summaries": [summarise(svc.store, r) for r in run_ids],
        "checks_total": totals,
        "unstable_checks": {kind: sum(1 for u in unstable if u["kind"] == kind) for kind in ("deterministic", "model")},
        "unstable": unstable,
        "cases_with_identical_answers": sum(1 for a in answers.values() if len(a) == 1),
        "cases": len(answers),
    }
    return _write(_out(svc, "stability"), data)


# ---------------------------------------------------------------- E4 model comparison


def _cases_passing_without(svc: Services, run_id: str, ignored_check: str) -> int:
    """Cases whose deterministic checks all pass when one named check is left out."""
    failed: dict[str, bool] = {}
    for c in svc.store.check_results(run_id):
        if c["kind"] == "deterministic" and c["check_name"] != ignored_check:
            failed[c["case_id"]] = failed.get(c["case_id"], False) or c["passed"] is False
    return sum(1 for bad in failed.values() if not bad)


def models(svc: Services, confirm: bool = True, echo: Echo = print, **_: object) -> Path:
    s = svc.settings
    names = (
        [s.agent_model]
        if svc.provider.simulated
        else list(dict.fromkeys([s.agent_model, *[m.strip() for m in s.compare_models.split(",") if m.strip()]]))
    )
    pack = svc.pack()
    if not svc.provider.simulated:
        prices = svc.guard.prices
        base_price = prices.get(s.agent_model)
        avg = svc.store.average_call_cost("agent", s.agent_model) or 0.0001
        est = 0.0
        for name in names:
            p = prices.get(name)
            ratio = max(
                p.input_per_million / base_price.input_per_million, p.output_per_million / base_price.output_per_million
            )
            est += len(pack.cases) * (avg * ratio * 2 + 0.00005)
        _gate(svc, est, f"model comparison over {names}", confirm, echo)
    rows = []
    for name in names:
        run = svc.runner.run(svc.run_config(agent_model=name, label=f"models: {name}"), pack.cases, pack.hash)
        summary = summarise(svc.store, run["id"])
        rows.append(
            {
                "agent_model": name,
                "run_id": run["id"],
                "status": run["status"],
                "cases_passing_apart_from_cost_limit": _cases_passing_without(svc, run["id"], "cost"),
                **summary,
            }
        )
        echo(
            f"  {name}: deterministic cases passed {summary['deterministic']['cases_passed']}/{len(pack.cases)}, "
            f"p50 {summary['latency_ms']['p50']} ms, ${summary['agent_cost_per_100_usd']} per 100 cases"
        )
    data = {
        **_meta(svc),
        "experiment": "E4 model comparison",
        "what_this_shows": (
            "The same pack, prompts and judge with a different agent model. One run per model, so small "
            "differences are within run-to-run noise (see the stability experiment). The per-case cost limit "
            "is set for the default model, so a costlier model fails it on every case; the table therefore "
            "also counts cases that pass apart from that limit."
        ),
        "pack_hash": pack.hash,
        "models": rows,
    }
    return _write(_out(svc, "models"), data)


# ---------------------------------------------------------------- E1 judge calibration


def load_ragtruth(folder: Path, task: str = "QA") -> dict[str, list[dict]]:
    """Return RAGTruth items for one task, by split. Label: 1 if annotators marked any hallucinated span."""
    sources = {}
    with (folder / "source_info.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["task_type"] == task:
                sources[row["source_id"]] = row
    out: dict[str, list[dict]] = {"train": [], "test": []}
    with (folder / "response.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            src = sources.get(row["source_id"])
            if src is None or row.get("quality") != "good":
                continue
            info = src["source_info"]
            out[row["split"]].append(
                {
                    "id": row["id"],
                    "generator": row["model"],
                    "question": info["question"],
                    "passages": info["passages"],
                    "response": row["response"],
                    "label": int(bool(row["labels"])),
                    "label_types": sorted({lab["label_type"] for lab in row["labels"]}),
                }
            )
    return out


def _overlap_score(item: dict) -> float:
    """Lowest sentence support in the response. Low means likely unsupported."""
    sentences = split_sentences(item["response"]) or [item["response"]]
    return min(support_ratio(s, item["passages"]) for s in sentences)


def _evaluate(labels: list[int], preds: list[int], seed: int = 7) -> dict:
    m = binary_metrics(labels, preds)
    for key in ("precision", "recall", "f1"):
        m[f"{key}_ci95"] = bootstrap_ci(labels, preds, key, seed=seed)
    return m


def calibrate(
    svc: Services, confirm: bool = True, n: int = 0, judge_model: str | None = None, echo: Echo = print, **_: object
) -> Path:
    folder = svc.settings.root / "data" / "raw" / "ragtruth"
    if not (folder / "response.jsonl").exists():
        raise SystemExit("RAGTruth is not downloaded. Run: uv run python scripts/fetch_ragtruth.py")
    data = load_ragtruth(folder)
    tune = random.Random(7).sample(data["train"], 100)
    # Round 1 scored a seed-7 sample of the test split with the "strict" prompt. The "balanced" prompt was
    # written after seeing that result, so this round uses test items that round 1 never touched.
    round1_ids = {i["id"] for i in random.Random(7).sample(data["test"], 300)}
    unseen = [i for i in data["test"] if i["id"] not in round1_ids]
    held_out = random.Random(11).sample(unseen, min(n or 300, len(unseen)))
    labels = [i["label"] for i in held_out]

    # Baseline: word overlap. Its threshold is chosen on the tuning set only.
    tune_scores = [_overlap_score(i) for i in tune]
    best_threshold, best_f1 = 0.5, -1.0
    for step in range(20, 100, 5):
        f1 = binary_metrics([i["label"] for i in tune], [int(s < step / 100) for s in tune_scores])["f1"]
        if f1 > best_f1:
            best_threshold, best_f1 = step / 100, f1
    overlap_preds = [int(_overlap_score(i) < best_threshold) for i in held_out]

    model = judge_model or svc.settings.default_judge_model
    prompts = ["balanced"] if svc.provider.simulated or judge_model else ["balanced", "strict"]
    judges = {name: LLMJudge(svc.guard, model, purpose="calibration", prompt=name) for name in prompts}

    def predict(judge: LLMJudge, item: dict) -> tuple[int | None, list[str]]:
        sentences = split_sentences(item["response"]) or [item["response"]]
        try:
            verdicts = judge.grounded(sentences, [item["passages"]])
        except (JudgeError, ProviderError):
            return None, []
        unsupported = [v.sentence for v in verdicts if not v.supported]
        return int(bool(unsupported)), unsupported

    # Pilot on tuning items to estimate cost before the paid batch.
    before = svc.guard.spent
    for item in tune[:5]:
        predict(judges["balanced"], item)
    per_item = (svc.guard.spent - before) / 5
    total_items = len(held_out) * len(prompts)
    _gate(svc, per_item * total_items * 1.3, f"judging {total_items} responses with {model}", confirm, echo)

    outputs: dict[str, list] = {}
    scores: dict[str, dict] = {}
    preds: dict[str, list[int]] = {}
    workers = 1 if svc.provider.simulated else 8
    for name, judge in judges.items():
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outputs[name] = list(pool.map(lambda item, j=judge: predict(j, item), held_out))
        failed = sum(1 for pred, _ in outputs[name] if pred is None)
        # A judge failure is scored with the overlap baseline's verdict, and counted.
        preds[name] = [
            int(_overlap_score(item) < best_threshold) if pred is None else pred
            for item, (pred, _) in zip(held_out, outputs[name], strict=True)
        ]
        scores[name] = {**_evaluate(labels, preds[name]), "judge_failures_scored_by_fallback": failed}
        echo(
            f"  {name}: precision {scores[name]['precision']}, recall {scores[name]['recall']}, f1 {scores[name]['f1']}"
        )

    p, held_out_out = preds["balanced"], outputs["balanced"]

    def examples(want_label: int, want_pred: int, limit: int = 4) -> list[dict]:
        out = []
        for item, pred, (_, unsupported) in zip(held_out, p, held_out_out, strict=True):
            if item["label"] == want_label and pred == want_pred:
                out.append(
                    {
                        "ragtruth_id": item["id"],
                        "label_types": item["label_types"],
                        "response_start": item["response"][:240],
                        "judge_flagged": unsupported[:2],
                    }
                )
            if len(out) == limit:
                break
        return out

    by_type: dict[str, dict] = {}
    for item, pred in zip(held_out, p, strict=True):
        for label_type in item["label_types"]:
            entry = by_type.setdefault(label_type, {"responses": 0, "flagged_by_judge": 0})
            entry["responses"] += 1
            entry["flagged_by_judge"] += pred

    result = {
        **_meta(svc),
        "experiment": "E1 judge calibration on RAGTruth",
        "judge": judges["balanced"].id,
        "what_this_shows": (
            "How often the groundedness judge agrees with human annotators on whether a response contains "
            "unsupported content. Positive class: the response has at least one human-labelled hallucinated span. "
            "The judge flags a response when it marks any sentence unsupported."
        ),
        "dataset": {
            "name": "RAGTruth (Niu et al., 2024), MIT licence",
            "url": "https://github.com/ParticleMedia/RAGTruth",
            "task": "QA (answers generated from retrieved passages, MS MARCO)",
            "tuning_set": "100 responses sampled from the train split (seed 7)",
            "held_out_set": f"{len(held_out)} responses sampled from the test split (seed 11), "
            "excluding the 300 used in round 1",
            "held_out_positive": sum(labels),
            "note": "Both judge prompts and the overlap threshold were fixed before this held-out set was scored.",
        },
        "held_out": {
            "llm_judge": scores["balanced"],
            **({"llm_judge_strict_prompt": scores["strict"]} if "strict" in scores else {}),
            "overlap_baseline": {**_evaluate(labels, overlap_preds), "threshold": best_threshold},
            "flag_everything_baseline": binary_metrics(labels, [1] * len(labels)),
        },
        "history": (
            "Round 1 (results/calibration_round1.json) scored the first, strict judge prompt on a different "
            "held-out sample: precision 0.24, recall 0.96, F1 0.39, no better than word overlap. The balanced "
            "prompt was then written using the tuning set only (tuning F1 0.53 to 0.60)."
        ),
        "recall_by_human_label_type": by_type,
        "failure_cases": {
            "missed_hallucinations": examples(1, 0),
            "false_alarms": examples(0, 1),
        },
        "limits": [
            "RAGTruth responses come from other models and another domain than the reference agent.",
            "Labels are at span level; this experiment reduces them to one label per response.",
            "One run. The judge is a language model and its verdicts can change between runs.",
            "The judge prompt was revised once after a first held-out result; a second revision was not attempted.",
        ],
    }
    name = "calibration" if model == svc.settings.default_judge_model else f"calibration_{model.replace('.', '_')}"
    return _write(_out(svc, name), result)


EXPERIMENTS: dict[str, Callable[..., Path]] = {
    "faults": faults,
    "calibrate": calibrate,
    "stability": stability,
    "models": models,
}
