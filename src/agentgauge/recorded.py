"""Recorded live runs: a read-only snapshot that can be inspected without an API key.

`results/recorded_runs.json` holds complete live runs (every answer and every check result) exported
from the machine that paid for them. On start-up they are loaded into the local database, marked
`origin = "recorded"`, so a fresh clone can browse real results without making a single model call.
Nothing is added to the usage ledger, so recorded runs never count as local spend.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agentgauge.store import Store

FILE_NAME = "recorded_runs.json"
_RUN_FIELDS = (
    "id", "created_at", "finished_at", "status", "label", "provider", "agent_model", "judge", "judge_model",
    "faults", "pack_hash", "prompt_hash", "total_cases", "cost_usd", "error",
)  # fmt: skip


def export_runs(store: Store, run_ids: list[str], path: Path) -> int:
    """Write finished live runs to `path`. Mock runs are refused: this file is for real results only."""
    runs = []
    for run_id in run_ids:
        run = store.get_run(run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")
        if run["simulated"] or run["status"] != "done":
            raise ValueError(f"Run {run_id} is not a finished live run, so it cannot be recorded")
        checks: dict[str, list[dict]] = {}
        for c in store.check_results(run_id):
            checks.setdefault(c["case_id"], []).append({k: v for k, v in c.items() if k not in ("run_id", "case_id")})
        cases = [
            {**{k: v for k, v in case.items() if k != "run_id"}, "checks": checks.get(case["case_id"], [])}
            for case in store.case_results(run_id)
        ]
        runs.append({**{k: run[k] for k in _RUN_FIELDS}, "cases": cases})
    data = {
        "note": "Complete live runs recorded for read-only inspection. Produced by real model calls on the "
        "author's machine; loading them makes no model call and costs nothing.",
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "runs": runs,
    }
    # One run per line keeps the file diffable without making it huge.
    body = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in runs)
    head = json.dumps({k: v for k, v in data.items() if k != "runs"}, ensure_ascii=False)[:-1]
    path.write_text(f'{head}, "runs": [\n{body}\n]}}\n', encoding="utf-8")
    return len(runs)


def load_recorded(store: Store, path: Path) -> int:
    """Load recorded runs that are not already in the database. Returns how many were added."""
    if not path.is_file():
        return 0
    try:
        runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    except (ValueError, KeyError, TypeError):
        return 0  # an unreadable snapshot must never stop the application from starting
    added = 0
    for run in runs:
        try:
            if store.get_run(run["id"]) is None:
                store.import_run({k: run.get(k) for k in _RUN_FIELDS}, run["cases"])
                added += 1
        except (KeyError, TypeError, ValueError):
            continue
    return added
