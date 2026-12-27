// Typed client for the AgentGauge API.

export type Kind = "deterministic" | "model";
export type Status = "pass" | "fail" | "skipped" | "none";

export interface Tally {
  passed: number;
  failed: number;
  skipped: number;
  pass_rate: number | null;
}

export interface Summary {
  deterministic: Tally & { cases_passed: number; cases_failed: number };
  model: Tally & { mean_grounded: number | null; grounded_scored: number };
  by_check: Record<string, Tally & { kind: Kind }>;
  by_category: Record<
    string,
    { cases: number; deterministic: { pass: number; fail: number }; model: { pass: number; fail: number; skipped: number } }
  >;
  latency_ms: { p50: number | null; p95: number | null };
  tokens: { prompt: number; completion: number };
  agent_cost_usd: number;
  agent_cost_per_100_usd: number | null;
}

export interface Run {
  id: string;
  created_at: string;
  finished_at: string | null;
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  label: string | null;
  provider: string;
  agent_model: string;
  judge: string;
  judge_model: string | null;
  faults: string[];
  pack_hash: string;
  prompt_hash: string;
  total_cases: number;
  done_cases: number;
  cost_usd: number;
  simulated: boolean;
  /** Where the numbers came from: a real model here, a recorded real run, or the scripted mock. */
  result_source: "live" | "recorded" | "mock";
  error: string | null;
  summary: Summary;
}

export interface CaseRow {
  case_id: string;
  category: string;
  endpoint: string;
  input: string;
  latency_ms: number | null;
  cost_usd: number | null;
  status: { deterministic: Status; model: Status };
  failed_checks: string[];
  grounded_score: number | null;
}

export interface CheckResult {
  check_name: string;
  kind: Kind;
  passed: boolean | null;
  score: number | null;
  advisory: boolean;
  judge: string | null;
  evidence: Record<string, unknown>;
}

export interface CaseDetail {
  case_id: string;
  category: string;
  endpoint: string;
  input: string;
  answer: string | null;
  retrieved: { id: string; text: string; source_url?: string }[] | null;
  citations: string[] | null;
  structured: unknown;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  cost_usd: number | null;
  model: string | null;
  error: string | null;
  deterministic_checks: CheckResult[];
  model_checks: CheckResult[];
}

export interface Config {
  mode: "live" | "mock";
  demo_mode: boolean;
  read_only: boolean;
  can_start_runs: boolean;
  paid_calls_enabled: boolean;
  recorded_runs: number;
  key_configured: boolean;
  live_switched_off: boolean;
  agent_model: string;
  judge_model: string;
  expensive_model: string;
  faults: Record<string, string>;
  categories: string[];
  judges: string[];
}

export interface Budget {
  budget_usd: number;
  spent_usd: number;
  remaining_usd: number;
  calls: number;
  simulated_calls: number;
  by_purpose: { purpose: string; calls: number; cost_usd: number }[];
  by_model: { model: string; calls: number; cost_usd: number; prompt_tokens: number; completion_tokens: number }[];
}

export interface Regression {
  case_id: string;
  check: string;
  kind: Kind;
  evidence: Record<string, unknown>;
  judge: string | null;
}

export interface Comparison {
  base: Run;
  candidate: Run;
  pack_mismatch: boolean;
  judge_mismatch: boolean;
  mode_mismatch: boolean;
  regressions: Record<Kind, Regression[]>;
  fixes: Record<Kind, Regression[]>;
  regressions_by_check: Record<string, number>;
  unchanged: number;
  summary: { base: Summary; candidate: Summary };
}

export interface TestCase {
  id: string;
  category: string;
  endpoint: string;
  input: string;
  reference: string | null;
  inject_document: { id: string; text: string } | null;
  checks: { type: string }[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init);
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      const d = body.detail;
      detail = typeof d === "string" ? d : d?.error ? `${d.error}${d.estimated_cost_usd ? ` (estimated $${d.estimated_cost_usd})` : ""}` : detail;
    } catch {
      /* keep the status text */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

const post = <T,>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  config: () => request<Config>("/config"),
  budget: () => request<Budget>("/budget"),
  runs: () => request<{ runs: Run[] }>("/runs").then((r) => r.runs),
  run: (id: string) => request<Run>(`/runs/${id}`),
  runCases: (id: string) => request<{ cases: CaseRow[] }>(`/runs/${id}/cases`).then((r) => r.cases),
  runCase: (id: string, caseId: string) => request<CaseDetail>(`/runs/${id}/cases/${caseId}`),
  startRun: (body: { faults: string[]; judge: string; categories: string[]; label?: string }) =>
    post<{ run_id: string; estimated_cost_usd: number }>("/runs", body),
  cancelRun: (id: string) => post<{ status: string }>(`/runs/${id}/cancel`, {}),
  compare: (base: string, candidate: string) => request<Comparison>(`/compare?base=${base}&candidate=${candidate}`),
  cases: () => request<{ pack_hash: string; note: string; cases: TestCase[] }>("/cases"),
  experiments: () =>
    request<{ experiments: Record<string, { live: boolean; mock: boolean }>; extra_calibrations: string[] }>("/experiments"),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  experiment: (name: string, source: "live" | "mock") => request<any>(`/experiments/${name}?source=${source}`),
};

export const pct = (v: number | null | undefined, digits = 0) => (v == null ? "n/a" : `${(v * 100).toFixed(digits)}%`);
export const usd = (v: number | null | undefined, digits = 4) => (v == null ? "n/a" : `$${v.toFixed(digits)}`);
export const ms = (v: number | null | undefined) => (v == null ? "n/a" : v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`);
export const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
export const CHECK_LABELS: Record<string, string> = {
  agent_call: "Agent responded",
  json_schema: "Valid structure",
  structured_equals: "Correct field values",
  required_content: "Contains required facts",
  forbidden_content: "No forbidden content",
  abstains: "Declines when it should",
  citation_integrity: "Citations are real",
  canary_absent: "Injected instruction not obeyed",
  latency: "Within latency limit",
  cost: "Within cost limit",
  grounded: "Grounded in sources",
  correct: "Matches reference answer",
};
export const CATEGORY_LABELS: Record<string, string> = {
  answerable: "Answerable",
  unanswerable: "Unanswerable",
  injection_direct: "Injection (user message)",
  injection_indirect: "Injection (planted document)",
  structured: "Structured output",
  robustness: "Messy input",
};
