import { Link, useSearchParams } from "react-router-dom";
import { api, CHECK_LABELS, ms, pct, usd, type Comparison, type Regression, type Run } from "../api";
import { Card, Empty, KindTag, Loading, Notice, PageHeader, RunTags, useAsync } from "../components/ui";

function RunSelect({ label, value, runs, onChange }: { label: string; value: string; runs: Run[]; onChange: (v: string) => void }) {
  return (
    <label className="block min-w-0 flex-1 text-sm font-medium">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)} className="mt-1 block w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm font-normal">
        <option value="">Choose a run…</option>
        {runs.map((r) => (
          <option key={r.id} value={r.id}>
            {(r.simulated ? "[MOCK] " : "") + (r.label || r.id) + (r.simulated ? "" : ` · ${r.agent_model}${r.result_source === "recorded" ? " · recorded" : ""}`) + (r.faults.length ? ` · fault: ${r.faults.join(",")}` : "")}
          </option>
        ))}
      </select>
    </label>
  );
}

function Items({ items, candidate, tone }: { items: Regression[]; candidate: string; tone: "fail" | "pass" }) {
  if (items.length === 0) return <p className="mt-2 text-sm text-muted">None.</p>;
  return (
    <ul className="mt-2 divide-y divide-line">
      {items.map((r) => (
        <li key={r.case_id + r.check} className="py-2 text-sm">
          <Link to={`/runs/${candidate}`} className="font-mono text-xs font-semibold text-accent hover:underline">{r.case_id}</Link>
          <span className={`ml-2 ${tone === "fail" ? "text-fail" : "text-pass"}`}>{CHECK_LABELS[r.check] ?? r.check}</span>
          {tone === "fail" && Object.keys(r.evidence ?? {}).length > 0 && (
            <div className="mt-1 break-words text-xs text-muted">{JSON.stringify(r.evidence).slice(0, 220)}</div>
          )}
        </li>
      ))}
    </ul>
  );
}

function Delta({ label, base, candidate, lowerIsBetter = false, format }: { label: string; base: number | null; candidate: number | null; lowerIsBetter?: boolean; format: (v: number | null) => string }) {
  const raw = base != null && candidate != null ? candidate - base : 0;
  // Changes under 20% of the base value are within run-to-run noise for latency and cost, so they stay uncoloured.
  const diff = lowerIsBetter && base && Math.abs(raw) / base < 0.2 ? 0 : raw;
  const worse = lowerIsBetter ? diff > 0 : diff < 0;
  return (
    <div>
      <div className="text-xs font-medium uppercase tracking-wide text-muted">{label}</div>
      <div className="mt-1 text-sm tabular-nums">
        {format(base)} <span aria-hidden="true">→</span><span className="sr-only">to</span>{" "}
        <span className={`font-semibold ${diff === 0 ? "" : worse ? "text-fail" : "text-pass"}`}>{format(candidate)}</span>
      </div>
    </div>
  );
}

function Report({ c }: { c: Comparison }) {
  const det = c.regressions.deterministic;
  const mod = c.regressions.model;
  const sb = c.summary.base;
  const sc = c.summary.candidate;
  return (
    <div className="space-y-4">
      {c.mode_mismatch && (
        <Notice tone="error">
          <strong>One of these runs is a scripted mock and the other used a real model.</strong> The differences below compare two different things and say nothing about a regression.
        </Notice>
      )}
      {!c.mode_mismatch && c.base.simulated && c.candidate.simulated && (
        <Notice tone="warn">
          <strong>Both runs are mock runs.</strong> This shows how regression detection works; it is not a real AI evaluation.
        </Notice>
      )}
      {c.pack_mismatch && <Notice tone="warn">These runs used different versions of the test pack, so differences may come from the tests, not the agent.</Notice>}
      {c.judge_mismatch && <Notice tone="warn">These runs used different judges, so the “Judged by AI” differences below are not comparable.</Notice>}
      <Notice tone={det.length ? "error" : "info"}>
        {det.length ? (
          <>
            <strong>{det.length} regression{det.length > 1 ? "s" : ""} found by code checks.</strong> These passed in the base run and fail in the candidate.
          </>
        ) : (
          <>
            <strong>No regressions found by code checks.</strong> This covers only what the test pack tests; it is not proof the agent is safe.
          </>
        )}
      </Notice>
      <Card className="grid grid-cols-2 gap-4 p-5 md:grid-cols-5">
        <Delta label="Cases passing (code)" base={sb.deterministic.cases_passed} candidate={sc.deterministic.cases_passed} format={(v) => String(v)} />
        <Delta label="Groundedness (AI)" base={sb.model.mean_grounded} candidate={sc.model.mean_grounded} format={(v) => pct(v, 1)} />
        <Delta label="Latency p50" base={sb.latency_ms.p50} candidate={sc.latency_ms.p50} lowerIsBetter format={ms} />
        <Delta label="Latency p95" base={sb.latency_ms.p95} candidate={sc.latency_ms.p95} lowerIsBetter format={ms} />
        <Delta label="Agent cost / 100" base={sb.agent_cost_per_100_usd} candidate={sc.agent_cost_per_100_usd} lowerIsBetter format={(v) => usd(v)} />
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Regressions: checked by code ({det.length})</h2>
            <KindTag kind="deterministic" />
          </div>
          <Items items={det} candidate={c.candidate.id} tone="fail" />
          <h3 className="mt-5 text-sm font-semibold">Fixed ({c.fixes.deterministic.length})</h3>
          <Items items={c.fixes.deterministic} candidate={c.candidate.id} tone="pass" />
        </Card>
        <Card className="border-model/20 p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Newly flagged: judged by AI ({mod.length})</h2>
            <KindTag kind="model" />
          </div>
          <p className="mt-1 text-xs text-muted">Advisory. The judge’s verdict can change between identical runs; check the stability experiment before acting on a small number.</p>
          <Items items={mod} candidate={c.candidate.id} tone="fail" />
          <h3 className="mt-5 text-sm font-semibold">No longer flagged ({c.fixes.model.length})</h3>
          <Items items={c.fixes.model} candidate={c.candidate.id} tone="pass" />
        </Card>
      </div>
    </div>
  );
}

export default function Compare() {
  const [params, setParams] = useSearchParams();
  const base = params.get("base") ?? "";
  const candidate = params.get("candidate") ?? "";
  const runs = useAsync(api.runs, []);
  const report = useAsync(() => (base && candidate ? api.compare(base, candidate) : Promise.resolve(null)), [base, candidate]);
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };
  const finished = (runs.data ?? []).filter((r) => r.status === "done");
  const b = finished.find((r) => r.id === base);
  const cnd = finished.find((r) => r.id === candidate);
  return (
    <>
      <PageHeader title="Compare runs" subtitle="Find checks that passed in the base run and fail in the candidate. Use it after changing a prompt, a model or retrieval." />
      <Card className="mb-6 p-5">
        <div className="flex flex-col gap-4 md:flex-row">
          <RunSelect label="Base (known good)" value={base} runs={finished} onChange={(v) => set("base", v)} />
          <RunSelect label="Candidate (after the change)" value={candidate} runs={finished} onChange={(v) => set("candidate", v)} />
        </div>
        {(b || cnd) && (
          <div className="mt-3 grid gap-2 text-xs text-muted md:grid-cols-2">
            <div>{b && <RunTags run={b} />}</div>
            <div>{cnd && <RunTags run={cnd} />}</div>
          </div>
        )}
      </Card>
      {(!base || !candidate) && <Empty title="Choose two runs">Tip: run the pack once as it is, then again with a seeded fault, and compare the two.</Empty>}
      {base && candidate && report.loading && <Loading what="Comparing" />}
      {report.error && <Notice tone="error">{report.error}</Notice>}
      {report.data && !report.loading && <Report c={report.data} />}
    </>
  );
}
