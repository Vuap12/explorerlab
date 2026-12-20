# Changelog

## 0.1.0

First release: a read-only explorer for Bitcoin, Ethereum, BNB Smart Chain,
Polygon and Solana that reads only from nodes you configure.

### Added

- Network selector with per-chain connection state, the endpoint that answered,
  the endpoints tried before it and why each failed.
- Block view with height, hash, parent, time, transaction count, size, the EVM
  gas fields and an average fee that says how many receipts it averaged.
- Transaction view with sender, recipient, value, fee and status, plus Bitcoin
  inputs and outputs, EVM calldata, selector and receipt logs, and Solana
  instructions and program logs.
- Address view with native balance, contract code and its keccak-256 hash, the
  Bitcoin UTXO set, Solana account info, and recent transactions where the node
  indexes them. Where it does not, the page says which call would be needed.
- Search that resolves a height, a block hash, a transaction hash, an address or
  an ENS name, asking the node which of block and transaction a hash is.
- Quorum mode: the same read-only call asked of every endpoint in parallel, with
  agreement, split groups and per-endpoint digests.
- An RPC page that edits the endpoint list, running the endpoint policy before
  it writes.

### Built on

- chainlab 0.3.0, which gained several endpoints per chain, `FallbackClient`
  provenance and `quorum_call` for this.
