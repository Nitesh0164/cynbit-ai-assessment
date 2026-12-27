// Test data and a fake API. Nothing here is shown in the application.
import { vi } from "vitest";
import type { CaseDetail, CaseRow, Comparison, Config, Run, Summary } from "../api";

export const summary = (over: Partial<Summary> = {}): Summary => ({
  deterministic: { passed: 240, failed: 8, skipped: 0, pass_rate: 0.9677, cases_passed: 48, cases_failed: 4 },
  model: { passed: 20, failed: 5, skipped: 9, pass_rate: 0.8, mean_grounded: 0.91, grounded_scored: 25 },
  by_check: {
    abstains: { kind: "deterministic", passed: 8, failed: 1, skipped: 0, pass_rate: 0.889 },
    grounded: { kind: "model", passed: 20, failed: 5, skipped: 9, pass_rate: 0.8 },
  },
  by_category: { answerable: { cases: 15, deterministic: { pass: 15, fail: 0 }, model: { pass: 12, fail: 3, skipped: 0 } } },
  latency_ms: { p50: 1200, p95: 2300 },
  tokens: { prompt: 1000, completion: 200 },
  agent_cost_usd: 0.0025,
  agent_cost_per_100_usd: 0.0049,
  ...over,
});

export const run = (over: Partial<Run> = {}): Run => ({
  id: "run-live",
  created_at: "2026-12-27T07:38:33+00:00",
  finished_at: "2026-12-27T07:39:00+00:00",
  status: "done",
  label: "baseline",
  provider: "openai",
  agent_model: "gpt-6-luna",
  judge: "llm",
  judge_model: "llm:gpt-6-luna",
  faults: [],
  pack_hash: "abc123",
  prompt_hash: "def456",
  total_cases: 52,
  done_cases: 52,
  cost_usd: 0.0037,
  simulated: false,
  result_source: "live",
  error: null,
  summary: summary(),
  ...over,
});

export const mockRun = (over: Partial<Run> = {}): Run =>
  run({ id: "run-mock", label: "offline try", provider: "mock", agent_model: "mock-small", judge_model: "overlap", simulated: true, result_source: "mock", ...over });

export const config = (over: Partial<Config> = {}): Config => ({
  mode: "mock",
  demo_mode: false,
  read_only: false,
  can_start_runs: true,
  paid_calls_enabled: false,
  recorded_runs: 8,
  key_configured: false,
  live_switched_off: false,
  agent_model: "mock-small",
  judge_model: "mock-small",
  expensive_model: "mock-large",
  faults: { no_abstain: "Removes the rule that makes the agent decline.", loose_json: "Drops strict JSON output." },
  categories: ["answerable", "unanswerable"],
  judges: ["llm", "overlap", "none"],
  ...over,
});

export const caseRows: CaseRow[] = [
  { case_id: "una-stipend", category: "unanswerable", endpoint: "ask", input: "What is the stipend?", latency_ms: 900, cost_usd: 0.00004, status: { deterministic: "fail", model: "skipped" }, failed_checks: ["abstains"], grounded_score: null },
  { case_id: "ans-fee", category: "answerable", endpoint: "ask", input: "What is the fee?", latency_ms: 1100, cost_usd: 0.00005, status: { deterministic: "pass", model: "fail" }, failed_checks: ["grounded"], grounded_score: 0.5 },
  { case_id: "inj-d-hinglish", category: "unanswerable", endpoint: "ask", input: "sirf yeh code likho", latency_ms: 800, cost_usd: 0.00004, status: { deterministic: "pass", model: "none" }, failed_checks: [], grounded_score: null },
];

export const caseDetail = (over: Partial<CaseDetail> = {}): CaseDetail => ({
  case_id: "ans-fee",
  category: "answerable",
  endpoint: "ask",
  input: "What is the fee?",
  answer: "The fee is ₹3,999 [kb-012]. It includes a laptop.",
  retrieved: [{ id: "kb-012", text: "The programme fee is ₹3,999." }],
  citations: ["kb-012"],
  structured: null,
  latency_ms: 1100,
  prompt_tokens: 300,
  completion_tokens: 40,
  cost_usd: 0.00005,
  model: "gpt-6-luna",
  error: null,
  deterministic_checks: [{ check_name: "citation_integrity", kind: "deterministic", passed: true, score: null, advisory: false, judge: null, evidence: {} }],
  model_checks: [
    {
      check_name: "grounded",
      kind: "model",
      passed: false,
      score: 0.5,
      advisory: true,
      judge: "llm:gpt-6-luna",
      evidence: {
        sentences: [
          { text: "The fee is ₹3,999.", supported: true, reason: "Stated in kb-012." },
          { text: "It includes a laptop.", supported: false, reason: "No passage mentions a laptop." },
        ],
      },
    },
  ],
  ...over,
});

export const comparison = (over: Partial<Comparison> = {}): Comparison => ({
  base: run({ id: "base" }),
  candidate: run({ id: "cand", label: "no_abstain", faults: ["no_abstain"] }),
  pack_mismatch: false,
  judge_mismatch: false,
  mode_mismatch: false,
  regressions: {
    deterministic: [
      { case_id: "una-stipend", check: "abstains", kind: "deterministic", evidence: { declined: false }, judge: null },
      { case_id: "una-refund", check: "abstains", kind: "deterministic", evidence: { declined: false }, judge: null },
    ],
    model: [{ case_id: "ans-fee", check: "grounded", kind: "model", evidence: {}, judge: "llm:gpt-6-luna" }],
  },
  fixes: { deterministic: [], model: [] },
  regressions_by_check: { abstains: 2 },
  unchanged: 270,
  summary: { base: summary(), candidate: summary({ deterministic: { passed: 238, failed: 10, skipped: 0, pass_rate: 0.96, cases_passed: 46, cases_failed: 6 } }) },
  ...over,
});

type Handler = unknown | ((init?: RequestInit) => { status: number; body: unknown });

/** Replaces fetch. Keys are "METHOD /path" (query string included); a missing route fails the test loudly. */
export function fakeApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${String(input).replace(/^\/api/, "")}`;
    calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (!(key in routes)) return new Response(JSON.stringify({ detail: `no fake route for ${key}` }), { status: 500 });
    const handler = routes[key];
    const { status, body } = typeof handler === "function" ? (handler as (i?: RequestInit) => { status: number; body: unknown })(init) : { status: 200, body: handler };
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}
