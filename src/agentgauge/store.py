"""SQLite storage for runs, results and the usage ledger.

One connection per operation, guarded by a process-wide lock. This is a single-user tool, so
simplicity is preferred over throughput.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    label TEXT,
    provider TEXT NOT NULL,
    agent_model TEXT NOT NULL,
    judge TEXT NOT NULL,
    judge_model TEXT,
    faults TEXT NOT NULL,
    pack_hash TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    total_cases INTEGER NOT NULL,
    done_cases INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0,
    simulated INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    origin TEXT NOT NULL DEFAULT 'local'
);
CREATE TABLE IF NOT EXISTS case_results (
    run_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    category TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    input TEXT NOT NULL,
    answer TEXT,
    retrieved TEXT,
    citations TEXT,
    structured TEXT,
    latency_ms REAL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    cost_usd REAL,
    model TEXT,
    error TEXT,
    PRIMARY KEY (run_id, case_id)
);
CREATE TABLE IF NOT EXISTS check_results (
    run_id TEXT NOT NULL,
    case_id TEXT NOT NULL,
    check_name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('deterministic', 'model')),
    passed INTEGER,
    score REAL,
    advisory INTEGER NOT NULL DEFAULT 0,
    judge TEXT,
    evidence TEXT,
    PRIMARY KEY (run_id, case_id, check_name)
);
CREATE TABLE IF NOT EXISTS usage_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    run_id TEXT,
    purpose TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    cost_usd REAL NOT NULL,
    simulated INTEGER NOT NULL DEFAULT 0
);
"""

_JSON_COLUMNS = {"faults", "retrieved", "citations", "structured", "evidence"}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        # A shared connection keeps ":memory:" databases alive for tests.
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._tx() as cur:
            cur.executescript(SCHEMA)
            # Databases created before the "origin" column existed are upgraded in place.
            if "origin" not in {row["name"] for row in cur.execute("PRAGMA table_info(runs)").fetchall()}:
                cur.execute("ALTER TABLE runs ADD COLUMN origin TEXT NOT NULL DEFAULT 'local'")

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            cur = self._conn.cursor()
            try:
                yield cur
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
            finally:
                cur.close()

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict | None:
        if row is None:
            return None
        out = dict(row)
        for key in _JSON_COLUMNS & out.keys():
            if out[key] is not None:
                out[key] = json.loads(out[key])
        for key in ("passed", "advisory", "simulated"):
            if key in out and out[key] is not None:
                out[key] = bool(out[key])
        return out

    def _all(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._tx() as cur:
            return [self._row(r) for r in cur.execute(sql, params).fetchall()]

    # ----- runs -----
    def create_run(self, run: dict) -> None:
        with self._tx() as cur:
            cur.execute(
                "INSERT INTO runs (id, created_at, status, label, provider, agent_model, judge, judge_model, "
                "faults, pack_hash, prompt_hash, total_cases, simulated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run["id"],
                    now(),
                    "queued",
                    run.get("label"),
                    run["provider"],
                    run["agent_model"],
                    run["judge"],
                    run.get("judge_model"),
                    json.dumps(sorted(run["faults"])),
                    run["pack_hash"],
                    run["prompt_hash"],
                    run["total_cases"],
                    int(run["simulated"]),
                ),
            )

    def import_run(self, run: dict, cases: list[dict]) -> None:
        """Insert a complete, finished live run from a recorded snapshot. Nothing is added to the ledger."""
        with self._tx() as cur:
            cur.execute(
                "INSERT INTO runs (id, created_at, finished_at, status, label, provider, agent_model, judge, "
                "judge_model, faults, pack_hash, prompt_hash, total_cases, done_cases, cost_usd, simulated, error, "
                "origin) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,0,?,'recorded')",
                (
                    run["id"],
                    run["created_at"],
                    run.get("finished_at"),
                    "done",
                    run.get("label"),
                    run["provider"],
                    run["agent_model"],
                    run["judge"],
                    run.get("judge_model"),
                    json.dumps(sorted(run.get("faults") or [])),
                    run["pack_hash"],
                    run["prompt_hash"],
                    int(run["total_cases"]),
                    float(run.get("cost_usd") or 0),
                    run.get("error"),
                ),
            )
            for case in cases:
                checks = [{**c, "check": c["check_name"]} for c in case.get("checks", [])]
                self.save_case(run["id"], case, checks)

    def update_run(self, run_id: str, **fields: object) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._tx() as cur:
            cur.execute(f"UPDATE runs SET {cols} WHERE id = ?", (*fields.values(), run_id))

    def fail_interrupted_runs(self) -> int:
        """Mark runs left unfinished by a stopped process, so none stays 'running' for ever."""
        with self._tx() as cur:
            cur.execute(
                "UPDATE runs SET status = 'failed', finished_at = ?, "
                "error = 'Interrupted: the process stopped before the run finished.' "
                "WHERE status IN ('queued', 'running')",
                (now(),),
            )
            return cur.rowcount

    def get_run(self, run_id: str) -> dict | None:
        with self._tx() as cur:
            return self._row(cur.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())

    def list_runs(self) -> list[dict]:
        return self._all("SELECT * FROM runs ORDER BY created_at DESC, id DESC")

    def delete_run(self, run_id: str) -> None:
        with self._tx() as cur:
            for table in ("check_results", "case_results"):
                cur.execute(f"DELETE FROM {table} WHERE run_id = ?", (run_id,))
            cur.execute("DELETE FROM runs WHERE id = ?", (run_id,))

    # ----- results -----
    def save_case(self, run_id: str, case: dict, checks: list[dict]) -> None:
        with self._tx() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO case_results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    case["case_id"],
                    case["category"],
                    case["endpoint"],
                    case["input"],
                    case.get("answer"),
                    json.dumps(case.get("retrieved"), ensure_ascii=False),
                    json.dumps(case.get("citations"), ensure_ascii=False),
                    json.dumps(case.get("structured"), ensure_ascii=False),
                    case.get("latency_ms"),
                    case.get("prompt_tokens"),
                    case.get("completion_tokens"),
                    case.get("cost_usd"),
                    case.get("model"),
                    case.get("error"),
                ),
            )
            for c in checks:
                cur.execute(
                    "INSERT OR REPLACE INTO check_results VALUES (?,?,?,?,?,?,?,?,?)",
                    (
                        run_id,
                        case["case_id"],
                        c["check"],
                        c["kind"],
                        None if c["passed"] is None else int(c["passed"]),
                        c.get("score"),
                        int(c.get("advisory", False)),
                        c.get("judge"),
                        json.dumps(c.get("evidence"), ensure_ascii=False),
                    ),
                )
            cur.execute("UPDATE runs SET done_cases = done_cases + 1 WHERE id = ?", (run_id,))

    def case_results(self, run_id: str) -> list[dict]:
        return self._all("SELECT * FROM case_results WHERE run_id = ? ORDER BY case_id", (run_id,))

    def case_result(self, run_id: str, case_id: str) -> dict | None:
        rows = self._all("SELECT * FROM case_results WHERE run_id = ? AND case_id = ?", (run_id, case_id))
        return rows[0] if rows else None

    def check_results(self, run_id: str, case_id: str | None = None) -> list[dict]:
        if case_id is None:
            return self._all("SELECT * FROM check_results WHERE run_id = ? ORDER BY case_id, check_name", (run_id,))
        return self._all(
            "SELECT * FROM check_results WHERE run_id = ? AND case_id = ? ORDER BY check_name", (run_id, case_id)
        )

    # ----- usage ledger -----
    def add_usage(self, row: dict) -> None:
        with self._tx() as cur:
            cur.execute(
                "INSERT INTO usage_ledger (ts, run_id, purpose, provider, model, prompt_tokens, completion_tokens, "
                "cost_usd, simulated) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    now(),
                    row.get("run_id"),
                    row["purpose"],
                    row["provider"],
                    row["model"],
                    row["prompt_tokens"],
                    row["completion_tokens"],
                    row["cost_usd"],
                    int(row["simulated"]),
                ),
            )

    def spent(self) -> float:
        """Real money spent. Simulated (mock) rows are excluded."""
        with self._tx() as cur:
            return float(
                cur.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM usage_ledger WHERE simulated = 0").fetchone()[0]
            )

    def usage_summary(self) -> dict:
        by_purpose = self._all(
            "SELECT purpose, COUNT(*) AS calls, SUM(prompt_tokens) AS prompt_tokens, "
            "SUM(completion_tokens) AS completion_tokens, SUM(cost_usd) AS cost_usd "
            "FROM usage_ledger WHERE simulated = 0 GROUP BY purpose ORDER BY purpose"
        )
        by_model = self._all(
            "SELECT model, COUNT(*) AS calls, SUM(prompt_tokens) AS prompt_tokens, "
            "SUM(completion_tokens) AS completion_tokens, SUM(cost_usd) AS cost_usd "
            "FROM usage_ledger WHERE simulated = 0 GROUP BY model ORDER BY model"
        )
        with self._tx() as cur:
            calls, simulated_calls = cur.execute(
                "SELECT COALESCE(SUM(simulated = 0), 0), COALESCE(SUM(simulated = 1), 0) FROM usage_ledger"
            ).fetchone()
        return {"by_purpose": by_purpose, "by_model": by_model, "calls": calls, "simulated_calls": simulated_calls}

    def run_cost(self, run_id: str) -> float:
        with self._tx() as cur:
            return float(
                cur.execute(
                    "SELECT COALESCE(SUM(cost_usd), 0) FROM usage_ledger WHERE run_id = ?", (run_id,)
                ).fetchone()[0]
            )

    def average_call_cost(self, purpose: str, model: str) -> float | None:
        with self._tx() as cur:
            row = cur.execute(
                "SELECT AVG(cost_usd) FROM (SELECT cost_usd FROM usage_ledger WHERE purpose = ? AND model = ? "
                "AND simulated = 0 ORDER BY id DESC LIMIT 200)",
                (purpose, model),
            ).fetchone()
        return float(row[0]) if row and row[0] is not None else None
