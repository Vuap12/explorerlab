# Good first issues

1. **Markdown output for a block.** `GET /api/network/<chain>/block/<id>?format=markdown`
   returning the same fields as the page, for pasting into a review or an issue.
2. **A keyboard-first search.** `/` focuses the search box, `Esc` clears it, and
   the result opens with Enter.
3. **Persist the last network.** Remember the selected chain in `localStorage`
   so a refresh lands on the same page.
4. **Second source for the EVM average fee.** Compute it from the block's full
   transactions plus `eth_feeHistory` and show both numbers when they differ.
5. **Bitcoin address history via the local indexer, optionally.** If a chainlab
   index database is configured, read history from it and label it as indexed.
6. **Quorum history.** Keep the last N quorum comparisons in memory and show a
   timeline of when an endpoint disagreed.
7. **A `--print-url` flag for `explorerlab serve`.** Print the exact URL with the
   current network and a block height, for scripts.
