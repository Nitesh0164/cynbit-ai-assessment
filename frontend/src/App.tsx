import { lazy, Suspense } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import { api, usd } from "./api";
import { ErrorBoundary, Loading, Notice, useAsync } from "./components/ui";
import { useLocation } from "react-router-dom";
import Cases from "./pages/Cases";
import Compare from "./pages/Compare";
import Overview from "./pages/Overview";
import RunDetail from "./pages/RunDetail";
import Runs from "./pages/Runs";

// The chart library is only needed here, so it is loaded on demand.
const Experiments = lazy(() => import("./pages/Experiments"));

const NAV = [
  { to: "/", label: "Overview", end: true },
  { to: "/runs", label: "Runs" },
  { to: "/compare", label: "Compare" },
  { to: "/experiments", label: "Experiments" },
  { to: "/cases", label: "Test cases" },
];

export default function App() {
  const config = useAsync(api.config, []);
  const location = useLocation();
  const budget = useAsync(api.budget, [], 15000);
  const c = config.data;
  const b = budget.data;
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-sm font-bold text-white" aria-hidden="true">
              A
            </span>
            <span className="text-base font-semibold tracking-tight">AgentGauge</span>
          </div>
          <nav aria-label="Main" className="order-3 -mx-1 flex w-full flex-wrap gap-1 sm:order-none sm:w-auto sm:flex-nowrap">
            {NAV.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium ${isActive ? "bg-accent-soft text-accent" : "text-muted hover:bg-bg hover:text-ink"}`
                }
              >
                {n.label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-xs text-muted">
            {c && (
              c.mode === "live" ? (
                <span className="hidden md:inline">Live · {c.agent_model}</span>
              ) : (
                <span className="rounded-full border border-warn/40 bg-warn-soft px-2.5 py-1 font-semibold uppercase tracking-wide text-warn">Mock mode</span>
              )
            )}
            {b && (
              <span className="rounded-full border border-line bg-bg px-2.5 py-1 font-medium tabular-nums text-ink" title="Real spend recorded in the usage ledger">
                {usd(b.spent_usd, 3)} of {usd(b.budget_usd, 2)} spent
              </span>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
        {c && c.mode === "mock" && (
          <div className="mb-6">
            <Notice tone="warn">
              <strong>{c.live_switched_off ? "Live API execution is switched off." : "Mock mode: no API key is configured."}</strong>{" "}
              {c.read_only ? "This server is read-only." : "Anything you run here uses a scripted stand-in, not a real model, and is labelled “Mock”."}{" "}
              {c.recorded_runs > 0
                ? `${c.recorded_runs} recorded live runs and the live experiment results can be inspected at no cost; they are labelled “Live”.`
                : "Live experiment results recorded earlier can still be inspected and are labelled “Live”."}
            </Notice>
          </div>
        )}
        {c && c.mode === "live" && c.read_only && (
          <div className="mb-6">
            <Notice>This server is read-only. Stored results can be inspected; nothing can be started and no model call can be made.</Notice>
          </div>
        )}
        {config.error && (
          <div className="mb-6">
            <Notice tone="error">Cannot reach the API: {config.error}</Notice>
          </div>
        )}
        <ErrorBoundary key={location.pathname}>
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/runs" element={<Runs config={c} />} />
          <Route path="/runs/:runId" element={<RunDetail />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/experiments" element={<Suspense fallback={<Loading />}><Experiments /></Suspense>} />
          <Route path="/cases" element={<Cases />} />
        </Routes>
        </ErrorBoundary>
      </main>
      <footer className="mx-auto max-w-7xl px-4 pb-8 text-xs text-muted sm:px-6">
        Independent assessment project by Nitesh Sharma. Not an official Cynbit product. A passing suite does not make an agent safe.
      </footer>
    </div>
  );
}
