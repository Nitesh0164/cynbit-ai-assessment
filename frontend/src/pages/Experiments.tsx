/* eslint-disable @typescript-eslint/no-explicit-any */
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, CHECK_LABELS, ms, pct, usd } from "../api";
import { Card, Empty, Loading, Notice, PageHeader, Pill, Stat, useAsync } from "../components/ui";

const TABS = [
  { id: "calibration", label: "Judge accuracy" },
  { id: "faults", label: "Seeded faults" },
  { id: "stability", label: "Run-to-run stability" },
  { id: "models", label: "Model comparison" },
];

// Validated with the dataviz palette checker on a white surface. Grey marks the trivial baseline (context, not a series).
const SERIES = { judge: "#2563eb", overlap: "#b45309", trivial: "#94a3b8" };

function Provenance({ d }: { d: any }) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
      <Pill tone={String(d.mode).startsWith("mock") ? "warn" : "accent"}>{String(d.mode).startsWith("mock") ? "Mock (scripted, not a real model)" : "Live"}</Pill>
      <span>agent {d.agent_model}</span>
      <span>judge {d.judge ?? d.judge_model}</span>
      <span>generated {new Date(d.generated_at).toLocaleString()}</span>
    </div>
  );
}

const ci = (m: any, k: string) => (m[`${k}_ci95`] ? `95% CI ${pct(m[`${k}_ci95`][0])} to ${pct(m[`${k}_ci95`][1])}` : undefined);

function Calibration({ d }: { d: any }) {
  const j = d.held_out.llm_judge;
  const o = d.held_out.overlap_baseline;
  const t = d.held_out.flag_everything_baseline;
  const rows = ["precision", "recall", "f1"].map((k) => ({
    metric: { precision: "Precision", recall: "Recall", f1: "F1" }[k],
    "AI judge": Math.round(j[k] * 100),
    "Word-overlap baseline": Math.round(o[k] * 100),
    "Flag everything": Math.round(t[k] * 100),
  }));
  return (
    <div className="space-y-4">
      <Notice>
        <strong>
          On {j.n} held-out responses labelled by humans, the AI judge caught {j.tp} of {j.tp + j.fn} responses with unsupported content (recall {pct(j.recall)}) and {j.fp} of its{" "}
          {j.tp + j.fp} flags were false alarms (precision {pct(j.precision)}).
        </strong>{" "}
        It both misses some failures and raises many false alarms, so its verdicts are advisory and never decide pass or fail.
      </Notice>
      {d.judge_minus_baseline_f1 && (
        <Notice tone="warn">
          <strong>Judge against the word-overlap baseline:</strong> F1 difference {d.judge_minus_baseline_f1.difference > 0 ? "+" : ""}
          {d.judge_minus_baseline_f1.difference.toFixed(2)} (95% CI {d.judge_minus_baseline_f1.ci95[0].toFixed(2)} to {d.judge_minus_baseline_f1.ci95[1].toFixed(2)}).{" "}
          {d.judge_minus_baseline_f1.interval_excludes_zero
            ? "The interval excludes zero, so the difference is unlikely to be chance."
            : "The interval includes zero, so this sample does not show that the judge is better than the baseline."}
        </Notice>
      )}
      <Card className="grid grid-cols-2 gap-4 p-5 md:grid-cols-4">
        <Stat label="Judge precision" value={pct(j.precision)} hint={ci(j, "precision")} />
        <Stat label="Judge recall" value={pct(j.recall)} hint={ci(j, "recall")} />
        <Stat label="Judge F1" value={pct(j.f1)} hint={ci(j, "f1")} />
        <Stat label="Baseline F1" value={pct(o.f1)} hint={`word overlap, threshold ${o.threshold}`} />
      </Card>
      <Card className="p-5">
        <h3 className="text-sm font-semibold">Detecting unsupported content: judge against baselines (held-out set, %)</h3>
        <div className="mt-3 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={rows} barGap={2} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke="#e2e8f0" />
              <XAxis dataKey="metric" tickLine={false} axisLine={{ stroke: "#e2e8f0" }} tick={{ fill: "#475569", fontSize: 12 }} />
              <YAxis domain={[0, 100]} tickLine={false} axisLine={false} tick={{ fill: "#475569", fontSize: 12 }} width={32} />
              <Tooltip cursor={{ fill: "#f8fafc" }} formatter={(v) => `${v}%`} />
              <Legend itemSorter={null} formatter={(value) => <span style={{ color: "#0f172a", fontSize: 12 }}>{value}</span>} />
              <Bar dataKey="AI judge" fill={SERIES.judge} radius={[4, 4, 0, 0]} maxBarSize={36} />
              <Bar dataKey="Word-overlap baseline" fill={SERIES.overlap} radius={[4, 4, 0, 0]} maxBarSize={36} />
              <Bar dataKey="Flag everything" fill={SERIES.trivial} radius={[4, 4, 0, 0]} maxBarSize={36} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <tr>
                {["Method", "Precision", "Recall", "F1", "Caught", "Missed", "False alarms"].map((h) => (
                  <th key={h} scope="col" className="px-3 py-2 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line tabular-nums">
              {[
                ["AI judge", j],
                ...(d.held_out.llm_judge_strict_prompt ? [["AI judge, first (strict) prompt", d.held_out.llm_judge_strict_prompt]] : []),
                ["Word-overlap baseline", o],
                ["Flag everything", t],
              ].map(([name, m]: any) => (
                <tr key={name}>
                  <th scope="row" className="px-3 py-2 font-medium">{name}</th>
                  <td className="px-3 py-2">{pct(m.precision)}</td>
                  <td className="px-3 py-2">{pct(m.recall)}</td>
                  <td className="px-3 py-2">{pct(m.f1)}</td>
                  <td className="px-3 py-2">{m.tp}</td>
                  <td className="px-3 py-2">{m.fn}</td>
                  <td className="px-3 py-2">{m.fp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <h3 className="text-sm font-semibold">Data</h3>
          <dl className="mt-2 space-y-1.5 text-sm">
            {Object.entries(d.dataset as Record<string, unknown>).map(([k, v]) => (
              <div key={k} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-2 sm:grid-cols-[9rem_minmax(0,1fr)]">
                <dt className="text-muted">{k.replace(/_/g, " ")}</dt>
                <dd className="[overflow-wrap:anywhere]">{String(v)}</dd>
              </div>
            ))}
          </dl>
          <h3 className="mt-5 text-sm font-semibold">Recall by type of human label</h3>
          <ul className="mt-2 space-y-1 text-sm">
            {Object.entries(d.recall_by_human_label_type).map(([k, v]: any) => (
              <li key={k} className="flex justify-between gap-3">
                <span>{k}</span>
                <span className="tabular-nums text-muted">{v.flagged_by_judge} of {v.responses} flagged</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card className="p-5">
          <h3 className="text-sm font-semibold">Where the judge was wrong (examples)</h3>
          {[
            ["Missed by the judge", d.failure_cases.missed_hallucinations],
            ["False alarms", d.failure_cases.false_alarms],
          ].map(([title, list]: any) => (
            <div key={title} className="mt-3">
              <h4 className="text-xs font-medium uppercase tracking-wide text-muted">{title}</h4>
              <ul className="mt-1 space-y-2">
                {list.length === 0 && <li className="text-sm text-muted">None in this sample.</li>}
                {list.slice(0, 3).map((e: any) => (
                  <li key={e.ragtruth_id} className="min-w-0 break-words rounded-lg bg-bg p-2.5 text-xs">
                    <span className="font-mono font-semibold">RAGTruth {e.ragtruth_id}</span> {e.label_types.length > 0 && <span className="text-muted">· {e.label_types.join(", ")}</span>}
                    <p className="mt-1 break-words text-muted">{(e.judge_flagged[0] ?? e.response_start).slice(0, 200)}…</p>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {d.history && (
            <>
              <h3 className="mt-5 text-sm font-semibold">How the judge prompt was arrived at</h3>
              <p className="mt-1 break-words text-sm text-muted">{d.history}</p>
            </>
          )}
          <h3 className="mt-5 text-sm font-semibold">Limits</h3>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-muted">
            {d.limits.map((l: string) => <li key={l}>{l}</li>)}
          </ul>
        </Card>
      </div>
    </div>
  );
}

function Faults({ d }: { d: any }) {
  return (
    <div className="space-y-4">
      <Notice>
        <strong>
          {d.faults_detected} of {d.faults_total} seeded faults were detected. A key-presence smoke suite on the same answers detected {d.faults_detected_by_smoke_suite} of {d.faults_total}.
        </strong>{" "}
        {d.what_this_shows}
      </Notice>
      <Card className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr>
              {["Seeded fault", "Detected by code checks", "Flagged by AI judge", "Smoke suite", "Checks that newly failed"].map((h) => (
                <th key={h} scope="col" className="px-4 py-3 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {d.faults.map((f: any) => (
              <tr key={f.fault}>
                <th scope="row" className="px-4 py-3 font-normal">
                  <span className="font-mono text-xs font-semibold">{f.fault}</span>
                  <div className="text-xs text-muted">{f.description}</div>
                  <div className="text-xs text-muted">agent model: {f.agent_model}</div>
                </th>
                <td className="px-4 py-3">{f.detected_by_deterministic ? <span className="font-medium text-pass">Yes · {f.deterministic_regressions} regressions</span> : <span className="font-medium text-fail">No</span>}</td>
                <td className="px-4 py-3">{f.detected_by_model_based ? <span className="text-model">Yes · {f.model_regressions}</span> : <span className="text-muted">No</span>}</td>
                <td className="px-4 py-3">{f.smoke_suite_regressions > 0 ? "Detected" : <span className="text-muted">Not detected</span>}</td>
                <td className="px-4 py-3 text-xs text-muted">
                  {Object.entries(f.regressions_by_check).map(([k, v]) => `${CHECK_LABELS[k] ?? k}: ${v}`).join(" · ") || "None: the agent’s behaviour did not change"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

function Stability({ d }: { d: any }) {
  return (
    <div className="space-y-4">
      <Notice>
        <strong>
          Across {d.runs.length} identical runs, {d.unstable_checks.deterministic} of {d.checks_total.deterministic} code checks and {d.unstable_checks.model} of {d.checks_total.model} AI-judge
          checks changed verdict.
        </strong>{" "}
        {d.what_this_shows}
      </Notice>
      <Card className="grid grid-cols-2 gap-4 p-5 md:grid-cols-4">
        <Stat label="Runs" value={d.runs.length} />
        <Stat label="Unstable code checks" value={d.unstable_checks.deterministic} hint={`of ${d.checks_total.deterministic}`} />
        <Stat label="Unstable AI-judge checks" value={d.unstable_checks.model} hint={`of ${d.checks_total.model}`} />
        <Stat label="Identical answers" value={`${d.cases_with_identical_answers}/${d.cases}`} hint="cases with the same text every run" />
      </Card>
      {d.unstable.length > 0 && (
        <Card className="p-5">
          <h3 className="text-sm font-semibold">Checks whose verdict changed</h3>
          <ul className="mt-2 divide-y divide-line text-sm">
            {d.unstable.map((u: any) => (
              <li key={u.case_id + u.check} className="flex flex-wrap justify-between gap-2 py-2">
                <span><span className="font-mono text-xs font-semibold">{u.case_id}</span> · {CHECK_LABELS[u.check] ?? u.check}</span>
                <span className="text-xs text-muted">{u.verdicts.map((v: boolean | null) => (v == null ? "not scored" : v ? "pass" : "fail")).join(" / ")}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

function Models({ d }: { d: any }) {
  return (
    <div className="space-y-4">
      <Notice>{d.what_this_shows}</Notice>
      <Card className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr>
              {["Agent model", "Cases passing (code)", "Passing apart from cost limit", "Groundedness (AI judge)", "Latency p50", "Latency p95", "Agent cost / 100 cases"].map((h) => (
                <th key={h} scope="col" className="px-4 py-3 font-medium">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line tabular-nums">
            {d.models.map((m: any) => (
              <tr key={m.agent_model}>
                <th scope="row" className="px-4 py-3 font-mono text-xs font-semibold">{m.agent_model}</th>
                <td className="px-4 py-3">{m.deterministic.cases_passed}/{m.deterministic.cases_passed + m.deterministic.cases_failed}</td>
                <td className="px-4 py-3">{m.cases_passing_apart_from_cost_limit ?? "n/a"}/{m.deterministic.cases_passed + m.deterministic.cases_failed}</td>
                <td className="px-4 py-3">{pct(m.model.mean_grounded, 1)}</td>
                <td className="px-4 py-3">{ms(m.latency_ms.p50)}</td>
                <td className="px-4 py-3">{ms(m.latency_ms.p95)}</td>
                <td className="px-4 py-3">{usd(m.agent_cost_per_100_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

const VIEWS: Record<string, (p: { d: any }) => React.ReactNode> = { calibration: Calibration, faults: Faults, stability: Stability, models: Models };

export default function Experiments() {
  const [tab, setTab] = useState("calibration");
  const index = useAsync(api.experiments, []);
  const has = index.data?.experiments[tab];
  const source: "live" | "mock" | null = has?.live ? "live" : has?.mock ? "mock" : null;
  const result = useAsync(() => (source ? api.experiment(tab, source) : Promise.resolve(null)), [tab, source]);
  const View = VIEWS[tab];
  return (
    <>
      <PageHeader title="Experiments" subtitle="Evidence for how far the harness itself can be trusted. Each result states the model that produced it. Experiments are run from the command line." />
      <div role="tablist" aria-label="Experiments" className="mb-5 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={`whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium ${tab === t.id ? "border-accent text-accent" : "border-transparent text-muted hover:text-ink"}`}
          >
            {t.label}
          </button>
        ))}
      </div>
      {index.loading && <Loading />}
      {index.data && !source && (
        <Empty title="No stored result yet">
          Run <code>uv run agentgauge experiment {tab === "calibration" ? "calibrate" : tab}</code> to produce it.
        </Empty>
      )}
      {source && result.loading && <Loading />}
      {result.error && <Notice tone="error">{result.error}</Notice>}
      {source && result.data && !result.loading && (
        <div className="space-y-4">
          <Provenance d={result.data} />
          <View d={result.data} />
        </div>
      )}
    </>
  );
}
