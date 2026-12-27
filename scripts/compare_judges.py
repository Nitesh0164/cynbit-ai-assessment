"""Compare two judges on exactly the responses that both of them scored.

The default judge was scored on 300 held-out RAGTruth responses and the stronger judge on 200, so their
headline figures are not directly comparable. Both result files store a verdict for every response.
This script takes the responses present in both files and scores each judge on that shared set.
It makes no model call and costs nothing.

Usage: uv run python scripts/compare_judges.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from agentgauge.metrics import binary_metrics, cluster_bootstrap_ci, paired_difference_ci

RESULTS = Path(__file__).resolve().parents[1] / "results"


def main(first: str = "calibration.json", second: str = "calibration_gpt-6_1-terra.json") -> None:
    a = json.loads((RESULTS / first).read_text(encoding="utf-8"))
    b = json.loads((RESULTS / second).read_text(encoding="utf-8"))
    rows_a = {p["ragtruth_id"]: p for p in a["predictions"]}
    shared = [(rows_a[p["ragtruth_id"]], p) for p in b["predictions"] if p["ragtruth_id"] in rows_a]
    if not shared:
        sys.exit("The two result files share no responses.")
    labels = [x["label"] for x, _ in shared]
    groups = [x["source_id"] for x, _ in shared]
    pred_a = [x["llm_judge"] for x, _ in shared]
    pred_b = [y["llm_judge"] for _, y in shared]
    overlap = [x["overlap_baseline"] for x, _ in shared]

    def scored(preds: list[int]) -> dict:
        m = binary_metrics(labels, preds)
        return {**m, "f1_ci95": cluster_bootstrap_ci(labels, preds, groups, "f1")}

    out = {
        "what_this_shows": "Both judges scored on the same held-out RAGTruth responses, computed from stored "
        "per-response verdicts. No model call was made to produce this file.",
        "shared_responses": len(shared),
        "shared_positive": sum(labels),
        "distinct_questions": len(set(groups)),
        "judges": {a["judge"]: scored(pred_a), b["judge"]: scored(pred_b)},
        "overlap_baseline": scored(overlap),
        "second_minus_first_f1": paired_difference_ci(labels, pred_b, pred_a, groups),
        "note": f"Difference is {b['judge']} minus {a['judge']}. Intervals resample whole questions. "
        "One run of each judge; verdicts can change between runs.",
    }
    path = RESULTS / "judge_comparison.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
