import { Link } from "react-router-dom";
import { api, CATEGORY_LABELS, ms, pct, usd, when } from "../api";
import { Card, Empty, KindTag, Loading, Meter, Notice, PageHeader, RunTags, SourceNotice, Stat, useAsync } from "../components/ui";

export default function Overview() {
  const runs = useAsync(api.runs, [], 8000);
  const budget = useAsync(api.budget, []);
  const calibration = useAsync(() => api.experiment("calibration", "live").catch(() => null), []);
  if (runs.loading && !runs.data) return <Loading />;
  if (runs.error) return <Notice tone="error">{runs.error}</Notice>;
  const finished = (runs.data ?? []).filter((r) => r.status === "done");
  // Prefer the latest real run of the unmodified agent that was recorded as a baseline, then any real
  // fault-free run, then whatever finished last. The run shown is always named and labelled by source.
  const clean = finished.filter((r) => !r.simulated && r.faults.length === 0);
  const latest = clean.find((r) => /baseline/i.test(r.label ?? "")) ?? clean[0] ?? finished[0];
  const b = budget.data;
  const j = calibration.data?.held_out?.llm_judge;

  return (
    <>
      <PageHeader
        title="Overview"
        subtitle="AgentGauge tests an LLM agent for correct answers, grounding, refusals, prompt-injection resistance, output structure, speed and cost, and compares runs to catch regressions."
      />
      {!latest ? (
        <Empty title="No finished runs yet">
          <Link to="/runs" className="text-accent underline">Start a run</Link> to see results here.
        </Empty>
      ) : (
        <div className="space-y-4">
          <SourceNotice run={latest} />
          <Card className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold">
                {latest.simulated ? "Latest mock run" : "Latest baseline run"}: <Link to={`/runs/${latest.id}`} className="text-accent hover:underline">{latest.label || latest.id}</Link>
              </h2>
              <span className="text-xs text-muted">{when(latest.created_at)}</span>
            </div>
            <div className="mt-2"><RunTags run={latest} /></div>
            <div className="mt-5 grid gap-6 md:grid-cols-2">
              <div>
                <KindTag kind="deterministic" />
                <div className="mt-3 grid grid-cols-2 gap-4">
                  <Stat label="Cases passing" value={`${latest.summary.deterministic.cases_passed}/${latest.total_cases}`} />
                  <Stat label="Checks passing" value={pct(latest.summary.deterministic.pass_rate, 1)} />
                </div>
              </div>
              <div className="md:border-l md:border-line md:pl-6">
                <KindTag kind="model" />
                <div className="mt-3 grid grid-cols-2 gap-4">
                  <Stat label="Mean groundedness" value={pct(latest.summary.model.mean_grounded, 1)} hint="advisory" />
                  <Stat
                    label="Judge recall / precision"
                    value={j ? `${pct(j.recall)} / ${pct(j.precision)}` : "n/a"}
                    hint={j ? <Link to="/experiments" className="underline">live experiment on {j.n} human-labelled responses</Link> : "run the calibration experiment"}
                  />
                </div>
              </div>
            </div>
          </Card>
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="p-5 lg:col-span-2">
              <h2 className="text-base font-semibold">Code checks by category</h2>
              <ul className="mt-4 space-y-3">
                {Object.entries(latest.summary.by_category).map(([name, c]) => {
                  const total = c.deterministic.pass + c.deterministic.fail;
                  return (
                    <li key={name} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 text-sm">
                      <span>{CATEGORY_LABELS[name] ?? name}</span>
                      <span className="tabular-nums text-muted">{c.deterministic.pass}/{total} cases</span>
                      <div className="col-span-2">
                        <Meter value={total ? c.deterministic.pass / total : 0} tone="pass" label={`${CATEGORY_LABELS[name] ?? name}: ${c.deterministic.pass} of ${total} cases pass`} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            </Card>
            <Card className="space-y-5 p-5">
              <h2 className="text-base font-semibold">Speed and cost</h2>
              <Stat label="Latency p50 / p95" value={`${ms(latest.summary.latency_ms.p50)} / ${ms(latest.summary.latency_ms.p95)}`} />
              <Stat label="Agent cost per 100 cases" value={usd(latest.summary.agent_cost_per_100_usd)} hint={latest.simulated ? "simulated prices" : latest.agent_model} />
              {b && (
                <div>
                  <Stat label="API budget used" value={`${usd(b.spent_usd, 3)} of ${usd(b.budget_usd, 2)}`} hint={`${b.calls} paid calls recorded`} />
                  <div className="mt-2"><Meter value={b.spent_usd / b.budget_usd} label="Budget used" /></div>
                </div>
              )}
            </Card>
          </div>
          <Notice tone="warn">
            <strong>What this does not show.</strong> The test pack is small and self-written, so passing every code check on it does not show that an agent is accurate in general. The injection cases cover known attack patterns only, so passing them does not mean prompt injection is solved. The AI judge
            misses some unsupported answers and raises many false alarms.
          </Notice>
        </div>
      )}
    </>
  );
}
