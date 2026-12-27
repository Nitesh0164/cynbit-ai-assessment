import pytest

from agentgauge.config import Settings
from agentgauge.services import Services, build_services
from agentgauge.store import Store


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(force_mock=True, results_dir=tmp_path / "results", frontend_dist=tmp_path / "dist")


@pytest.fixture
def svc(settings) -> Services:
    return build_services(settings, Store(":memory:"))


@pytest.fixture(scope="session")
def mock_runs():
    """One baseline run and one run per fault, shared by the slower tests."""
    services = build_services(Settings(force_mock=True), Store(":memory:"))
    pack = services.pack()
    runs = {"baseline": services.runner.run(services.run_config(judge="overlap"), pack.cases, pack.hash)}
    for fault in ("no_retrieval", "no_abstain", "no_injection_defence", "loose_json", "expensive_model"):
        runs[fault] = services.runner.run(services.run_config(faults=[fault], judge="overlap"), pack.cases, pack.hash)
    return services, runs
