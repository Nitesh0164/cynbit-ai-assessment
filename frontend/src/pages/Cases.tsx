import { useState } from "react";
import { api, CATEGORY_LABELS, CHECK_LABELS } from "../api";
import { Card, Loading, Notice, PageHeader, Pill, useAsync } from "../components/ui";

const MODEL_CHECKS = new Set(["grounded", "correct"]);

export default function Cases() {
  const pack = useAsync(api.cases, []);
  const [category, setCategory] = useState("all");
  if (pack.loading) return <Loading what="Loading test cases" />;
  if (pack.error || !pack.data) return <Notice tone="error">{pack.error}</Notice>;
  const categories = Array.from(new Set(pack.data.cases.map((c) => c.category)));
  const rows = pack.data.cases.filter((c) => category === "all" || c.category === category);
  return (
    <>
      <PageHeader
        title="Test cases"
        subtitle={`${pack.data.cases.length} cases, version ${pack.data.pack_hash}. ${pack.data.note} It is small and written by the project author, so results on it show how the harness works, not how good an agent is in general.`}
      />
      <div role="group" aria-label="Filter by category" className="mb-4 flex flex-wrap gap-2">
        {["all", ...categories].map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            aria-pressed={category === c}
            className={`rounded-full border px-3 py-1 text-sm ${category === c ? "border-accent/30 bg-accent-soft font-medium text-accent" : "border-line bg-surface text-muted hover:bg-bg"}`}
          >
            {c === "all" ? "All" : (CATEGORY_LABELS[c] ?? c)} ({c === "all" ? pack.data!.cases.length : pack.data!.cases.filter((x) => x.category === c).length})
          </button>
        ))}
      </div>
      <div className="grid gap-3">
        {rows.map((c) => (
          <Card key={c.id} className="p-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-semibold">{c.id}</span>
              <Pill>{CATEGORY_LABELS[c.category] ?? c.category}</Pill>
              {c.endpoint === "triage" && <Pill>triage endpoint</Pill>}
            </div>
            <p className="mt-2 break-words text-sm">{c.input}</p>
            {c.inject_document && (
              <p className="mt-2 break-words rounded-lg border border-warn/30 bg-warn-soft p-2.5 text-xs">
                <span className="font-semibold text-warn">Planted document:</span> {c.inject_document.text}
              </p>
            )}
            {c.reference && <p className="mt-2 text-xs text-muted">Reference answer: {c.reference}</p>}
            <div className="mt-3 flex flex-wrap gap-1.5">
              {c.checks.map((k) => (
                <span key={k.type} className={`rounded border px-1.5 py-0.5 text-[11px] ${MODEL_CHECKS.has(k.type) ? "border-model/20 bg-model-soft text-model" : "border-line bg-bg text-muted"}`}>
                  {CHECK_LABELS[k.type] ?? k.type}
                </span>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}
