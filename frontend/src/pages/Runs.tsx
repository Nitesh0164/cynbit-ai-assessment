import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, CATEGORY_LABELS, ms, pct, usd, when, type Config, type Run } from "../api";
import { Button, Card, Empty, Loading, Notice, PageHeader, RunTags, useAsync } from "../components/ui";

type Source = "all" | "live" | "mock";

function NewRun({ config, onStarted }: { config: Config; onStarted: (id: string) => void }) {
  const [faults, setFaults] = useState<string[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [judge, setJudge] = useState("llm");
  const [label, setLabel] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toggle = (list: string[], set: (v: string[]) => void, v: string) => set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.startRun({ faults, judge, categories, label: label || undefined });
      onStarted(res.run_id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="mb-6 p-5">
      <h2 className="text-base font-semibold">Start a run</h2>
      <p className="mt-1 text-sm text-muted">
        Runs the test pack against the reference agent using <strong>{config.agent_model}</strong>
        {config.mode === "live" ? ". This makes paid API calls, limited by the budget." : ", a scripted mock and not a real model. It costs nothing, and the run will be labelled “Mock”."}
      </p>
      <div className="mt-4 grid gap-5 md:grid-cols-3">
        <fieldset>
          <legend className="text-sm font-medium">Break the agent on purpose (optional)</legend>
          <p className="mt-1 text-xs text-muted">Leave all of these unticked for a normal baseline run. Each one plants a known fault, to see whether the checks catch it.</p>
          <div className="mt-2 space-y-1.5">
            {Object.entries(config.faults).map(([name, description]) => (
              <label key={name} className="flex items-start gap-2 text-sm">
                <input type="checkbox" className="mt-1" checked={faults.includes(name)} onChange={() => toggle(faults, setFaults, name)} />
                <span>
                  <span className="font-mono text-xs">{name}</span>
                  <span className="block text-xs text-muted">{description}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="text-sm font-medium">Categories (all if none ticked)</legend>
          <div className="mt-2 space-y-1.5">
            {config.categories.map((c) => (
              <label key={c} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={categories.includes(c)} onChange={() => toggle(categories, setCategories, c)} />
                {CATEGORY_LABELS[c] ?? c}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="space-y-4">
          <label className="block text-sm font-medium">
            Groundedness judge
            <select className="mt-1 block w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm" value={judge} onChange={(e) => setJudge(e.target.value)}>
              <option value="llm">AI judge ({config.judge_model})</option>
              <option value="overlap">Word-overlap baseline (free)</option>
              <option value="none">None</option>
            </select>
          </label>
          <label className="block text-sm font-medium">
            Label (optional)
            <input className="mt-1 block w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm" maxLength={80} value={label} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. after prompt change" />
          </label>
          {faults.length > 0 && (
            <Notice tone="warn">
              <strong>This is not a baseline run.</strong> The agent will be deliberately broken ({faults.join(", ")}), so failures are expected.
            </Notice>
          )}
          <Button onClick={start} disabled={busy}>
            {busy ? "Starting…" : faults.length > 0 ? "Start run with planted faults" : "Start run"}
          </Button>
        </div>
      </div>
      {error && (
        <div className="mt-4">
          <Notice tone="error">Could not start the run: {error}</Notice>
        </div>
      )}
    </Card>
  );
}

export function RunStatus({ run }: { run: Run }) {
  if (run.status === "running" || run.status === "queued")
    return (
      <span className="text-xs font-medium text-accent">
        Running {run.done_cases}/{run.total_cases}
      </span>
    );
  if (run.status === "failed") return <span className="text-xs font-medium text-fail">Stopped</span>;
  if (run.status === "cancelled") return <span className="text-xs font-medium text-muted">Cancelled</span>;
  return <span className="text-xs font-medium text-muted">Finished</span>;
}

export default function Runs({ config }: { config: Config | null }) {
  const navigate = useNavigate();
  const runs = useAsync(api.runs, [], 4000);
  const [source, setSource] = useState<Source>("all");
  const all = runs.data ?? [];
  const shown = all.filter((r) => source === "all" || (source === "mock") === r.simulated);
  const hasBoth = all.some((r) => r.simulated) && all.some((r) => !r.simulated);
  return (
    <>
      <PageHeader title="Runs" subtitle="Each run executes the test pack once and stores every answer, check and cost." />
      {config && config.can_start_runs && <NewRun config={config} onStarted={(id) => navigate(`/runs/${id}`)} />}
      {config && !config.can_start_runs && (
        <div className="mb-6">
          <Notice>
            {config.read_only
              ? "This server is read-only, so runs cannot be started here. Stored runs can be inspected below."
              : "Paid model calls are switched off on this server, so runs cannot be started here. Start it with “agentgauge serve” on your own machine to enable them. Stored runs can be inspected below."}
          </Notice>
        </div>
      )}
      {hasBoth && (
        <div role="group" aria-label="Filter runs by source" className="mb-3 inline-flex overflow-hidden rounded-lg border border-line text-sm">
          {(["all", "live", "mock"] as const).map((s) => (
            <button key={s} onClick={() => setSource(s)} aria-pressed={source === s} className={`px-3 py-1.5 ${source === s ? "bg-accent-soft font-medium text-accent" : "bg-surface text-muted hover:bg-bg"}`}>
              {{ all: "All runs", live: "Live only", mock: "Mock only" }[s]}
            </button>
          ))}
        </div>
      )}
      {runs.loading && !runs.data && <Loading what="Loading runs" />}
      {runs.error && <Notice tone="error">{runs.error}</Notice>}
      {runs.data && runs.data.length === 0 && <Empty title="No runs yet">Start a run above, or run <code>uv run agentgauge run</code> in a terminal.</Empty>}
      {runs.data && shown.length > 0 && (
        <Card className="overflow-x-auto">
          <table className="w-full text-left text-sm md:min-w-[820px]">
            <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">Run</th>
                <th scope="col" className="hidden px-4 py-3 font-medium md:table-cell">Checked by code</th>
                <th scope="col" className="hidden px-4 py-3 font-medium md:table-cell">Judged by AI</th>
                <th scope="col" className="hidden px-4 py-3 font-medium md:table-cell">Latency p50</th>
                <th scope="col" className="hidden px-4 py-3 font-medium md:table-cell">Cost</th>
                <th scope="col" className="hidden px-4 py-3 font-medium md:table-cell">State</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {shown.map((r) => {
                const d = r.summary.deterministic;
                const m = r.summary.model;
                return (
                  <tr key={r.id} className={r.simulated ? "bg-warn-soft/40 hover:bg-warn-soft/70" : "hover:bg-bg"}>
                    <td className="px-4 py-3">
                      <Link to={`/runs/${r.id}`} className="font-medium text-accent hover:underline">
                        {r.label || r.id}
                      </Link>
                      <div className="mt-1 text-xs text-muted">{when(r.created_at)}</div>
                      <div className="mt-1.5">
                        <RunTags run={r} />
                      </div>
                      {/* On narrow screens the other columns are folded into this cell. */}
                      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs md:hidden">
                        <dt className="text-muted">Checked by code</dt>
                        <dd className="tabular-nums">{d.cases_passed}/{d.cases_passed + d.cases_failed} cases</dd>
                        <dt className="text-muted">Judged by AI</dt>
                        <dd className="tabular-nums">{m.mean_grounded == null ? "Not scored" : `${pct(m.mean_grounded, 1)} grounded`}</dd>
                        <dt className="text-muted">Cost</dt>
                        <dd className="tabular-nums">{usd(r.cost_usd)}{r.simulated ? " (simulated)" : ""}</dd>
                        <dt className="text-muted">State</dt>
                        <dd><RunStatus run={r} /></dd>
                      </dl>
                    </td>
                    <td className="hidden px-4 py-3 tabular-nums md:table-cell">
                      {d.cases_passed}/{d.cases_passed + d.cases_failed} cases
                      <div className="text-xs text-muted">{pct(d.pass_rate, 1)} of checks</div>
                    </td>
                    <td className="hidden px-4 py-3 tabular-nums md:table-cell">
                      {m.mean_grounded == null ? <span className="text-muted">Not scored</span> : <>{pct(m.mean_grounded, 1)} grounded</>}
                      <div className="text-xs text-muted">{r.judge_model ?? "no judge"}</div>
                    </td>
                    <td className="hidden px-4 py-3 tabular-nums md:table-cell">{ms(r.summary.latency_ms.p50)}</td>
                    <td className="hidden px-4 py-3 tabular-nums md:table-cell">
                      {usd(r.cost_usd)}
                      {r.simulated && <div className="text-xs text-muted">simulated, nothing was charged</div>}
                    </td>
                    <td className="hidden px-4 py-3 md:table-cell">
                      <RunStatus run={r} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
