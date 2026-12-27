"""Command-line interface. Experiments and paid batches run only from here."""

from __future__ import annotations

import json
import sys

import typer

from agentgauge.budget import BudgetExceeded
from agentgauge.cases import PackError
from agentgauge.compare import compare_runs, has_deterministic_regression
from agentgauge.config import get_settings
from agentgauge.services import Services, build_services
from agentgauge.summary import summarise

app = typer.Typer(add_completion=False, no_args_is_help=True, help="AgentGauge: evaluate an LLM agent.")


SWITCHED_OFF = (
    "Live API execution is switched off (ALLOW_PAID_CALLS is not true), so no paid call can be made. "
    "Using the scripted mock. Recorded live results remain available."
)


def _services(mock: bool) -> Services:
    settings = get_settings()
    if settings.live_switched_off and not mock:
        _echo(SWITCHED_OFF)
    if mock:
        settings = settings.model_copy(update={"force_mock": True})
    return build_services(settings)


def _echo(text: str) -> None:
    sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
    sys.stdout.flush()


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def print_summary(svc: Services, run: dict) -> None:
    s = summarise(svc.store, run["id"])
    mode = "MOCK (scripted, not a real model)" if run["simulated"] else "live"
    if run.get("origin") == "recorded":
        mode = "live (recorded snapshot, not run on this machine)"
    _echo(f"\nRun {run['id']}  status={run['status']}  mode={mode}")
    _echo(
        f"  agent model: {run['agent_model']}   judge: {run['judge_model'] or 'none'}   faults: {run['faults'] or 'none'}"
    )
    d, m = s["deterministic"], s["model"]
    _echo("  Checked by code (deterministic):")
    _echo(
        f"    cases passed {d['cases_passed']}/{d['cases_passed'] + d['cases_failed']}, checks passed {d['passed']}/{d['passed'] + d['failed']}"
    )
    _echo("  Judged by AI (model-based, advisory):")
    _echo(
        f"    checks passed {m['passed']}/{m['passed'] + m['failed']} (skipped {m['skipped']}), mean groundedness {_pct(m['mean_grounded'])}"
    )
    _echo(
        f"  latency p50 {s['latency_ms']['p50']} ms, p95 {s['latency_ms']['p95']} ms; agent cost ${s['agent_cost_usd']:.5f}; run cost incl. judge ${run['cost_usd']:.5f}"
    )
    if run.get("error"):
        _echo(f"  stopped: {run['error']}")
    failures = [c for c in svc.store.check_results(run["id"]) if c["passed"] is False]
    for c in failures[:40]:
        _echo(
            f"    FAIL [{c['kind']}] {c['case_id']}: {c['check_name']} {json.dumps(c['evidence'], ensure_ascii=False)[:140]}"
        )


@app.command()
def run(
    faults: str = typer.Option("", help="Comma-separated fault flags to seed."),
    judge: str = typer.Option("llm", help="llm, overlap or none."),
    model: str = typer.Option("", help="Agent model (default: OPENAI_MODEL)."),
    categories: str = typer.Option("", help="Comma-separated categories to run."),
    limit: int = typer.Option(0, help="Run only the first N selected cases."),
    label: str = typer.Option("", help="Label stored with the run."),
    mock: bool = typer.Option(False, "--mock", help="Force the offline scripted provider."),
    strict: bool = typer.Option(False, "--strict", help="Exit with code 1 if any code check fails."),
) -> None:
    """Run the test pack against the reference agent.

    Exit codes: 0 finished, 1 a code check failed (with --strict), 2 the run could not finish.
    """
    svc = _services(mock)
    try:
        pack = svc.pack()
    except PackError as exc:
        _echo(f"Invalid test pack: {exc}")
        raise typer.Exit(2) from None
    cases = pack.select([c for c in categories.split(",") if c] or None)
    if limit:
        cases = cases[:limit]
    try:
        config = svc.run_config(
            faults=[f for f in faults.split(",") if f], judge=judge, agent_model=model or None, label=label or None
        )
    except ValueError as exc:
        _echo(str(exc))
        raise typer.Exit(2) from None
    result = svc.runner.run(config, cases, pack.hash)
    print_summary(svc, result)
    b = svc.guard.status()
    _echo(f"\nBudget: spent ${b['spent_usd']:.4f} of ${b['budget_usd']:.2f}")
    if result["status"] != "done":
        raise typer.Exit(2)
    if strict and summarise(svc.store, result["id"])["deterministic"]["failed"]:
        raise typer.Exit(1)


@app.command()
def compare(base: str, candidate: str, mock: bool = typer.Option(False, "--mock")) -> None:
    """Compare two runs. Exit code 1 if a deterministic check regressed."""
    svc = _services(mock)
    try:
        report = compare_runs(svc.store, base, candidate)
    except KeyError:
        _echo("Run not found.")
        raise typer.Exit(2) from None
    if report["pack_mismatch"]:
        _echo("Warning: the two runs used different versions of the test pack.")
    for kind, title in (("deterministic", "Checked by code"), ("model", "Judged by AI (advisory)")):
        _echo(f"{title}: {len(report['regressions'][kind])} regressions, {len(report['fixes'][kind])} fixes")
        for item in report["regressions"][kind]:
            _echo(f"  REGRESSION {item['case_id']}: {item['check']}")
    raise typer.Exit(1 if has_deterministic_regression(report) else 0)


@app.command()
def budget() -> None:
    """Show spend against the budget."""
    svc = _services(False)
    _echo(json.dumps(svc.guard.status(), indent=2))


@app.command()
def runs() -> None:
    """List stored runs."""
    svc = _services(False)
    for r in svc.store.list_runs():
        source = "MOCK" if r["simulated"] else "recorded" if r.get("origin") == "recorded" else "live"
        cost = f"${r['cost_usd']:.5f}" + (" (simulated)" if r["simulated"] else "")
        _echo(
            f"{r['id']}  {r['status']:9} {source:8} {r['agent_model']:16} faults={','.join(r['faults']) or '-'}  {cost}  {r['label'] or ''}"
        )


@app.command()
def models() -> None:
    """List models the account can use that have an entry in the price table."""
    svc = _services(False)
    if not svc.settings.live:
        _echo("Mock mode: no model list is available because no paid call can be made.")
        return
    available = set(svc.provider.list_models())  # type: ignore[attr-defined]
    for name in svc.guard.prices.models():
        if not name.startswith("mock-"):
            _echo(f"{name:16} {'available' if name in available else 'NOT available'}")


@app.command()
def experiment(
    name: str = typer.Argument(..., help="faults, calibrate, stability or models."),
    mock: bool = typer.Option(False, "--mock"),
    yes: bool = typer.Option(False, "--yes", help="Skip the cost confirmation."),
    n: int = typer.Option(0, help="Override the number of items (calibrate) or runs (stability)."),
    judge_model: str = typer.Option("", help="Judge model for calibrate."),
) -> None:
    """Run an evaluation experiment and write its results to results/."""
    from agentgauge.experiments import EXPERIMENTS

    if name not in EXPERIMENTS:
        _echo(f"Unknown experiment. Choose from: {', '.join(EXPERIMENTS)}")
        raise typer.Exit(2)
    svc = _services(mock)
    try:
        path = EXPERIMENTS[name](svc, confirm=not yes, n=n, judge_model=judge_model or None, echo=_echo)
    except BudgetExceeded as exc:
        _echo(str(exc))
        raise typer.Exit(2) from None
    _echo(f"Wrote {path}")


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the API and dashboard."""
    import uvicorn

    from agentgauge.api.app import create_app

    local = host in ("127.0.0.1", "localhost", "::1")
    if not local:
        _echo("Serving on a non-local address: read-only. Nothing can be started and no model call can be made.")
    elif get_settings().live:
        _echo("Live mode: runs started from this machine make paid calls, limited by the budget guard.")
    elif get_settings().live_switched_off:
        _echo(SWITCHED_OFF)
    else:
        _echo("MOCK MODE: no API key is set. New runs use a scripted stand-in, not a real model.")
    uvicorn.run(create_app(local_interactive=local, read_only=not local), host=host, port=port)


@app.command("export-runs")
def export_runs_command(
    run_ids: list[str] = typer.Argument(..., help="Finished live runs to record."),
    out: str = typer.Option("", help="Output file. Default: results/recorded_runs.json"),
) -> None:
    """Record finished live runs so they can be inspected later without an API key."""
    from pathlib import Path

    from agentgauge.recorded import FILE_NAME, export_runs

    svc = _services(False)
    path = Path(out) if out else svc.settings.results_dir / FILE_NAME
    try:
        count = export_runs(svc.store, run_ids, path)
    except ValueError as exc:
        _echo(str(exc))
        raise typer.Exit(2) from None
    _echo(f"Recorded {count} runs in {path}")


if __name__ == "__main__":
    app()
