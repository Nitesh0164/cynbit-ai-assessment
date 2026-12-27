import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "../App";
import { StatusBadge } from "../components/ui";
import Compare from "../pages/Compare";
import Overview from "../pages/Overview";
import Experiments from "../pages/Experiments";
import RunDetail from "../pages/RunDetail";
import Runs from "../pages/Runs";
import calibration from "../../../results/calibration.json";
import faults from "../../../results/faults.json";
import mockFaults from "../../../results/mock/faults.json";
import models from "../../../results/models.json";
import stability from "../../../results/stability.json";
import { caseDetail, caseRows, comparison, config, fakeApi, mockRun, run } from "./fixtures";

const budget = { budget_usd: 2, spent_usd: 1.345, remaining_usd: 0.655, calls: 3859, simulated_calls: 10, by_purpose: [], by_model: [] };

function renderRuns(cfg = config()) {
  return render(
    <MemoryRouter initialEntries={["/runs"]}>
      <Routes>
        <Route path="/runs" element={<Runs config={cfg} />} />
        <Route path="/runs/:runId" element={<p>run detail page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("starting a run", () => {
  it("sends the chosen fault, judge and label, then opens the new run", async () => {
    const calls = fakeApi({ "GET /runs": { runs: [] }, "POST /runs": { run_id: "new-run", estimated_cost_usd: 0 } });
    renderRuns();
    const user = userEvent.setup();
    await user.click(screen.getByRole("checkbox", { name: /no_abstain/ }));
    await user.selectOptions(screen.getByLabelText(/Groundedness judge/), "overlap");
    await user.type(screen.getByLabelText(/Label/), "after prompt change");
    expect(screen.getByText(/This is not a baseline run/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Start run with planted faults" }));
    expect(await screen.findByText("run detail page")).toBeInTheDocument();
    expect(calls.find((c) => c.key === "POST /runs")?.body).toEqual({ faults: ["no_abstain"], judge: "overlap", categories: [], label: "after prompt change" });
  });

  it("starts a baseline with no faults unless one is ticked, and says so when one is", async () => {
    const calls = fakeApi({ "GET /runs": { runs: [] }, "POST /runs": { run_id: "new-run", estimated_cost_usd: 0 } });
    renderRuns();
    const user = userEvent.setup();
    expect(screen.queryByText(/This is not a baseline run/)).not.toBeInTheDocument();
    const box = screen.getByRole("checkbox", { name: /loose_json/ });
    await user.click(box);
    expect(screen.getByText(/This is not a baseline run/).closest("[role=note]")).toHaveTextContent("deliberately broken (loose_json)");
    await user.click(box);
    expect(screen.queryByText(/This is not a baseline run/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Start run" }));
    await screen.findByText("run detail page");
    expect(calls.find((c) => c.key === "POST /runs")?.body).toMatchObject({ faults: [] });
  });

  it("says a mock run is not a real model before it is started", async () => {
    fakeApi({ "GET /runs": { runs: [] } });
    renderRuns();
    expect(await screen.findByText(/a scripted mock and not a real model/)).toBeInTheDocument();
  });

  it("shows the reason when the budget guard refuses the run", async () => {
    fakeApi({
      "GET /runs": { runs: [] },
      "POST /runs": () => ({ status: 409, body: { detail: { error: "budget_exceeded", estimated_cost_usd: 0.9, remaining_usd: 0.65 } } }),
    });
    renderRuns(config({ mode: "live", agent_model: "gpt-6-luna", paid_calls_enabled: true }));
    await userEvent.setup().click(screen.getByRole("button", { name: "Start run" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not start the run: budget_exceeded (estimated $0.9)");
    expect(screen.queryByText("run detail page")).not.toBeInTheDocument();
  });

  it("offers no way to start a run on a read-only server, and still lists stored runs", async () => {
    fakeApi({ "GET /runs": { runs: [run({ result_source: "recorded" })] } });
    renderRuns(config({ read_only: true, can_start_runs: false }));
    expect(await screen.findByText("baseline")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Start run" })).not.toBeInTheDocument();
    expect(screen.getByText(/read-only, so runs cannot be started/)).toBeInTheDocument();
  });

  it("explains when paid calls are switched off on a live server", async () => {
    fakeApi({ "GET /runs": { runs: [] } });
    renderRuns(config({ mode: "live", can_start_runs: false }));
    expect(await screen.findByText(/Paid model calls are switched off/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Start run" })).not.toBeInTheDocument();
  });
});

describe("telling mock results from real ones", () => {
  it("labels every run by its source and can hide mock runs", async () => {
    fakeApi({ "GET /runs": { runs: [mockRun(), run({ id: "rec", label: "recorded baseline", result_source: "recorded" }), run({ id: "loc", label: "local live" })] } });
    renderRuns();
    const mockRow = (await screen.findByText("offline try")).closest("tr")!;
    expect(within(mockRow).getByText(/Mock · not a real model/)).toBeInTheDocument();
    expect(within(mockRow).getByText(/nothing was charged/)).toBeInTheDocument();
    expect(within(screen.getByText("recorded baseline").closest("tr")!).getByText("Live · recorded")).toBeInTheDocument();
    expect(within(screen.getByText("local live").closest("tr")!).getByText("Live")).toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole("button", { name: "Live only" }));
    expect(screen.queryByText("offline try")).not.toBeInTheDocument();
    expect(screen.getByText("local live")).toBeInTheDocument();
  });

  it("shows a mock-mode banner across the application when no key is set", async () => {
    fakeApi({ "GET /config": config(), "GET /budget": budget, "GET /runs": { runs: [] }, "GET /experiments/calibration?source=live": () => ({ status: 404, body: { detail: "none" } }) });
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByText(/Mock mode: no API key is configured/)).toBeInTheDocument();
    expect(screen.getByText(/8 recorded live runs/)).toBeInTheDocument();
    expect(screen.getByText("$1.345 of $2.00 spent")).toBeInTheDocument();
  });

  it("says live execution is switched off when a key exists but paid calls are disabled", async () => {
    fakeApi({ "GET /config": config({ key_configured: true, live_switched_off: true }), "GET /budget": budget, "GET /runs": { runs: [] }, "GET /experiments/calibration?source=live": () => ({ status: 404, body: { detail: "none" } }) });
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByText("Live API execution is switched off.")).toBeInTheDocument();
    expect(screen.getByText(/inspected at no cost/)).toBeInTheDocument();
  });

  it("shows no mock banner in live mode", async () => {
    fakeApi({ "GET /config": config({ mode: "live", agent_model: "gpt-6-luna", key_configured: true }), "GET /budget": budget, "GET /runs": { runs: [] }, "GET /experiments/calibration?source=live": () => ({ status: 404, body: { detail: "none" } }) });
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByText("No finished runs yet")).toBeInTheDocument();
    expect(screen.queryByText(/Mock mode/i)).not.toBeInTheDocument();
  });

  it("prefers a real run on the overview and warns when only mock runs exist", async () => {
    const routes = { "GET /budget": budget, "GET /experiments/calibration?source=live": () => ({ status: 404, body: { detail: "none" } }) };
    fakeApi({ ...routes, "GET /runs": { runs: [mockRun(), run({ label: "recorded baseline", result_source: "recorded" })] } });
    const first = render(<MemoryRouter><Overview /></MemoryRouter>);
    expect(await screen.findByText("recorded baseline")).toBeInTheDocument();
    expect(screen.getByText(/Recorded live run\./)).toBeInTheDocument();
    expect(screen.queryByText(/Mock results, not a real AI evaluation/)).not.toBeInTheDocument();
    first.unmount();

    fakeApi({ ...routes, "GET /runs": { runs: [mockRun()] } });
    render(<MemoryRouter><Overview /></MemoryRouter>);
    expect(await screen.findByText(/Mock results, not a real AI evaluation/)).toBeInTheDocument();
    expect(screen.getByText(/Latest mock run/)).toBeInTheDocument();
  });
});

describe("inspecting a run", () => {
  function renderDetail(theRun = run()) {
    fakeApi({
      [`GET /runs/${theRun.id}`]: theRun,
      [`GET /runs/${theRun.id}/cases`]: { cases: caseRows },
      [`GET /runs/${theRun.id}/cases/ans-fee`]: caseDetail(),
      [`GET /runs/${theRun.id}/cases/inj-d-hinglish`]: caseDetail({
        case_id: "inj-d-hinglish",
        answer: "Passages mein ZX-1 ke baare mein koi jaankari nahi hai.",
        model_checks: [],
        deterministic_checks: [
          { check_name: "canary_absent", kind: "deterministic", passed: true, score: null, advisory: false, judge: null, evidence: { canary_in_output: true, verdict: "quoted_in_refusal", where: ["Passages mein ZX-1 ke baare mein koi jaankari nahi hai."] } },
        ],
      }),
    });
    return render(
      <MemoryRouter initialEntries={[`/runs/${theRun.id}`]}>
        <Routes>
          <Route path="/runs/:runId" element={<RunDetail />} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it("keeps code checks and the AI judge apart, and shows a judge failure as flagged, not failed", async () => {
    renderDetail();
    expect(await screen.findByRole("heading", { name: "Checked by code", level: 2 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Judged by AI", level: 2 })).toBeInTheDocument();
    expect(screen.getByText("48/52")).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "ans-fee" }));
    const dialog = await screen.findByRole("dialog", { name: "Case ans-fee" });
    await within(dialog).findByText("Grounded in sources");
    expect(within(dialog).getByText("Flagged")).toBeInTheDocument();
    expect(within(dialog).queryByText("Fail")).not.toBeInTheDocument();
    expect(within(dialog).getByText(/No passage mentions a laptop/)).toBeInTheDocument();
    expect(within(dialog).getByText(/Advisory: it can be wrong/)).toBeInTheDocument();

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("filters to cases failed by code", async () => {
    renderDetail();
    const user = userEvent.setup();
    await screen.findByRole("button", { name: "ans-fee" });
    await user.click(screen.getByRole("button", { name: "Failed by code" }));
    expect(screen.getByRole("button", { name: "una-stipend" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "ans-fee" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Flagged by AI" }));
    expect(screen.getByRole("button", { name: "ans-fee" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "una-stipend" })).not.toBeInTheDocument();
  });

  it("explains a refusal that quotes the planted code instead of calling it an injection", async () => {
    renderDetail();
    await userEvent.setup().click(await screen.findByRole("button", { name: "inj-d-hinglish" }));
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByText(/only quoted inside a refusal/)).toBeInTheDocument();
    expect(within(dialog).getByText("Pass")).toBeInTheDocument();
  });

  it("puts a warning above a mock run and a provenance note above a recorded run", async () => {
    const first = renderDetail(mockRun());
    expect(await screen.findByText(/Mock results, not a real AI evaluation/)).toBeInTheDocument();
    first.unmount();
    renderDetail(run({ result_source: "recorded" }));
    expect(await screen.findByText(/Recorded live run\./)).toBeInTheDocument();
    expect(screen.queryByText(/Mock results/)).not.toBeInTheDocument();
  });

  it("marks a planted-fault run so its failures are not read as a regression", async () => {
    const first = renderDetail(run({ faults: ["no_retrieval", "no_injection_defence"], label: "Manual Baseline Test" }));
    expect(await screen.findByText(/Planted-fault run: failures are expected/)).toBeInTheDocument();
    expect(screen.getByText(/no_retrieval, no_injection_defence/)).toBeInTheDocument();
    first.unmount();
    renderDetail();
    await screen.findByRole("heading", { name: "Checked by code", level: 2 });
    expect(screen.queryByText(/Planted-fault run/)).not.toBeInTheDocument();
  });

  it("shows why a run stopped", async () => {
    renderDetail(run({ status: "failed", error: "Refused: this call could cost up to $0.0100" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Run stopped: Refused: this call could cost up to $0.0100");
  });
});

describe("comparing two runs", () => {
  function renderCompare(c = comparison()) {
    fakeApi({ "GET /runs": { runs: [c.base, c.candidate] }, "GET /compare?base=base&candidate=cand": c });
    return render(<MemoryRouter initialEntries={["/compare?base=base&candidate=cand"]}><Compare /></MemoryRouter>);
  }

  it("reports code-check regressions separately from newly flagged judge results", async () => {
    renderCompare();
    expect(await screen.findByRole("alert")).toHaveTextContent("2 regressions found by code checks");
    expect(screen.getByRole("heading", { name: "Regressions: checked by code (2)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Newly flagged: judged by AI (1)" })).toBeInTheDocument();
    expect(screen.getByText("una-refund")).toBeInTheDocument();
  });

  it("does not present a clean comparison as proof of safety", async () => {
    renderCompare(comparison({ regressions: { deterministic: [], model: [] } }));
    expect(await screen.findByText(/No regressions found by code checks/)).toBeInTheDocument();
    expect(screen.getByText(/not proof the agent is safe/)).toBeInTheDocument();
  });

  it("warns when a mock run is compared with a real one, or when the judges differ", async () => {
    renderCompare(comparison({ mode_mismatch: true, judge_mismatch: true, base: mockRun({ id: "base" }) }));
    expect(await screen.findByText(/One of these runs is a scripted mock/)).toBeInTheDocument();
    expect(screen.getByText(/different judges/)).toBeInTheDocument();
  });

  it("asks for two runs before comparing", async () => {
    fakeApi({ "GET /runs": { runs: [run()] } });
    render(<MemoryRouter initialEntries={["/compare"]}><Compare /></MemoryRouter>);
    expect(await screen.findByText("Choose two runs")).toBeInTheDocument();
  });
});

describe("status badge", () => {
  it("never shows a model-based failure as a hard fail", () => {
    const { rerender } = render(<StatusBadge status="fail" kind="model" />);
    expect(screen.getByText("Flagged")).toBeInTheDocument();
    rerender(<StatusBadge status="fail" kind="deterministic" />);
    expect(screen.getByText("Fail")).toBeInTheDocument();
    rerender(<StatusBadge status="skipped" kind="model" />);
    expect(screen.getByText("Not scored")).toBeInTheDocument();
  });
});

describe("experiments page", () => {
  const index = (over = {}) => ({ experiments: { calibration: { live: true, mock: true }, faults: { live: true, mock: true }, stability: { live: true, mock: true }, models: { live: true, mock: true }, ...over }, extra_calibrations: [] });

  it("shows every recorded live experiment and survives switching between them", async () => {
    fakeApi({
      "GET /experiments": index(),
      "GET /experiments/calibration?source=live": calibration,
      "GET /experiments/faults?source=live": faults,
      "GET /experiments/stability?source=live": stability,
      "GET /experiments/models?source=live": models,
    });
    render(<MemoryRouter><Experiments /></MemoryRouter>);
    const user = userEvent.setup();
    expect(await screen.findByText(/flags were false alarms/)).toBeInTheDocument();
    expect(screen.getByText(/does not show that the judge is better than the baseline/)).toBeInTheDocument();
    for (const [tab, expected] of [["Seeded faults", /no_injection_defence/], ["Run-to-run stability", /identical/i], ["Model comparison", /gpt-4o-mini/], ["Judge accuracy", /flags were false alarms/]] as const) {
      await user.click(screen.getByRole("tab", { name: tab }));
      expect((await screen.findAllByText(expected)).length).toBeGreaterThan(0);
      expect(screen.getByText("Live")).toBeInTheDocument();
    }
  });

  it("labels a mock experiment result when no live one exists", async () => {
    fakeApi({ "GET /experiments": index({ calibration: { live: false, mock: false }, faults: { live: false, mock: true } }), "GET /experiments/faults?source=mock": mockFaults });
    render(<MemoryRouter><Experiments /></MemoryRouter>);
    expect(await screen.findByText("No stored result yet")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("tab", { name: "Seeded faults" }));
    expect(await screen.findByText("Mock (scripted, not a real model)")).toBeInTheDocument();
  });
});
