import type { ReactNode } from "react";
import type { Attempt, Source, Status } from "./types";

export function Field({
  label,
  children,
  mono = true,
  wide = false,
}: {
  label: string;
  children: ReactNode;
  mono?: boolean;
  wide?: boolean;
}) {
  return (
    <div className={`field${wide ? " field-wide" : ""}`}>
      <div className="field-label">{label}</div>
      <div className={`field-value${mono ? " mono" : ""}`}>{children}</div>
    </div>
  );
}

export function Panel({
  title,
  children,
  aside,
}: {
  title: string;
  children: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <section className="panel">
      <header className="panel-head">
        <h2>{title}</h2>
        {aside ? <div className="panel-aside">{aside}</div> : null}
      </header>
      {children}
    </section>
  );
}

export function StateDot({ state }: { state: string }) {
  const label = state === "ok" ? "connected" : state === "down" ? "unreachable" : "unknown";
  return (
    <span className={`dot dot-${state}`} title={label}>
      <span className="dot-mark" aria-hidden="true" />
      {label}
    </span>
  );
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="error-box" role="alert">
      <strong>That did not work.</strong>
      <p>{error}</p>
    </div>
  );
}

export function Loading({ what }: { what: string }) {
  return <div className="loading">reading {what} from your node…</div>;
}

export function Copy({ value }: { value: string }) {
  return (
    <button
      type="button"
      className="copy"
      onClick={() => {
        void navigator.clipboard?.writeText(value);
      }}
      title="copy"
    >
      copy
    </button>
  );
}

export function AttemptList({ attempts }: { attempts: Attempt[] }) {
  if (attempts.length === 0) return null;
  return (
    <ul className="attempts">
      {attempts.map((attempt, index) => (
        <li key={`${attempt.endpoint}-${index}`} className={attempt.ok ? "ok" : "failed"}>
          <span className="mono">{attempt.endpoint}</span>
          {attempt.ok ? (
            <span className="muted"> answered in {attempt.ms ?? "?"} ms</span>
          ) : (
            <span className="bad"> failed: {attempt.error ?? "no answer"}</span>
          )}
        </li>
      ))}
    </ul>
  );
}

/**
 * The provenance line: every result says which endpoint answered, and says so
 * again when the first endpoint in the list did not.
 */
export function SourceLine({ source }: { source: Source }) {
  return (
    <div className={`source${source.fallback ? " source-fallback" : ""}`}>
      <span className="source-label">{source.fallback ? "fell back to" : "answered by"}</span>
      <span className="mono">{source.endpoint}</span>
      {source.fallback ? (
        <span className="muted"> (an earlier endpoint in the list did not answer)</span>
      ) : null}
      <details className="source-detail">
        <summary>
          {source.attempts.length} attempt{source.attempts.length === 1 ? "" : "s"} across {source.calls ?? 1} call
          {(source.calls ?? 1) === 1 ? "" : "s"}
        </summary>
        <AttemptList attempts={source.attempts} />
      </details>
    </div>
  );
}

export function StatusLine({ status }: { status: Status }) {
  return (
    <div className="status-line">
      <StateDot state={status.state} />
      {status.state === "ok" ? (
        <>
          <span className="muted">height</span>
          <span className="mono">{status.height ?? "—"}</span>
          <span className="muted">via</span>
          <span className="mono">{status.endpoint}</span>
          <span className="muted">{status.latency_ms ?? "?"} ms</span>
          {status.fallback ? <span className="badge badge-warn">fallback</span> : null}
          {status.chain_id_matches === false ? (
            <span className="badge badge-bad">chain id mismatch</span>
          ) : null}
        </>
      ) : (
        <span className="bad">{status.error ?? "no answer"}</span>
      )}
    </div>
  );
}

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "good" | "warn" | "bad" }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function HashLink({ value, href }: { value: string; href: string }) {
  return (
    <a className="mono link" href={href} title={value}>
      {value}
    </a>
  );
}
