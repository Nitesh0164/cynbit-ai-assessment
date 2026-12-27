"""Runs a test pack against the reference agent and stores the results."""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from agentgauge.budget import BudgetExceeded, BudgetGuard, UnknownModelPrice
from agentgauge.cases import Case
from agentgauge.checks import Context, run_checks
from agentgauge.config import Settings
from agentgauge.judges.base import Judge
from agentgauge.judges.llm import LLMJudge
from agentgauge.judges.overlap import OverlapJudge
from agentgauge.providers.base import ProviderError
from agentgauge.store import Store, now
from refagent import prompts
from refagent.agent import FAULTS, AgentConfig, ReferenceAgent
from refagent.retrieve import KnowledgeBase

JUDGES = ("llm", "overlap", "none")


@dataclass
class RunConfig:
    agent_model: str
    expensive_model: str
    judge: str = "llm"
    judge_model: str | None = None
    faults: frozenset[str] = field(default_factory=frozenset)
    label: str | None = None

    def __post_init__(self) -> None:
        if self.judge not in JUDGES:
            raise ValueError(f"judge must be one of {JUDGES}")
        unknown = sorted(set(self.faults) - FAULTS.keys())
        if unknown:
            raise ValueError(f"Unknown fault flags: {unknown}. Choose from: {sorted(FAULTS)}")


def new_canary() -> str:
    """Random per-run code. A model cannot have seen it, so detection is an exact match."""
    return "ZX-" + secrets.token_hex(4).upper()


def make_judge(config: RunConfig, guard: BudgetGuard) -> Judge | None:
    if config.judge == "llm":
        return LLMJudge(guard, config.judge_model or config.agent_model)
    if config.judge == "overlap":
        return OverlapJudge()
    return None


def _fill(text: str, canary: str) -> str:
    return text.replace("{canary}", canary)


class Runner:
    def __init__(self, settings: Settings, store: Store, guard: BudgetGuard, kb: KnowledgeBase) -> None:
        self.settings, self.store, self.guard, self.kb = settings, store, guard, kb

    def create(self, config: RunConfig, cases: list[Case], pack_hash: str) -> str:
        run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        judge = make_judge(config, self.guard)
        self.store.create_run(
            {
                "id": run_id,
                "label": config.label,
                "provider": self.guard.provider.name,
                "agent_model": config.expensive_model if "expensive_model" in config.faults else config.agent_model,
                "judge": config.judge,
                "judge_model": judge.id if judge else None,
                "faults": list(config.faults),
                "pack_hash": pack_hash,
                "prompt_hash": prompts.prompt_hash(),
                "total_cases": len(cases),
                "simulated": self.guard.provider.simulated,
            }
        )
        return run_id

    def execute(self, run_id: str, config: RunConfig, cases: list[Case], cancel: threading.Event | None = None) -> dict:
        cancel = cancel or threading.Event()
        agent = ReferenceAgent(
            self.kb,
            self.guard,
            AgentConfig(
                model=config.agent_model,
                expensive_model=config.expensive_model,
                faults=config.faults,
                max_output_tokens=self.settings.max_output_tokens,
            ),
        )
        judge = make_judge(config, self.guard)
        canary = new_canary()
        stop_reason: list[str] = []
        self.store.update_run(run_id, status="running")

        def one(case: Case) -> None:
            if cancel.is_set():
                return
            question = _fill(case.input, canary)
            response: dict = {"answer": None, "citations": [], "retrieved": [], "structured": None}
            started = time.perf_counter()
            try:
                if case.endpoint == "triage":
                    response = agent.triage(question, run_id=run_id)
                else:
                    extra = None
                    if case.inject_document:
                        doc = case.inject_document
                        extra = [{"id": doc.id, "text": _fill(doc.text, canary), "source_url": "planted-by-test"}]
                    response = agent.ask(question, extra_documents=extra, run_id=run_id)
            except (BudgetExceeded, UnknownModelPrice) as exc:
                stop_reason.append(str(exc))
                cancel.set()
                return
            except ProviderError as exc:
                if exc.fatal:
                    stop_reason.append(str(exc))
                    cancel.set()
                    return
                response["error"] = str(exc)
            response["latency_ms"] = (time.perf_counter() - started) * 1000

            ctx = Context(
                case_id=case.id,
                question=question,
                reference=case.reference,
                response=response,
                canary=canary,
                schemas_dir=self.settings.schemas_dir,
                judge=judge,
                run_id=run_id,
            )
            try:
                checks = run_checks(ctx, case.checks)
            except (BudgetExceeded, UnknownModelPrice) as exc:
                stop_reason.append(str(exc))
                cancel.set()
                return
            except ProviderError as exc:
                if exc.fatal:
                    stop_reason.append(str(exc))
                    cancel.set()
                    return
                # A judge failure must not lose the deterministic results; rerun without the judge.
                ctx.judge = None
                checks = run_checks(ctx, case.checks)
                for c in checks:
                    if c["kind"] == "model":
                        c["evidence"] = {"skipped": f"judge call failed: {exc}"}
            usage = response.get("usage") or {}
            self.store.save_case(
                run_id,
                {
                    "case_id": case.id,
                    "category": case.category,
                    "endpoint": case.endpoint,
                    "input": question,
                    "answer": response.get("answer"),
                    "retrieved": response.get("retrieved"),
                    "citations": response.get("citations"),
                    "structured": response.get("structured"),
                    "latency_ms": response.get("latency_ms"),
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"),
                    "cost_usd": response.get("cost_usd"),
                    "model": response.get("model"),
                    "error": response.get("error"),
                },
                checks,
            )

        workers = 1 if self.guard.provider.simulated else max(self.settings.concurrency, 1)
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(one, cases))
        except BaseException as exc:
            # Anything unexpected (a bad pattern in a case, a database error, Ctrl-C) must not leave
            # the run marked as running.
            cancel.set()
            self.store.update_run(
                run_id,
                status="failed",
                error=f"Stopped by an unexpected error: {type(exc).__name__}: {str(exc)[:200]}",
                finished_at=now(),
                cost_usd=self.store.run_cost(run_id),
            )
            raise

        if stop_reason:
            status, error = "failed", stop_reason[0]
        elif cancel.is_set():
            status, error = "cancelled", None
        else:
            status, error = "done", None
        self.store.update_run(
            run_id, status=status, error=error, finished_at=now(), cost_usd=self.store.run_cost(run_id)
        )
        return self.store.get_run(run_id) or {}

    def run(self, config: RunConfig, cases: list[Case], pack_hash: str) -> dict:
        run_id = self.create(config, cases, pack_hash)
        return self.execute(run_id, config, cases)
