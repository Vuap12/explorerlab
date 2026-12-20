import { routeHash } from "../router";
import { numberText, shortHash } from "../format";
import { Badge, StateDot } from "../components";
import type { NetworksPayload } from "../types";

export function Home({ networks }: { networks: NetworksPayload | null }) {
  if (!networks) return <div className="loading">asking your nodes for their height…</div>;
  return (
    <div className="stack">
      <section className="hero">
        <h1>Read the chain from the chain.</h1>
        <p>
          Every block, transaction and address on this page was read with a JSON-RPC call to a node you
          configured: no explorer API, no hosted indexer, no CDN, no telemetry. The process serving this page
          is the process talking to your nodes.
        </p>
      </section>

      <div className="cards">
        {networks.networks.map((network) => {
          const status = network.status;
          return (
            <a key={network.chain} className="card" href={routeHash({ name: "network", chain: network.chain })}>
              <div className="card-head">
                <span className="card-title">
                  {network.name}
                  <span className="muted mono"> {network.symbol}</span>
                </span>
                <StateDot state={status.state} />
              </div>
              <div className="card-body">
                <div className="card-metric">
                  <span className="muted">{network.kind === "solana" ? "slot" : "height"}</span>
                  <span className="mono big">{status.state === "ok" ? numberText(status.height ?? status.slot) : "—"}</span>
                </div>
                <div className="card-meta mono">
                  {status.state === "ok" ? (
                    <>
                      {status.endpoint}
                      {status.fallback ? <Badge tone="warn">fallback</Badge> : null}
                    </>
                  ) : (
                    <span className="bad">{status.error ? shortHash(status.error, 60, 0) : "unreachable"}</span>
                  )}
                </div>
                <div className="card-meta muted">
                  {network.network} · {network.endpoints.length} endpoint{network.endpoints.length === 1 ? "" : "s"}
                </div>
              </div>
            </a>
          );
        })}
      </div>

      <section className="panel">
        <header className="panel-head">
          <h2>What this explorer does not do</h2>
        </header>
        <ul className="plain-list">
          <li>
            <strong>No explorer API.</strong> Not Etherscan, BscScan, Polygonscan, Solscan, mempool.space or
            Blockstream. The endpoint policy refuses those hosts by name, in chainlab, before a socket opens.
          </li>
          <li>
            <strong>No hosted indexer.</strong> Blocks and transactions are asked of the node directly. Where a
            node keeps no address index, the address page says so instead of showing an empty list.
          </li>
          <li>
            <strong>No keys, no writes.</strong> This explorer holds no key and sends no transaction. The only
            write it can make is to its own config file, from the RPC page.
          </li>
          <li>
            <strong>No telemetry.</strong> Nothing loads from another domain: the fonts, the styles and the
            script are all served by this process.
          </li>
        </ul>
      </section>
    </div>
  );
}
