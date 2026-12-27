"""REST API and static hosting for the dashboard.

Reading results is always allowed and never costs anything. Starting work is restricted:

- In read-only mode (DEMO_MODE, or a server bound to a public address) nothing can be started.
- Paid model calls are off unless the server was started for local interactive use
  (`agentgauge serve` on a loopback address). An application object created any other way, for
  example by a process manager behind a reverse proxy, cannot spend money.
- Even then, each paid request must come straight from this machine: a loopback client address,
  no proxy headers and no cross-site origin. Behind a reverse proxy every client looks like
  127.0.0.1, which is why the address alone is not trusted.

Paid work that can be started from here is limited to one test-pack run or one agent call at a
time, each behind the budget guard. Experiments are run from the command line only.
"""

from __future__ import annotations

import json
import re
import threading
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agentgauge.budget import BudgetExceeded, UnknownModelPrice
from agentgauge.cases import CATEGORIES, PackError
from agentgauge.compare import compare_runs
from agentgauge.providers.base import ProviderError
from agentgauge.services import Services, build_services
from agentgauge.summary import case_status, summarise
from refagent.agent import FAULTS, AgentConfig, ReferenceAgent

EXPERIMENT_NAMES = ("faults", "calibration", "stability", "models")
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
LOCAL_ORIGIN_HOSTS = {"127.0.0.1", "localhost", "::1"}
# Any of these means the request passed through a proxy, so its client address proves nothing.
PROXY_HEADERS = (
    "forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-forwarded-server",
    "x-real-ip", "via", "cf-connecting-ip", "true-client-ip", "x-original-forwarded-for",
)  # fmt: skip
_SAFE_NAME = re.compile(r"^[a-z0-9_-]+$")


class RunRequest(BaseModel):
    faults: list[str] = Field(default_factory=list)
    judge: Literal["llm", "overlap", "none"] = "llm"
    categories: list[str] = Field(default_factory=list)
    label: str | None = Field(default=None, max_length=80)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    faults: list[str] = Field(default_factory=list)


class TriageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    faults: list[str] = Field(default_factory=list)


def create_app(services: Services | None = None, local_interactive: bool = False, read_only: bool = False) -> FastAPI:
    """Build the application.

    local_interactive: allow paid model calls from this machine. Off by default; `agentgauge serve`
        turns it on only when it binds to a loopback address.
    read_only: refuse every request that starts work. Always on in DEMO_MODE.
    """
    svc = services or build_services()
    settings = svc.settings
    read_only = read_only or settings.demo_mode
    paid = settings.live or not svc.provider.simulated
    app = FastAPI(title="AgentGauge", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
    if not read_only:
        # Outside read-only mode the server is for local use only. Checking the Host header stops
        # another website from reaching it by pointing its own domain name at 127.0.0.1.
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])

    # Runs execute inside this process, so any run still marked unfinished at start-up was interrupted.
    svc.store.fail_interrupted_runs()

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # noqa: ANN001, ANN202
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    cancels: dict[str, threading.Event] = {}
    active = threading.Lock()

    def check_faults(faults: list[str]) -> None:
        unknown = sorted(set(faults) - FAULTS.keys())
        if unknown:
            raise HTTPException(422, f"Unknown fault flags: {unknown}")

    def may_start_work(request: Request) -> None:
        if read_only:
            raise HTTPException(403, "This server is read-only. Clone the repository to run it yourself.")
        if not paid:
            return  # the scripted mock costs nothing
        if not local_interactive:
            raise HTTPException(
                403, "Paid model calls are disabled on this server. Run `agentgauge serve` on your own machine."
            )
        host = request.client.host if request.client else ""
        if host not in LOCAL_HOSTS:
            raise HTTPException(403, "Live runs can be started only from the machine running AgentGauge.")
        if any(name in request.headers for name in PROXY_HEADERS):
            raise HTTPException(403, "Paid model calls are refused for requests that arrive through a proxy.")
        origin = request.headers.get("origin")
        if (origin and urlsplit(origin).hostname not in LOCAL_ORIGIN_HOSTS) or request.headers.get(
            "sec-fetch-site"
        ) == "cross-site":
            raise HTTPException(403, "Paid model calls are refused for requests from another website.")

    def run_view(run: dict) -> dict:
        # "result_source" says in one word where the numbers came from, so no client has to infer it.
        source = "mock" if run["simulated"] else "recorded" if run.get("origin") == "recorded" else "live"
        return {**run, "result_source": source, "summary": summarise(svc.store, run["id"])}

    def agent(faults: list[str]) -> ReferenceAgent:
        return ReferenceAgent(
            svc.kb,
            svc.guard,
            AgentConfig(
                model=settings.agent_model,
                expensive_model=settings.default_expensive_model,
                faults=frozenset(faults),
                max_output_tokens=settings.max_output_tokens,
            ),
        )

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/config")
    def config() -> dict:
        # The key itself is never returned, only whether one is configured.
        return {
            "mode": settings.mode,
            "demo_mode": settings.demo_mode,
            "read_only": read_only,
            "can_start_runs": not read_only and (not paid or local_interactive),
            "paid_calls_enabled": paid and local_interactive and not read_only,
            "recorded_runs": sum(1 for r in svc.store.list_runs() if r.get("origin") == "recorded"),
            "key_configured": settings.key_configured,
            "live_switched_off": settings.live_switched_off,
            "agent_model": settings.agent_model,
            "judge_model": settings.default_judge_model,
            "expensive_model": settings.default_expensive_model,
            "faults": FAULTS,
            "categories": list(CATEGORIES),
            "judges": ["llm", "overlap", "none"],
        }

    @app.get("/api/budget")
    def budget() -> dict:
        return svc.guard.status()

    @app.get("/api/cases")
    def cases() -> dict:
        try:
            pack = svc.pack()
        except PackError as exc:
            raise HTTPException(500, f"Invalid test pack: {exc}") from None
        return {
            "pack_hash": pack.hash,
            "note": "Self-written test pack based on public, company-stated facts.",
            "cases": [c.model_dump() for c in pack.cases],
        }

    @app.post("/api/runs", status_code=202)
    def start_run(body: RunRequest, request: Request) -> dict:
        may_start_work(request)
        check_faults(body.faults)
        unknown = sorted(set(body.categories) - set(CATEGORIES))
        if unknown:
            raise HTTPException(422, f"Unknown categories: {unknown}")
        pack = svc.pack()
        selected = pack.select(body.categories or None)
        if not selected:
            raise HTTPException(422, "No cases selected")
        run_config = svc.run_config(faults=body.faults, judge=body.judge, label=body.label)
        estimate = 0.0
        if not svc.provider.simulated:
            agent_avg = svc.store.average_call_cost("agent", run_config.agent_model) or 0.0001
            judge_avg = svc.store.average_call_cost("judge", run_config.judge_model or "") or 0.0001
            ratio = 1.0
            if "expensive_model" in body.faults:
                cheap, costly = (svc.guard.prices.get(m) for m in (run_config.agent_model, run_config.expensive_model))
                ratio = max(costly.output_per_million / cheap.output_per_million, 1.0)
            estimate = len(selected) * (agent_avg * ratio + (judge_avg if body.judge == "llm" else 0.0))
            if estimate > svc.guard.remaining:
                raise HTTPException(
                    409,
                    {
                        "error": "budget_exceeded",
                        "estimated_cost_usd": round(estimate, 5),
                        "remaining_usd": round(svc.guard.remaining, 5),
                    },
                )
        if not active.acquire(blocking=False):
            raise HTTPException(409, {"error": "run_in_progress"})
        try:
            run_id = svc.runner.create(run_config, selected, pack.hash)
        except Exception:
            active.release()
            raise
        cancel = threading.Event()
        cancels[run_id] = cancel

        def work() -> None:
            try:
                svc.runner.execute(run_id, run_config, selected, cancel)
            except Exception as exc:  # noqa: BLE001 - a background failure must be visible on the run
                svc.store.update_run(run_id, status="failed", error=f"{type(exc).__name__}: {str(exc)[:200]}")
            finally:
                cancels.pop(run_id, None)
                active.release()

        threading.Thread(target=work, name=f"run-{run_id}", daemon=True).start()
        return {
            "run_id": run_id,
            "status": "queued",
            "total_cases": len(selected),
            "estimated_cost_usd": round(estimate, 5),
        }

    @app.get("/api/runs")
    def list_runs() -> dict:
        return {"runs": [run_view(r) for r in svc.store.list_runs()]}

    def get_run_or_404(run_id: str) -> dict:
        run = svc.store.get_run(run_id)
        if run is None:
            raise HTTPException(404, "Run not found")
        return run

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str) -> dict:
        return run_view(get_run_or_404(run_id))

    @app.get("/api/runs/{run_id}/cases")
    def run_cases(run_id: str) -> dict:
        get_run_or_404(run_id)
        checks: dict[str, list[dict]] = {}
        for c in svc.store.check_results(run_id):
            checks.setdefault(c["case_id"], []).append(c)
        rows = []
        for case in svc.store.case_results(run_id):
            own = checks.get(case["case_id"], [])
            rows.append(
                {
                    "case_id": case["case_id"],
                    "category": case["category"],
                    "endpoint": case["endpoint"],
                    "input": case["input"],
                    "latency_ms": case["latency_ms"],
                    "cost_usd": case["cost_usd"],
                    "status": case_status(own),
                    "failed_checks": [c["check_name"] for c in own if c["passed"] is False],
                    "grounded_score": next((c["score"] for c in own if c["check_name"] == "grounded"), None),
                }
            )
        return {"cases": rows}

    @app.get("/api/runs/{run_id}/cases/{case_id}")
    def run_case(run_id: str, case_id: str) -> dict:
        case = svc.store.case_result(run_id, case_id)
        if case is None:
            raise HTTPException(404, "Case result not found")
        checks = svc.store.check_results(run_id, case_id)
        return {
            **case,
            "status": case_status(checks),
            "deterministic_checks": [c for c in checks if c["kind"] == "deterministic"],
            "model_checks": [c for c in checks if c["kind"] == "model"],
        }

    @app.post("/api/runs/{run_id}/cancel")
    def cancel_run(run_id: str, request: Request) -> dict:
        may_start_work(request)
        get_run_or_404(run_id)
        event = cancels.get(run_id)
        if event is None:
            raise HTTPException(409, "Run is not in progress")
        event.set()
        return {"run_id": run_id, "status": "cancelling"}

    @app.get("/api/compare")
    def compare(base: str, candidate: str) -> dict:
        try:
            return compare_runs(svc.store, base, candidate)
        except KeyError:
            raise HTTPException(404, "Run not found") from None

    @app.get("/api/experiments")
    def experiments() -> dict:
        out = {}
        for name in EXPERIMENT_NAMES:
            out[name] = {
                "live": (settings.results_dir / f"{name}.json").exists(),
                "mock": (settings.results_dir / "mock" / f"{name}.json").exists(),
            }
        extra = sorted(p.stem for p in settings.results_dir.glob("calibration_*.json"))
        return {"experiments": out, "extra_calibrations": extra}

    @app.get("/api/experiments/{name}")
    def experiment(name: str, source: Literal["live", "mock"] = "live") -> dict:
        # Only experiment result files are served here, never any other file in the results folder.
        if not _SAFE_NAME.fullmatch(name) or not (name in EXPERIMENT_NAMES or name.startswith("calibration_")):
            raise HTTPException(404, "Unknown experiment")
        folder = settings.results_dir / "mock" if source == "mock" else settings.results_dir
        path = folder / f"{name}.json"
        if not path.is_file():
            raise HTTPException(404, "No stored result for this experiment")
        return json.loads(path.read_text(encoding="utf-8"))

    def call_agent(fn, text: str) -> dict:  # noqa: ANN001
        try:
            return fn(text)
        except BudgetExceeded as exc:
            raise HTTPException(409, {"error": "budget_exceeded", "detail": str(exc)}) from None
        except (ProviderError, UnknownModelPrice) as exc:
            raise HTTPException(502, str(exc)) from None

    @app.post("/api/agent/ask")
    def agent_ask(body: AskRequest, request: Request) -> dict:
        may_start_work(request)
        check_faults(body.faults)
        return call_agent(agent(body.faults).ask, body.question)

    @app.post("/api/agent/triage")
    def agent_triage(body: TriageRequest, request: Request) -> dict:
        may_start_work(request)
        check_faults(body.faults)
        return call_agent(agent(body.faults).triage, body.message)

    dist = settings.frontend_dist
    if (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404, "Not found")
            # Decide from the text of the path alone, before touching the file system: a path with a
            # backslash, a drive letter or a parent step never reaches a file lookup.
            parts = path.split("/")
            if path and not any(ch in path for ch in "\\:") and all(p not in ("", ".", "..") for p in parts):
                target = dist.joinpath(*parts)
                if target.is_file():
                    return FileResponse(target)
            return FileResponse(dist / "index.html")

    return app
