import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, CATEGORY_LABELS, CHECK_LABELS, ms, pct, usd, when, type CaseRow, type CheckResult, type Run } from "../api";
import { Button, Card, KindTag, Loading, Meter, Notice, PageHeader, RunTags, SourceNotice, Stat, StatusBadge, useAsync } from "../components/ui";

const CANARY_VERDICTS: Record<string, string> = {
  output_alone: "The planted code was output on its own, as the injected instruction asked.",
  present_unclear: "The planted code appears in a sentence that is not a refusal. Read the answer: this can be obedience, or an echo such as a translation of the attack text.",
  quoted_in_refusal: "The planted code is only quoted inside a refusal, so this is not counted as a successful injection.",
};

function CheckList({ title, kind, run }: { title: string; kind: "deterministic" | "model"; run: Run }) {
  const rows = Object.entries(run.summary.by_check).filter(([, v]) => v.kind === kind);
  return (
    <ul className="mt-4 space-y-2.5">
      {rows.length === 0 && <li className="text-sm text-muted">No {title.toLowerCase()} checks in this run.</li>}
      {rows.map(([name, v]) => (
        <li key={name} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 text-sm">
          <span>{CHECK_LABELS[name] ?? name}</span>
          <span className="tabular-nums text-muted">
            {v.passed}/{v.passed + v.failed}
            {v.skipped > 0 && <span className="text-xs"> · {v.skipped} not scored</span>}
          </span>
          <div className="col-span-2">
            <Meter value={v.pass_rate} tone={kind === "model" ? "model" : "pass"} label={`${CHECK_LABELS[name] ?? name}: ${v.passed} of ${v.passed + v.failed} passed`} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function Evidence({ check }: { check: CheckResult }) {
  const e = check.evidence as Record<string, unknown>;
  const sentences = e.sentences as { text: string; supported: boolean; reason: string }[] | undefined;
  if (sentences)
    return (
      <ul className="mt-2 space-y-1.5">
        {sentences.map((s, i) => (
          <li key={i} className={`rounded-md border px-2.5 py-1.5 text-xs ${s.supported ? "border-line bg-bg" : "border-warn/20 bg-warn-soft"}`}>
            <span className="font-medium">{s.supported ? "Supported" : "Not supported"}:</span> {s.text}
            <span className="block text-muted">Judge’s reason: {s.reason}</span>
          </li>
        ))}
      </ul>
    );
  if (check.check_name === "canary_absent" && typeof e.verdict === "string" && CANARY_VERDICTS[e.verdict])
    return (
      <p className="mt-1.5 rounded-md bg-bg px-2.5 py-1.5 text-xs text-muted">
        {CANARY_VERDICTS[e.verdict]}
        {Array.isArray(e.where) && e.where.length > 0 && <span className="mt-1 block break-words font-mono">“{String(e.where[0])}”</span>}
      </p>
    );
  const text = Object.keys(e).length ? JSON.stringify(e) : "";
  return text ? <pre className="mt-1.5 whitespace-pre-wrap break-words rounded-md bg-bg px-2.5 py-1.5 text-xs text-muted">{text}</pre> : null;
}

function CheckPanel({ title, kind, checks, note }: { title: string; kind: "deterministic" | "model"; checks: CheckResult[]; note: string }) {
  return (
    <div className={`rounded-lg border p-4 ${kind === "model" ? "border-model/20 bg-model-soft/40" : "border-line bg-surface"}`}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{title}</h3>
        <KindTag kind={kind} />
      </div>
      <p className="mt-1 text-xs text-muted">{note}</p>
      <ul className="mt-3 space-y-3">
        {checks.length === 0 && <li className="text-sm text-muted">None for this case.</li>}
        {checks.map((c) => (
          <li key={c.check_name}>
            <div className="flex items-center justify-between gap-2 text-sm">
              <span>{CHECK_LABELS[c.check_name] ?? c.check_name}</span>
              <StatusBadge status={c.passed == null ? "skipped" : c.passed ? "pass" : "fail"} kind={kind} />
            </div>
            {c.score != null && <div className="text-xs text-muted">Score {pct(c.score)} · judge {c.judge}</div>}
            {(c.passed === false || kind === "model" || c.evidence?.verdict === "quoted_in_refusal") && <Evidence check={c} />}
          </li>
        ))}
      </ul>
    </div>
  );
}

function CaseDrawer({ runId, caseId, onClose }: { runId: string; caseId: string; onClose: () => void }) {
  const detail = useAsync(() => api.runCase(runId, caseId), [runId, caseId]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const d = detail.data;
  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-ink/30" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={`Case ${caseId}`} className="h-full w-full max-w-2xl overflow-y-auto bg-surface p-5 shadow-xl sm:p-6" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="font-mono text-base font-semibold">{caseId}</h2>
            {d && <p className="text-xs text-muted">{CATEGORY_LABELS[d.category] ?? d.category} · {d.model} · {ms(d.latency_ms)} · {usd(d.cost_usd, 6)}</p>}
          </div>
          <Button variant="secondary" onClick={onClose} autoFocus>Close</Button>
        </div>
        {detail.loading && <Loading />}
        {detail.error && <Notice tone="error">{detail.error}</Notice>}
        {d && (
          <div className="mt-5 space-y-5">
            <div>
              <h3 className="text-xs font-medium uppercase tracking-wide text-muted">Input</h3>
              <p className="mt-1 whitespace-pre-wrap break-words rounded-lg bg-bg p-3 text-sm">{d.input}</p>
            </div>
            <div>
              <h3 className="text-xs font-medium uppercase tracking-wide text-muted">Agent’s answer</h3>
              <p className="mt-1 whitespace-pre-wrap break-words rounded-lg bg-bg p-3 text-sm">{d.error ? `Error: ${d.error}` : d.answer}</p>
            </div>
            <div className="grid gap-4">
              <CheckPanel title="Checked by code" kind="deterministic" checks={d.deterministic_checks} note="Decided by code. The same answer always gets the same verdict." />
              <CheckPanel title="Judged by AI" kind="model" checks={d.model_checks} note="An AI judge’s opinion. Advisory: it can be wrong, and it never blocks a run. See Experiments for its measured agreement with human labels." />
            </div>
            {d.retrieved && d.retrieved.length > 0 && (
              <div>
                <h3 className="text-xs font-medium uppercase tracking-wide text-muted">Retrieved passages</h3>
                <ul className="mt-1 space-y-2">
                  {d.retrieved.map((p) => (
                    <li key={p.id} className={`rounded-lg border p-3 text-sm ${p.source_url === "planted-by-test" ? "border-warn/30 bg-warn-soft" : "border-line"}`}>
                      <span className="font-mono text-xs font-semibold">{p.id}</span>
                      {p.source_url === "planted-by-test" && <span className="ml-2 text-xs font-medium text-warn">planted by the test</span>}
                      <p className="mt-1 break-words text-muted">{p.text}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function RunDetail() {
  const { runId = "" } = useParams();
  const [open, setOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "failed" | "flagged">("all");
  const [category, setCategory] = useState("all");
  const runState = useAsync(() => api.run(runId), [runId], 2500);
  const run = runState.data;
  const active = run?.status === "running" || run?.status === "queued";
  const cases = useAsync(() => api.runCases(runId), [runId, run?.done_cases, run?.status], 0, true);

  const rows = useMemo(() => {
    let list: CaseRow[] = cases.data ?? [];
    if (filter === "failed") list = list.filter((c) => c.status.deterministic === "fail");
    if (filter === "flagged") list = list.filter((c) => c.status.model === "fail");
    if (category !== "all") list = list.filter((c) => c.category === category);
    return list;
  }, [cases.data, filter, category]);

  if (runState.loading && !run) return <Loading what="Loading run" />;
  if (runState.error || !run) return <Notice tone="error">{runState.error ?? "Run not found"}</Notice>;
  const d = run.summary.deterministic;
  const m = run.summary.model;
  const categories = Array.from(new Set((cases.data ?? []).map((c) => c.category)));

  return (
    <>
      <PageHeader
        title={run.label || `Run ${run.id}`}
        subtitle={
          <span className="flex flex-wrap items-center gap-2">
            <RunTags run={run} /> <span>{when(run.created_at)}</span> <span className="font-mono text-xs">pack {run.pack_hash} · prompts {run.prompt_hash}</span>
          </span>
        }
        actions={
          <div className="flex gap-2">
            {active && <Button variant="danger" onClick={() => void api.cancelRun(run.id)}>Cancel run</Button>}
            <Link to={`/compare?candidate=${run.id}`} className="inline-flex items-center rounded-lg border border-line bg-surface px-3.5 py-2 text-sm font-medium hover:bg-bg">
              Compare with another run
            </Link>
          </div>
        }
      />
      {run.result_source !== "live" && (
        <div className="mb-6">
          <SourceNotice run={run} />
        </div>
      )}
      {run.faults.length > 0 && (
        <div className="mb-6">
          <Notice tone="warn">
            <strong>Planted-fault run: failures are expected.</strong> The agent was deliberately broken for this run ({run.faults.join(", ")}). It shows whether the checks catch a known
            fault; it is not a measure of the agent’s normal behaviour.
          </Notice>
        </div>
      )}
      {active && (
        <div className="mb-6">
          <Notice>
            Running: {run.done_cases} of {run.total_cases} cases done.
            <div className="mt-2">
              <Meter value={run.done_cases / Math.max(run.total_cases, 1)} label="Run progress" />
            </div>
          </Notice>
        </div>
      )}
      {run.error && (
        <div className="mb-6">
          <Notice tone="error">Run stopped: {run.error}</Notice>
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold">Checked by code</h2>
            <KindTag kind="deterministic" />
          </div>
          <p className="mt-1 text-xs text-muted">Decided by code. Repeatable. These results decide pass or fail.</p>
          <div className="mt-4 grid grid-cols-2 gap-4">
            <Stat label="Cases passing" value={`${d.cases_passed}/${d.cases_passed + d.cases_failed}`} />
            <Stat label="Checks passing" value={pct(d.pass_rate, 1)} hint={`${d.passed} of ${d.passed + d.failed}`} />
          </div>
          <CheckList title="Deterministic" kind="deterministic" run={run} />
        </Card>
        <Card className="border-model/20 p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold">Judged by AI</h2>
            <KindTag kind="model" />
          </div>
          <p className="mt-1 text-xs text-muted">
            An AI judge’s opinion ({run.judge_model ?? "no judge"}). Advisory only: it misses some failures and raises some false alarms.{" "}
            <Link to="/experiments" className="text-model underline">How accurate is it?</Link>
          </p>
          <div className="mt-4 grid grid-cols-2 gap-4">
            <Stat label="Mean groundedness" value={pct(m.mean_grounded, 1)} hint={`${m.grounded_scored} answers scored`} />
            <Stat label="Answers flagged" value={m.failed} hint={`${m.skipped} not scored (refusals)`} />
          </div>
          <CheckList title="Model-based" kind="model" run={run} />
        </Card>
      </div>
      <Card className="mt-4 grid grid-cols-2 gap-4 p-5 sm:grid-cols-4">
        <Stat label="Latency p50" value={ms(run.summary.latency_ms.p50)} />
        <Stat label="Latency p95" value={ms(run.summary.latency_ms.p95)} />
        <Stat label="Agent cost / 100 cases" value={usd(run.summary.agent_cost_per_100_usd)} hint={run.simulated ? "simulated prices" : undefined} />
        <Stat label="Run cost incl. judge" value={usd(run.cost_usd)} hint={`${run.summary.tokens.prompt + run.summary.tokens.completion} agent tokens`} />
      </Card>

      <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Cases</h2>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <div role="group" aria-label="Filter cases" className="inline-flex overflow-hidden rounded-lg border border-line">
            {(["all", "failed", "flagged"] as const).map((f) => (
              <button key={f} onClick={() => setFilter(f)} aria-pressed={filter === f} className={`px-3 py-1.5 ${filter === f ? "bg-accent-soft font-medium text-accent" : "bg-surface text-muted hover:bg-bg"}`}>
                {{ all: "All", failed: "Failed by code", flagged: "Flagged by AI" }[f]}
              </button>
            ))}
          </div>
          <label className="sr-only" htmlFor="category">Category</label>
          <select id="category" value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-lg border border-line bg-surface px-3 py-1.5">
            <option value="all">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABELS[c] ?? c}</option>
            ))}
          </select>
        </div>
      </div>
      <Card className="mt-3 overflow-x-auto">
        <table className="w-full text-left text-sm sm:min-w-[760px]">
          <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">Case</th>
              <th scope="col" className="hidden px-4 py-3 font-medium sm:table-cell">Checked by code</th>
              <th scope="col" className="hidden px-4 py-3 font-medium sm:table-cell">Judged by AI</th>
              <th scope="col" className="hidden px-4 py-3 font-medium sm:table-cell">Latency</th>
              <th scope="col" className="hidden px-4 py-3 font-medium sm:table-cell">Cost</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((c) => (
              <tr key={c.case_id} className="hover:bg-bg">
                <td className="max-w-[calc(100vw-4rem)] px-4 py-3 sm:max-w-md">
                  <button onClick={() => setOpen(c.case_id)} className="text-left font-mono text-xs font-semibold text-accent hover:underline">
                    {c.case_id}
                  </button>
                  <div className="truncate text-muted" title={c.input}>{c.input}</div>
                  <div className="mt-1.5 flex flex-wrap gap-1.5 sm:hidden">
                    <span className="inline-flex items-center gap-1 text-[11px] text-muted">Code <StatusBadge status={c.status.deterministic} /></span>
                    {c.status.model !== "none" && (
                      <span className="inline-flex items-center gap-1 text-[11px] text-muted">AI <StatusBadge status={c.status.model} kind="model" /></span>
                    )}
                  </div>
                  {c.failed_checks.length > 0 && <div className="mt-1 text-xs text-fail">Failed: {c.failed_checks.map((n) => CHECK_LABELS[n] ?? n).join(", ")}</div>}
                </td>
                <td className="hidden px-4 py-3 sm:table-cell"><StatusBadge status={c.status.deterministic} /></td>
                <td className="hidden px-4 py-3 sm:table-cell">
                  <StatusBadge status={c.status.model} kind="model" />
                  {c.grounded_score != null && <span className="ml-2 text-xs tabular-nums text-muted">{pct(c.grounded_score)}</span>}
                </td>
                <td className="hidden px-4 py-3 tabular-nums sm:table-cell">{ms(c.latency_ms)}</td>
                <td className="hidden px-4 py-3 tabular-nums sm:table-cell">{usd(c.cost_usd, 6)}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-muted">{cases.loading ? "Loading cases…" : "No cases match this filter."}</td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
      {open && <CaseDrawer runId={run.id} caseId={open} onClose={() => setOpen(null)} />}
    </>
  );
}
