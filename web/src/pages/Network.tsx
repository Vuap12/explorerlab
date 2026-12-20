import { networkPath } from "../api";
import { useResource } from "../hooks";
import { AttemptList, Badge, ErrorBox, Loading, Panel, StatusLine } from "../components";
import { QuorumPanel } from "../QuorumPanel";
import { numberText } from "../format";
import { routeHash } from "../router";
import type { NetworkPayload } from "../types";

export function NetworkPage({ chain }: { chain: string }) {
  const { data, error, loading } = useResource<NetworkPayload>(networkPath(chain, ""));
  if (loading) return <Loading what="the network" />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  return (
    <div className="stack">
      <header className="page-head">
        <div>
          <div className="eyebrow">{data.kind} node</div>
          <h1>
            {data.name} <span className="muted mono">{data.symbol}</span>
          </h1>
        </div>
        <div className="page-head-meta">
          <StatusLine status={data.status} />
        </div>
      </header>

      <Panel title="Node">
        <div className="fields">
          <div className="field">
            <div className="field-label">endpoints, in the order tried</div>
            <div className="field-value">
              <ol className="endpoint-list">
                {data.endpoints.map((endpoint, index) => (
                  <li key={endpoint} className="mono">
                    <span className="muted">{index + 1}.</span> {endpoint}
                    {data.status.endpoint === endpoint ? <Badge tone="good">answered</Badge> : null}
                  </li>
                ))}
              </ol>
            </div>
          </div>
          <div className="field">
            <div className="field-label">last probe</div>
            <div className="field-value">
              <AttemptList attempts={data.status.attempts ?? []} />
            </div>
          </div>
          <div className="field">
            <div className="field-label">network</div>
            <div className="field-value mono">{data.network}</div>
          </div>
          <div className="field">
            <div className="field-label">chain id</div>
            <div className="field-value mono">
              {data.status.chain_id ?? data.chain_id ?? "—"}
              {data.status.chain_id_matches === false ? <Badge tone="bad">mismatch</Badge> : null}
            </div>
          </div>
          <div className="field">
            <div className="field-label">finality depth</div>
            <div className="field-value mono">{numberText(data.finality_depth)} blocks</div>
          </div>
          <div className="field">
            <div className="field-label">non-local endpoints</div>
            <div className="field-value mono">{data.allow_nonlocal ? "allowed for this chain" : "refused"}</div>
          </div>
          <div className="field">
            <div className="field-label">latest</div>
            <div className="field-value">
              <a className="link" href={routeHash({ name: "block", chain, id: "latest" })}>
                open the latest block
              </a>
            </div>
          </div>
        </div>
        {data.notes ? <p className="muted small">{data.notes}</p> : null}
      </Panel>

      <Panel title="What this adapter can do">
        <table className="table">
          <tbody>
            {Object.entries(data.capabilities).map(([key, value]) => (
              <tr key={key}>
                <td className="mono muted">{key}</td>
                <td>{value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      {data.quorum ? (
        <Panel title="Quorum mode" aside={<Badge tone="good">two or more endpoints</Badge>}>
          <QuorumPanel chain={chain} endpoints={data.endpoints} />
        </Panel>
      ) : (
        <Panel title="Quorum mode">
          <p className="muted">
            {data.kind === "evm"
              ? "Add a second endpoint for this chain and quorum mode becomes available: every call can be asked of both nodes and the answers compared."
              : "Quorum mode compares EVM JSON-RPC answers between nodes, so it applies to Ethereum, BNB Chain and Polygon."}
          </p>
        </Panel>
      )}
    </div>
  );
}
