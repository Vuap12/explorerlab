# explorerlab

A trustless multi-chain block explorer. Blocks, transactions and addresses on
Bitcoin, Ethereum, BNB Smart Chain, Polygon and Solana, read only from the nodes
**you** configure: no explorer API, no hosted indexer, no telemetry, no keys, no
transaction ever sent.

```console
$ explorerlab check
network    state        height  endpoint                     fallback
bitcoin    ok              102  127.0.0.1:18443              no
ethereum   ok                5  127.0.0.1:8545               no
bnb        ok                5  127.0.0.1:8546               no
polygon    ok                5  127.0.0.1:8547               yes
solana     ok             1044  127.0.0.1:8899               no
```

## What it refuses

| | |
| --- | --- |
| **Explorer APIs** | etherscan, bscscan, polygonscan, solscan, blockchair, mempool.space, blockstream.info, blockscout: refused by name, before a socket opens |
| **Hosted RPC** | infura, alchemy, quicknode, moralis, chainstack, ankr, publicnode, llamarpc, helius and 34 more |
| **Any other machine** | an endpoint that is not `127.0.0.1`, `localhost` or `::1` is refused unless that chain's config sets `allow_nonlocal` |
| **Writes** | the explorer holds no key and has no code path that signs or broadcasts; the only write it can make is to its own config file |

Those rules live in [chainlab](https://github.com/simomistralii/chainlab), the
library this explorer is built on: one endpoint policy, one JSON-RPC client,
one hardened HTTP server. This repository adds the views, the search, the
routing, the connection state, the fallback display and the quorum comparison,
and does not fork the adapters.

## Quick start

```bash
git clone https://github.com/simomistralii/explorerlab
cd explorerlab
pip install -e .                 # needs chainlab>=0.3.0
cd web && npm ci && npm run build && cd ..
cp explorerlab.example.json explorerlab.json   # then edit the endpoints
explorerlab check                # asks each node for its height
explorerlab serve                # http://127.0.0.1:8090
```

Two nodes is all you need to see the interesting part:

```bash
anvil --port 8545 & anvil --port 8548 &
# explorerlab.json: "ethereum": {"endpoints": ["http://127.0.0.1:8545", "http://127.0.0.1:8548"]}
```

## What each page shows

**Network.** Which endpoint answered, in what order the others were tried, how
long each took and why a fallback happened. What the adapter can and cannot do
comes from `capabilities()`, not from a promise in a README.

**Block.** Height, hash, parent, time, transaction count, size, and the gas
fields an EVM node reports (used, limit, base fee, utilisation) with the average
fee it can actually compute: gas used times the price each transaction paid,
sampled over the block's receipts and labelled with how many were sampled.

**Transaction.** Sender, recipient, value, fee and status, then the chain's own
detail: Bitcoin inputs and outputs with values from the node's prevout data,
EVM calldata, selector and receipt logs, Solana instructions and program logs.

**Address.** Native balance, contract code (with its keccak-256 code hash) and
nonce on EVM, the UTXO set on Bitcoin, owner and lamports on Solana. Recent
transactions where the node can answer them, and a plain explanation where it
cannot:

| chain | address history |
| --- | --- |
| Solana | **native**: `getSignaturesForAddress`, then `getTransaction` for direction and amount |
| Bitcoin | **not possible**: Bitcoin Core keeps no address index. `scantxoutset` gives the UTXO set, which is the balance and the unspent outputs, not the history |
| EVM | **not possible**: no standard JSON-RPC call lists an address's transactions. Contract events can be read with `eth_getLogs` over a bounded range, and the page offers exactly that, saying what it is |

**Search.** A height, a block hash, a transaction hash, an address, or a name.
Only the node can say whether a 64-character hash is a block or a transaction,
so the explorer asks: `eth_getBlockByHash`, then `eth_getTransactionByHash`.
ENS resolves through `eth_call` against the registry
`0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e` with a namehash computed here, and
says so plainly when the node has no registry (a devnet has none).

**Quorum.** Ask every endpoint for a chain the same read-only question, in
parallel, and compare the answers:

```console
$ curl 'http://127.0.0.1:8090/api/network/bnb/quorum?call=block&value=3'
{ "agree": false, "answered": 2,
  "groups": {"4b2f6f738fc76202": ["127.0.0.1:8546"], "7ba59eb7de5b2efc": ["127.0.0.1:8545"]},
  "summaries": [{"endpoint": "127.0.0.1:8546", "summary": {"number": 3, "hash": "0x3b2f…", …}}, …] }
```

`agree` is `true` when every endpoint that answered returned the same value,
`false` when they split, and `null` when fewer than two answered, because one
answer is not a comparison. Quorum is read-only by construction: the allowlist
in chainlab refuses `eth_sendRawTransaction` and friends before a socket opens.

## Configuration

`explorerlab.json`, the same shape chainlab uses:

```json
{
  "networks": ["bitcoin", "ethereum", "bnb", "polygon", "solana"],
  "chains": {
    "bitcoin": {"endpoint": "http://127.0.0.1:18443", "cookie_file": "~/.bitcoin/regtest/.cookie"},
    "ethereum": {"endpoints": ["http://127.0.0.1:8545", "http://127.0.0.1:8548"]},
    "bnb": {"endpoint": "http://127.0.0.1:8546"},
    "polygon": {"endpoint": "http://127.0.0.1:8547"},
    "solana": {"endpoint": "http://127.0.0.1:8899"}
  },
  "chain_specs": [
    {"key": "polygon", "kind": "evm", "name": "Polygon", "symbol": "POL", "network": "mainnet",
     "default_endpoint": "http://127.0.0.1:8547", "decimals": 18, "chain_id": 137, "finality_depth": 128}
  ]
}
```

Endpoints are tried top to bottom. `POST /api/config?chain=ethereum&endpoint=…`
(the RPC page in the UI) rewrites the list, running the same policy first, so a
hosted provider cannot be saved from the page either.

## How it is built

```
browser ── same origin only ──▶ explorerlab (Python)  ──▶ chainlab ──▶ your nodes
                                  routes, views, search,
                                  quorum, static files
```

* `src/explorerlab/app.py`: routing as a pure function, so every route is tested
  without a socket.
* `src/explorerlab/views.py`: one view per chain kind, pure over the adapter's
  answers, collecting the provenance of every call it makes.
* `src/explorerlab/search.py`: shape first, then the node; ENS by `eth_call`.
* `src/explorerlab/server.py`: chainlab's hardened HTTP server (loopback names
  only, cross-site POSTs refused, no-store, strict CSP) pointed at the built
  front end.
* `web/`: React + TypeScript, built with Vite into `web/dist`. The browser talks
  to this process and nothing else; there is no CDN, no font host and no
  analytics, and `tests/test_no_third_party.py` fails if that changes.

## Tests

```console
$ python -m pytest        # 46 tests, no network
$ cd web && npm test      # 9 tests (vitest + jsdom)
```

The Python tests replay recorded node answers through the real chainlab
adapters, and the route tests start a real JSON-RPC node on `127.0.0.1` for
fallback and quorum. The whole stack was also run against a real `bitcoind`
regtest, four `anvil` devnets (one of them deliberately unreachable, two of them
deliberately disagreeing) and a recorded Solana localnet: every view on this
page came from those.

## Limits, plainly

* **A browser is not a hardware wallet**, and this is not a wallet at all: no
  keys, nothing to protect but the config file.
* **Address history on Bitcoin and EVM needs an indexer.** This explorer will
  not pretend otherwise; the page says which call it would need and what it
  costs.
* **Solana in this repository's own test environment** is a recorded localnet
  node (`tools/mocknode.py`), because no validator runs on the machine it was
  built on. The adapter is chainlab's, tested against responses recorded from a
  real validator; the mock exists so the Solana path can be exercised end to
  end without one.
* **Quorum compares answers, not consensus.** Two nodes agreeing is evidence
  they are in the same state; it is not proof the state is right.
* **Unaudited.** Read the code before you trust it with a node that matters.

## Licence

MIT.
