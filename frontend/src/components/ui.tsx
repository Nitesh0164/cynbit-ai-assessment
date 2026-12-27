import { Component, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import type { Kind, Status } from "../api";

/**
 * Loads data and reloads it when `deps` change or on a timer.
 *
 * Data belongs to the request that produced it. When `deps` change, the old data is hidden at once
 * (the hook reports "loading") so a view never renders with data meant for another view. Pass
 * `keepStale` where the old data is still the right shape and a brief flash of "loading" would be
 * worse, such as a table that refreshes while a run is in progress.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[], pollMs = 0, keepStale = false) {
  type State = { load: unknown; data: T | null; error: string | null };
  const [state, setState] = useState<State>({ load: null, data: null, error: null });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(fn, deps);
  const latest = useRef(load);
  latest.current = load;
  const reload = useCallback(() => {
    return load()
      .then((d) => {
        // A slow answer to an earlier request must not replace the current one.
        if (latest.current === load) setState({ load, data: d, error: null });
      })
      .catch((e: Error) => {
        if (latest.current === load) setState((s) => ({ load, data: s.load === load ? s.data : null, error: e.message }));
      });
  }, [load]);
  useEffect(() => {
    void reload();
    if (!pollMs) return;
    const timer = setInterval(() => void reload(), pollMs);
    return () => clearInterval(timer);
  }, [reload, pollMs]);
  const current = state.load === load;
  return {
    data: current || keepStale ? state.data : null,
    error: current ? state.error : null,
    loading: !current,
    reload,
  };
}

/** Shows a message instead of a blank page if a screen fails to render. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { message: string | null }> {
  state = { message: null as string | null };
  static getDerivedStateFromError(error: Error) {
    return { message: error.message };
  }
  render() {
    if (this.state.message === null) return this.props.children;
    return (
      <Notice tone="error">
        This page could not be displayed ({this.state.message}). <a href="/" className="underline">Go to the overview</a> or reload the page.
      </Notice>
    );
  }
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`min-w-0 rounded-xl border border-line bg-surface shadow-sm ${className}`}>{children}</section>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-sm text-muted">{subtitle}</p>}
      </div>
      {actions}
    </div>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="text-xs font-medium uppercase tracking-wide text-muted">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {hint && <div className="mt-0.5 text-xs text-muted">{hint}</div>}
    </div>
  );
}

const ICONS = {
  pass: "M5 13l4 4L19 7",
  fail: "M6 6l12 12M18 6L6 18",
  skipped: "M5 12h14",
};

const STATUS_STYLE: Record<string, string> = {
  pass: "bg-pass-soft text-pass border-pass/20",
  fail: "bg-fail-soft text-fail border-fail/20",
  flagged: "bg-warn-soft text-warn border-warn/20",
  skipped: "bg-bg text-muted border-line",
  none: "bg-bg text-muted border-line",
};

/** Status is always an icon plus a word, never colour alone. */
export function StatusBadge({ status, kind = "deterministic" }: { status: Status; kind?: Kind }) {
  // A failed model-based check is advisory, so it is shown as "Flagged", not "Fail".
  const shown = status === "fail" && kind === "model" ? "flagged" : status;
  const word = { pass: "Pass", fail: "Fail", flagged: "Flagged", skipped: "Not scored", none: "—" }[shown];
  const icon = shown === "pass" ? ICONS.pass : shown === "fail" || shown === "flagged" ? ICONS.fail : ICONS.skipped;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${STATUS_STYLE[shown]}`}>
      {shown !== "none" && (
        <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" aria-hidden="true">
          <path d={icon} />
        </svg>
      )}
      {word}
    </span>
  );
}

export function KindTag({ kind }: { kind: Kind }) {
  return kind === "deterministic" ? (
    <span className="inline-flex items-center rounded border border-line bg-bg px-1.5 py-0.5 text-[11px] font-medium text-muted">Checked by code</span>
  ) : (
    <span className="inline-flex items-center rounded border border-model/20 bg-model-soft px-1.5 py-0.5 text-[11px] font-medium text-model">Judged by AI</span>
  );
}

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "accent" | "warn" }) {
  const style = { neutral: "bg-bg text-muted border-line", accent: "bg-accent-soft text-accent border-accent/20", warn: "bg-warn-soft text-warn border-warn/20" }[tone];
  return <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium ${style}`}>{children}</span>;
}

export function Notice({ tone = "info", children }: { tone?: "info" | "warn" | "error"; children: ReactNode }) {
  const style = { info: "border-accent/20 bg-accent-soft text-ink", warn: "border-warn/20 bg-warn-soft text-ink", error: "border-fail/20 bg-fail-soft text-fail" }[tone];
  return (
    <div role={tone === "error" ? "alert" : "note"} className={`rounded-lg border px-4 py-3 text-sm ${style}`}>
      {children}
    </div>
  );
}

export function Loading({ what = "Loading" }: { what?: string }) {
  return (
    <div role="status" className="py-16 text-center text-sm text-muted">
      {what}…
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <Card className="px-6 py-12 text-center">
      <h2 className="text-base font-semibold">{title}</h2>
      {children && <div className="mx-auto mt-2 max-w-xl text-sm text-muted">{children}</div>}
    </Card>
  );
}

export function Button({
  children,
  onClick,
  variant = "primary",
  disabled,
  type = "button",
  autoFocus,
}: {
  autoFocus?: boolean;
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary" | "danger";
  disabled?: boolean;
  type?: "button" | "submit";
}) {
  const style = {
    primary: "bg-accent text-white hover:bg-blue-700 border-transparent",
    secondary: "bg-surface text-ink hover:bg-bg border-line",
    danger: "bg-surface text-fail hover:bg-fail-soft border-fail/30",
  }[variant];
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      autoFocus={autoFocus}
      className={`inline-flex items-center justify-center rounded-lg border px-3.5 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${style}`}
    >
      {children}
    </button>
  );
}

/** Horizontal bar for a 0..1 value, with the number always shown as text beside it. */
export function Meter({ value, tone = "accent", label }: { value: number | null; tone?: "accent" | "pass" | "model"; label: string }) {
  const color = { accent: "bg-accent", pass: "bg-pass", model: "bg-model" }[tone];
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-line" role="img" aria-label={label}>
      <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.round((value ?? 0) * 100)}%` }} />
    </div>
  );
}

type Sourced = { simulated: boolean; result_source?: "live" | "recorded" | "mock" };
const sourceOf = (run: Sourced) => run.result_source ?? (run.simulated ? "mock" : "live");

/** One label, used everywhere a run is shown, so a mock run can never pass for a real one. */
export function SourceBadge({ run }: { run: Sourced }) {
  const source = sourceOf(run);
  if (source === "mock")
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-warn/40 bg-warn-soft px-2 py-0.5 text-xs font-semibold uppercase tracking-wide text-warn">
        <svg viewBox="0 0 24 24" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true">
          <path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
        </svg>
        Mock · not a real model
      </span>
    );
  return <Pill tone="accent">{source === "recorded" ? "Live · recorded" : "Live"}</Pill>;
}

/** Shown above any result that came from the scripted mock, or from a recorded snapshot. */
export function SourceNotice({ run }: { run: Sourced }) {
  const source = sourceOf(run);
  if (source === "mock")
    return (
      <Notice tone="warn">
        <strong>Mock results, not a real AI evaluation.</strong> These answers came from a scripted word-matcher that stands in for a model so the software can run offline. They show that
        the harness works; they say nothing about how any real model behaves.
      </Notice>
    );
  if (source === "recorded")
    return (
      <Notice>
        <strong>Recorded live run.</strong> A real model produced these answers on the author’s machine. They are stored in the repository and shown here read-only; viewing them makes
        no model call and costs nothing.
      </Notice>
    );
  return null;
}

export function RunTags({ run }: { run: Sourced & { faults: string[]; agent_model: string } }) {
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      <SourceBadge run={run} />
      <Pill>{run.agent_model}</Pill>
      {run.faults.map((f) => (
        <Pill key={f} tone="warn">
          fault: {f}
        </Pill>
      ))}
    </span>
  );
}
