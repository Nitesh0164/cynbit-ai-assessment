import re
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentgauge.api.app import create_app
from agentgauge.config import Settings
from agentgauge.services import build_services
from agentgauge.store import Store

ROOT = Path(__file__).resolve().parents[1]
FAKE_KEY = "sk-test-0123456789abcdefghijklmnopqrstuv"


@pytest.fixture
def client(svc) -> TestClient:
    return TestClient(create_app(svc))


def wait_done(client: TestClient, run_id: str) -> dict:
    for _ in range(200):
        run = client.get(f"/api/runs/{run_id}").json()
        if run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def test_health_and_config(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    config = client.get("/api/config").json()
    assert config["mode"] == "mock" and "no_abstain" in config["faults"]


def test_run_lifecycle_and_compare(client):
    started = client.post("/api/runs", json={"judge": "overlap", "categories": ["structured"]})
    assert started.status_code == 202
    base = wait_done(client, started.json()["run_id"])
    assert base["status"] == "done" and base["done_cases"] == base["total_cases"] == 8
    faulty = client.post("/api/runs", json={"judge": "overlap", "categories": ["structured"], "faults": ["loose_json"]})
    cand = wait_done(client, faulty.json()["run_id"])
    report = client.get("/api/compare", params={"base": base["id"], "candidate": cand["id"]}).json()
    assert len(report["regressions"]["deterministic"]) > 0
    rows = client.get(f"/api/runs/{cand['id']}/cases").json()["cases"]
    assert any(r["status"]["deterministic"] == "fail" for r in rows)
    detail = client.get(f"/api/runs/{cand['id']}/cases/{rows[0]['case_id']}").json()
    assert all(c["kind"] == "deterministic" for c in detail["deterministic_checks"])
    assert all(c["kind"] == "model" for c in detail["model_checks"])


def test_bad_requests(client):
    assert client.post("/api/runs", json={"faults": ["nope"]}).status_code == 422
    assert client.post("/api/runs", json={"judge": "magic"}).status_code == 422
    assert client.get("/api/runs/does-not-exist").status_code == 404
    assert client.get("/api/experiments/..%2f..%2fsecrets").status_code == 404
    assert client.post("/api/agent/ask", json={"question": ""}).status_code == 422


def test_agent_endpoints(client):
    answer = client.post("/api/agent/ask", json={"question": "How much does the BitElevate programme cost?"}).json()
    assert "3,999" in answer["answer"] and answer["citations"] == ["kb-012"]
    triage = client.post("/api/agent/triage", json={"message": "I paid twice, refund one payment today"}).json()
    assert triage["structured"]["category"] == "billing"


def test_demo_mode_is_read_only(tmp_path):
    settings = Settings(demo_mode=True, results_dir=tmp_path, frontend_dist=tmp_path / "dist")
    client = TestClient(create_app(build_services(settings, Store(":memory:"))))
    assert client.get("/api/config").json()["mode"] == "mock"
    assert client.post("/api/runs", json={}).status_code == 403
    assert client.post("/api/agent/ask", json={"question": "hi there"}).status_code == 403


def test_key_never_appears_in_api_output_or_repr(tmp_path):
    settings = Settings(openai_api_key=FAKE_KEY, force_mock=True, results_dir=tmp_path, frontend_dist=tmp_path / "dist")
    assert FAKE_KEY not in repr(settings) and FAKE_KEY not in str(settings.model_dump())
    client = TestClient(create_app(build_services(settings, Store(":memory:"))))
    for path in ("/api/config", "/api/budget", "/api/runs", "/api/cases", "/api/health"):
        assert FAKE_KEY not in client.get(path).text
    assert client.get("/api/config").json()["key_configured"] is True


def test_no_secret_shaped_strings_in_tracked_files():
    listed = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=False)
    if listed.returncode != 0:
        pytest.skip("not a git checkout")
    pattern = re.compile(r"sk-(?:proj-)?[A-Za-z0-9_\-]{32,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}")
    assert ".env" not in listed.stdout.split()
    for name in listed.stdout.split("\n"):
        path = ROOT / name
        if not name or not path.is_file() or path.suffix in (".png", ".jpg", ".ico", ".lock"):
            continue
        for match in pattern.findall(path.read_text(encoding="utf-8", errors="ignore")):
            assert match == FAKE_KEY, f"secret-shaped string in {name}"


def test_live_mode_refuses_paid_calls_from_a_remote_browser(tmp_path):
    settings = Settings(
        openai_api_key=FAKE_KEY,
        openai_model="mock-small",
        allow_paid_calls=True,
        force_mock=False,  # explicit, so FORCE_MOCK in the environment (as in CI) cannot change the premise
        demo_mode=False,
        results_dir=tmp_path,
        frontend_dist=tmp_path / "dist",
    )
    assert settings.live
    services = build_services(settings.model_copy(update={"force_mock": True}), Store(":memory:"))
    services.settings = settings  # live settings, but the provider stays the offline mock
    app = create_app(services, local_interactive=True)
    remote = TestClient(app, client=("203.0.113.9", 50000))
    assert remote.post("/api/runs", json={"judge": "none"}).status_code == 403
    assert remote.post("/api/agent/ask", json={"question": "What is the fee?"}).status_code == 403
    assert remote.get("/api/runs").status_code == 200
    local = TestClient(app, client=("127.0.0.1", 50000))
    question = {"question": "How much does the BitElevate programme cost?"}
    assert local.post("/api/agent/ask", json=question).status_code == 200
    # Behind a reverse proxy every client looks local, so proxy headers and foreign origins are refused too.
    for headers in (
        {"X-Forwarded-For": "203.0.113.9"},
        {"Forwarded": "for=203.0.113.9"},
        {"Via": "1.1 proxy"},
        {"Origin": "https://evil.example"},
        {"Sec-Fetch-Site": "cross-site"},
    ):
        assert local.post("/api/agent/ask", json=question, headers=headers).status_code == 403, headers
        assert local.post("/api/runs", json={"judge": "none"}, headers=headers).status_code == 403, headers
    assert local.post("/api/agent/ask", json=question, headers={"Origin": "http://127.0.0.1:8000"}).status_code == 200
    config = local.get("/api/config").json()
    assert config["paid_calls_enabled"] is True and config["can_start_runs"] is True

    # An application created any other way cannot spend money, even for a local client.
    default = TestClient(create_app(services), client=("127.0.0.1", 50000))
    assert default.post("/api/agent/ask", json=question).status_code == 403
    assert default.post("/api/runs", json={"judge": "none"}).status_code == 403
    config = default.get("/api/config").json()
    assert config["paid_calls_enabled"] is False and config["can_start_runs"] is False
    assert default.get("/api/runs").status_code == 200

    # A server bound to a public address is read-only whatever the mode.
    public = TestClient(create_app(services, read_only=True), client=("127.0.0.1", 50000))
    assert public.post("/api/runs", json={"judge": "none"}).status_code == 403
    assert public.get("/api/config").json()["read_only"] is True


def test_cli_exit_codes(tmp_path, monkeypatch):
    from typer.testing import CliRunner

    from agentgauge import cli

    monkeypatch.setattr(cli, "_services", lambda mock: build_services(Settings(force_mock=True), Store(":memory:")))
    runner = CliRunner()
    assert runner.invoke(cli.app, ["run", "--mock", "--judge", "none", "--categories", "structured"]).exit_code == 0
    # The scripted mock fails known robustness cases, so --strict must report it.
    assert (
        runner.invoke(cli.app, ["run", "--mock", "--judge", "none", "--categories", "robustness", "--strict"]).exit_code
        == 1
    )


def test_interrupted_runs_are_closed_at_startup_and_headers_are_set(svc):
    pack = svc.pack()
    run_id = svc.runner.create(svc.run_config(judge="none"), pack.cases[:1], pack.hash)
    svc.store.update_run(run_id, status="running")
    client = TestClient(create_app(svc))
    run = client.get(f"/api/runs/{run_id}")
    assert run.json()["status"] == "failed" and "Interrupted" in run.json()["error"]
    assert run.headers["x-content-type-options"] == "nosniff" and run.headers["cache-control"] == "no-store"
