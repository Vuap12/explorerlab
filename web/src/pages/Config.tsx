import { useState } from "react";
import { ApiError, post } from "../api";
import { useResource } from "../hooks";
import { Badge, ErrorBox, Loading, Panel } from "../components";
import type { ConfigPayload } from "../types";

export function ConfigPage() {
  const { data, error, loading, reload } = useResource<ConfigPayload>("/api/config");
  const [chain, setChain] = useState<string>("");
  const [text, setText] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (loading) return <Loading what="the configuration" />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const selected = chain || data.chains[0]?.chain || "";
  const current = data.chains.find((entry) => entry.chain === selected);

  async function save() {
    const endpoints = text
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    if (endpoints.length === 0) {
      setFailure("give at least one endpoint");
      return;
    }
    const query = new URLSearchParams({ chain: selected });
    for (const endpoint of endpoints) query.append("endpoint", endpoint);
    setBusy(true);
    setFailure(null);
    setMessage(null);
    try {
      await post<ConfigPayload>(`/api/config?${query.toString()}`);
      setMessage(`Saved ${endpoints.length} endpoint(s) for ${selected}. Every page now uses them.`);
      setText("");
      reload();
    } catch (problem) {
      setFailure(problem instanceof ApiError ? problem.message : String(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      <header className="page-head">
        <div>
          <div className="eyebrow">configuration</div>
          <h1>Your nodes, in order</h1>
        </div>
        <div className="page-head-meta mono muted break">{data.config_path}</div>
      </header>

      <Panel title="Endpoints per chain" aside={<span className="muted">tried top to bottom</span>}>
        <table className="table">
          <thead>
            <tr>
              <th>chain</th>
              <th>endpoints</th>
              <th>non-local</th>
              <th>auth</th>
            </tr>
          </thead>
          <tbody>
            {data.chains.map((entry) => (
              <tr key={entry.chain}>
                <td>
                  {entry.name} <span className="muted mono">{entry.symbol}</span>
                  <div className="muted small mono">{entry.kind} · {entry.network}</div>
                </td>
                <td>
                  <ol className="endpoint-list">
                    {entry.endpoints.map((endpoint) => (
                      <li key={endpoint} className="mono">
                        {endpoint}
                      </li>
                    ))}
                  </ol>
                </td>
                <td>{entry.allow_nonlocal ? <Badge tone="warn">allowed</Badge> : <span className="muted">refused</span>}</td>
                <td className="mono muted">{entry.auth}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      <Panel title="Replace a chain's endpoint list">
        <p className="muted">
          This writes to the config file above, and the policy runs first: a hosted provider or explorer is
          refused here exactly as it is refused on a request. A node on another machine also needs{" "}
          <code>allow_nonlocal</code> for its chain.
        </p>
        <div className="form">
          <label>
            <span>chain</span>
            <select
              value={selected}
              onChange={(event) => {
                setChain(event.target.value);
                setText("");
              }}
            >
              {data.chains.map((entry) => (
                <option key={entry.chain} value={entry.chain}>
                  {entry.name}
                </option>
              ))}
            </select>
          </label>
          <label className="grow">
            <span>endpoints, one per line{current ? ` (now: ${current.endpoints.length})` : ""}</span>
            <textarea
              rows={4}
              value={text}
              placeholder={(current?.endpoints ?? []).join("\n")}
              onChange={(event) => setText(event.target.value)}
            />
          </label>
          <button type="button" onClick={() => void save()} disabled={busy}>
            {busy ? "saving…" : "save"}
          </button>
        </div>
        {message ? <p className="good">{message}</p> : null}
        {failure ? <ErrorBox error={failure} /> : null}
      </Panel>

      <Panel title="The rule">
        <ul className="plain-list">
          <li>{data.policy.note}</li>
          <li>
            <strong>{data.policy.hosted_providers_and_explorers_refused} hosts</strong> are refused by name
            before a socket opens, and {data.policy.local_only.toLowerCase()}.
          </li>
          <li>This explorer is read-only: no keys, no signing, no transaction is ever sent.</li>
        </ul>
      </Panel>
    </div>
  );
}
