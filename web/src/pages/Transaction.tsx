import { networkPath } from "../api";
import { useResource } from "../hooks";
import { Badge, Copy, ErrorBox, Field, HashLink, Loading, Panel, SourceLine } from "../components";
import { amountText, formatTime, groupDigits, numberText, shortHash } from "../format";
import { routeHash } from "../router";
import type { TransactionView } from "../types";

type Detail = Record<string, unknown>;

function asArray(value: unknown): Detail[] {
  return Array.isArray(value) ? (value as Detail[]) : [];
}

function BitcoinDetails({ details, chain }: { details: Detail; chain: string }) {
  const inputs = asArray(details.inputs);
  const outputs = asArray(details.outputs);
  return (
    <>
      <Panel title={`Inputs (${inputs.length})`}>
        <table className="table">
          <thead>
            <tr>
              <th>#</th>
              <th>from</th>
              <th>value (sats)</th>
              <th>outpoint</th>
            </tr>
          </thead>
          <tbody>
            {inputs.map((input, index) => (
              <tr key={index}>
                <td className="mono muted">{index}</td>
                <td className="mono">
                  {input.coinbase ? (
                    <Badge tone="warn">coinbase</Badge>
                  ) : input.address ? (
                    <a className="link mono" href={routeHash({ name: "address", chain, address: String(input.address) })}>
                      {String(input.address)}
                    </a>
                  ) : (
                    <span className="muted">script not decodable to an address</span>
                  )}
                </td>
                <td className="mono">{input.value === null ? "—" : groupDigits(String(input.value))}</td>
                <td className="mono muted">
                  {input.txid ? `${shortHash(String(input.txid), 8, 6)}:${input.vout}` : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {details.inputs_note ? <p className="muted small">{String(details.inputs_note)}</p> : null}
      </Panel>
      <Panel title={`Outputs (${outputs.length})`}>
        <table className="table">
          <thead>
            <tr>
              <th>#</th>
              <th>to</th>
              <th>type</th>
              <th>value (sats)</th>
            </tr>
          </thead>
          <tbody>
            {outputs.map((output, index) => (
              <tr key={index}>
                <td className="mono muted">{index}</td>
                <td className="mono">
                  {output.address ? (
                    <a className="link mono" href={routeHash({ name: "address", chain, address: String(output.address) })}>
                      {String(output.address)}
                    </a>
                  ) : (
                    <span className="muted">no address (OP_RETURN or non-standard script)</span>
                  )}
                </td>
                <td className="mono muted">{String(output.type ?? "—")}</td>
                <td className="mono">{groupDigits(String(output.value))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </>
  );
}

function EvmDetails({ details }: { details: Detail }) {
  const logs = asArray(details.logs);
  const input = (details.input ?? {}) as Detail;
  return (
    <>
      <Panel title="Call">
        <div className="fields">
          <Field label="selector">{String(input.selector ?? "no calldata")}</Field>
          <Field label="calldata bytes">{numberText(input.bytes as number)}</Field>
          <Field label="gas used">{numberText(details.gas_used as number)}</Field>
          <Field label="gas limit">{numberText(details.gas_limit as number)}</Field>
          <Field label="effective gas price">{groupDigits(String(details.gas_price ?? "—"))} wei</Field>
          <Field label="nonce">{numberText(details.nonce as number)}</Field>
          {details.contract_address ? (
            <Field label="contract created">{String(details.contract_address)}</Field>
          ) : null}
          <Field label="calldata" wide>
            <code className="code-block">{String(input.data ?? "0x")}</code>
          </Field>
        </div>
      </Panel>
      <Panel title={`Logs (${logs.length})`} aside={<span className="muted">from the receipt on this node</span>}>
        {logs.length === 0 ? (
          <p className="muted">This transaction emitted no logs.</p>
        ) : (
          <div className="logs">
            {logs.map((log, index) => (
              <div className="log" key={index}>
                <div className="mono small">
                  <span className="muted">#{String(log.index)}</span> {String(log.address)}
                </div>
                <ul className="topics">
                  {asArray(log.topics).map((topic, topicIndex) => (
                    <li key={topicIndex} className="mono small">
                      {String(topic)}
                    </li>
                  ))}
                </ul>
                <div className="mono small muted break">{String(log.data)}</div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </>
  );
}

function SolanaDetails({ details }: { details: Detail }) {
  const instructions = asArray(details.instructions);
  const logs = Array.isArray(details.logs) ? (details.logs as string[]) : [];
  return (
    <>
      <Panel title={`Instructions (${instructions.length})`}>
        <div className="instructions">
          {instructions.map((instruction, index) => (
            <div className="instruction" key={index}>
              <div className="mono">
                <span className="muted">#{index}</span> {String(instruction.program ?? instruction.program_id)}
                {instruction.type ? <Badge>{String(instruction.type)}</Badge> : null}
              </div>
              {instruction.parsed ? (
                <pre className="code-block">{JSON.stringify(instruction.parsed, null, 2)}</pre>
              ) : (
                <div className="mono small muted break">{String(instruction.data ?? "")}</div>
              )}
            </div>
          ))}
        </div>
      </Panel>
      <Panel title="Program logs" aside={<span className="muted">first {logs.length}</span>}>
        <pre className="code-block">{logs.join("\n") || "no logs"}</pre>
      </Panel>
    </>
  );
}

export function TransactionPage({ chain, hash }: { chain: string; hash: string }) {
  const { data, error, loading } = useResource<TransactionView>(networkPath(chain, `tx/${encodeURIComponent(hash)}`));
  if (loading) return <Loading what="the transaction" />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;
  const tx = data.transaction;
  const details = tx.details ?? {};
  const kind = String(details.kind ?? "");
  return (
    <div className="stack">
      <header className="page-head">
        <div>
          <div className="eyebrow">{chain} transaction</div>
          <h1 className="mono hash-title break">{tx.txid}</h1>
        </div>
        <Copy value={tx.txid} />
      </header>

      <Panel title="Transaction">
        <div className="fields">
          <Field label="status">
            <Badge tone={tx.status === "success" || tx.status === "confirmed" ? "good" : tx.status === "pending" ? "warn" : "bad"}>
              {tx.status}
            </Badge>
          </Field>
          <Field label="block">
            {tx.block_height === null ? (
              <span className="muted">not mined yet</span>
            ) : kind === "solana" ? (
              <span className="mono">slot {numberText(tx.block_height)}</span>
            ) : (
              <HashLink value={`#${tx.block_height}`} href={routeHash({ name: "block", chain, id: String(tx.block_height) })} />
            )}
          </Field>
          <Field label="time" mono={false}>
            {formatTime(tx.block_time)}
          </Field>
          <Field label="from">
            {tx.from ? (
              <a className="link mono" href={routeHash({ name: "address", chain, address: tx.from })}>
                {tx.from}
              </a>
            ) : (
              <span className="muted">—</span>
            )}
          </Field>
          <Field label="to">
            {tx.to ? (
              <a className="link mono" href={routeHash({ name: "address", chain, address: tx.to })}>
                {tx.to}
              </a>
            ) : (
              <span className="muted">{kind === "evm" ? "contract creation" : "—"}</span>
            )}
          </Field>
          <Field label={kind === "bitcoin" ? "total output" : "value"}>{amountText(tx.value)}</Field>
          <Field label="fee">{amountText(tx.fee)}</Field>
        </div>
        <SourceLine source={data.source} />
      </Panel>

      {kind === "bitcoin" ? <BitcoinDetails details={details} chain={chain} /> : null}
      {kind === "evm" ? <EvmDetails details={details} /> : null}
      {kind === "solana" ? <SolanaDetails details={details} /> : null}
    </div>
  );
}
