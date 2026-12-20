"""The explorer's views.

One function per chain kind for blocks, transactions and addresses. Everything
here is a pure function of an adapter's answers: no caching, no writes, no
second data source. The provenance of every answer is collected as the view is
built, so the page can say which endpoint answered and which ones were tried
first.

The one rule that shapes the address view: a node that keeps no address index
cannot list an address's history, and this module says so instead of showing an
empty list that looks like "no transactions".
"""

from __future__ import annotations

import statistics
from typing import Any

from chainlab.adapters.base import ChainAdapter
from chainlab.adapters.bitcoin import BitcoinAdapter
from chainlab.crypto import secp256k1
from chainlab.crypto.keccak import keccak_256
from chainlab.errors import RpcError, ValidationError
from chainlab.units import format_units


def hexint(value: Any, default: int | None = None) -> int | None:
    """An integer from a JSON-RPC hex string (or an int, or a decimal string)."""
    if value is None:
        return default
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    text = str(value)
    try:
        return int(text, 16) if text.startswith("0x") else int(text)
    except ValueError:
        return default


class Source:
    """Collects where a view's answers came from, across every call it makes."""

    def __init__(self, adapter: ChainAdapter) -> None:
        self.adapter = adapter
        self.attempts: list[dict[str, Any]] = []
        self.used: list[str] = []
        self.fallback = False
        self.calls = 0

    def note(self) -> None:
        self.calls += 1
        provenance = self.adapter.provenance()
        for attempt in provenance["attempts"]:
            self.attempts.append(attempt)
            if not attempt["ok"]:
                self.fallback = True
        endpoint = provenance.get("endpoint")
        if endpoint and (not self.used or self.used[-1] != endpoint):
            self.used.append(endpoint)

    def call(self, method: str, *params: Any) -> Any:
        value = self.adapter.client.call(method, *params)
        self.note()
        return value

    def batch(self, calls: list[tuple[str, list[Any]]]) -> list[Any]:
        values = self.adapter.client.batch(calls)
        self.note()
        return values

    def as_dict(self) -> dict[str, Any]:
        return {
            "chain": self.adapter.chain,
            "endpoint": self.used[-1] if self.used else self.adapter.endpoint,
            "endpoints_used": self.used,
            "fallback": self.fallback,
            "calls": self.calls,
            "attempts": self.attempts,
        }


def amount(spec: Any, value: int | None) -> dict[str, Any] | None:
    if value is None:
        return None
    return {
        "amount": str(value),
        "formatted": format_units(int(value), spec.decimals),
        "symbol": spec.symbol,
    }


def _fee_summary(fees: list[int]) -> dict[str, Any]:
    return {
        "samples": len(fees),
        "average": str(int(statistics.fmean(fees))) if fees else None,
        "average_gwei": _gwei(int(statistics.fmean(fees))) if fees else None,
        "min": str(min(fees)) if fees else None,
        "max": str(max(fees)) if fees else None,
    }


def _gwei(wei: int | None) -> str | None:
    """Wei in gwei, because 96162021975574 wei is a number nobody reads."""
    if wei is None:
        return None
    return f"{wei / 1_000_000_000:,.3f}".replace(",", " ")


def _input_sender(inputs: list[dict[str, Any]]) -> str | None:
    """The sender of a Bitcoin transaction, when its inputs name one address."""
    spendable = [item for item in inputs if not item.get("coinbase")]
    if not spendable:
        return "coinbase (a mining reward)"
    addresses = [item["address"] for item in spendable if item.get("address")]
    if len(spendable) == 1 and addresses:
        return str(addresses[0])
    if addresses:
        return f"{len(spendable)} inputs from {len(set(addresses))} addresses"
    return None


# -- blocks ---------------------------------------------------------------
def block_view(adapter: ChainAdapter, identifier: int | str) -> dict[str, Any]:
    source = Source(adapter)
    if adapter.kind == "evm":
        block = _evm_block(adapter, source, identifier)
    elif adapter.kind == "bitcoin":
        block = _bitcoin_block(adapter, source, identifier)
    elif adapter.kind == "solana":
        block = _solana_block(adapter, source, identifier)
    else:
        raise ValidationError(f"{adapter.chain}: no block view for a {adapter.kind} node")
    return {"view": "block", "chain": adapter.chain, "block": block, "source": source.as_dict()}


def _evm_block(adapter: ChainAdapter, source: Source, identifier: int | str) -> dict[str, Any]:
    if isinstance(identifier, int):
        payload = source.call("eth_getBlockByNumber", hex(identifier), False)
    elif identifier in {"latest", "pending", "safe", "finalized", "earliest"}:
        payload = source.call("eth_getBlockByNumber", identifier, False)
    else:
        payload = source.call("eth_getBlockByHash", identifier, False)
    if payload is None:
        raise ValidationError(f"block {identifier!r} not found on {adapter.chain}")

    txids = list(payload.get("transactions") or [])
    gas_used = hexint(payload.get("gasUsed"))
    gas_limit = hexint(payload.get("gasLimit"))
    fees: list[int] = []
    # The average fee is not a field a node keeps: it is gas used times the
    # price each transaction paid, which lives in the receipts. Sample the
    # first transactions of the block rather than fetching all of them, and
    # say how many were sampled.
    sample = txids[:20]
    if sample:
        try:
            receipts = source.batch([("eth_getTransactionReceipt", [txid]) for txid in sample])
        except (RpcError, Exception):  # noqa: BLE001 - a fee average is not worth failing a block
            receipts = []
        for receipt in receipts:
            if not isinstance(receipt, dict):
                continue
            used = hexint(receipt.get("gasUsed"))
            price = hexint(receipt.get("effectiveGasPrice"))
            if price is None:
                price = hexint(receipt.get("gasPrice"))
            if used is not None and price is not None:
                fees.append(used * price)

    return {
        "height": hexint(payload.get("number")),
        "hash": payload.get("hash"),
        "parent_hash": payload.get("parentHash"),
        "timestamp": hexint(payload.get("timestamp")),
        "tx_count": len(txids),
        "txids": txids[:100],
        "size": hexint(payload.get("size")),
        "gas": {
            "used": gas_used,
            "limit": gas_limit,
            "base_fee": hexint(payload.get("baseFeePerGas")),
            "base_fee_gwei": _gwei(hexint(payload.get("baseFeePerGas"))),
            "utilization": round(gas_used / gas_limit, 4) if gas_used and gas_limit else None,
        },
        "fee": {
            **_fee_summary(fees),
            "note": (
                f"average over the first {len(sample)} transaction receipts, not the whole block"
                if len(txids) > len(sample)
                else "average over every transaction receipt in the block"
            ),
        },
        "miner": payload.get("miner"),
        "difficulty": hexint(payload.get("difficulty")),
        "extra": {
            "state_root": payload.get("stateRoot"),
            "receipts_root": payload.get("receiptsRoot"),
            "logs_bloom_bytes": 256 if payload.get("logsBloom") else 0,
        },
    }


def _bitcoin_block(adapter: ChainAdapter, source: Source, identifier: int | str) -> dict[str, Any]:
    block_hash = identifier
    if isinstance(identifier, int):
        block_hash = source.call("getblockhash", identifier)
    payload = source.call("getblock", block_hash, 1)
    if not payload:
        raise ValidationError(f"block {identifier!r} not found on {adapter.chain}")
    height = int(payload["height"])
    txids = list(payload.get("tx") or [])
    fee: dict[str, Any] = {"samples": 0, "average": None, "min": None, "max": None, "note": ""}
    try:
        stats = source.call("getblockstats", height)
    except (RpcError, Exception):  # noqa: BLE001 - stats need undo data; a block view does not
        stats = None
    if isinstance(stats, dict):
        fee = {
            "samples": int(stats.get("txs", len(txids))),
            "average": str(int(stats.get("avgfee", 0))),
            "min": str(int(stats.get("minfee", 0))),
            "max": str(int(stats.get("maxfee", 0))),
            "note": "from getblockstats, which needs the node's undo data",
        }
    else:
        fee["note"] = "this node did not answer getblockstats, so no fee average is shown"
    return {
        "height": height,
        "hash": payload.get("hash"),
        "parent_hash": payload.get("previousblockhash"),
        "timestamp": payload.get("time"),
        "tx_count": len(txids),
        "txids": txids[:100],
        "size": payload.get("size"),
        "extra": {
            "weight": payload.get("weight"),
            "difficulty": payload.get("difficulty"),
            "merkle_root": payload.get("merkleroot"),
            "version": payload.get("version"),
            "nonce": payload.get("nonce"),
            "bits": payload.get("bits"),
            "chainwork": payload.get("chainwork"),
        },
        "fee": fee,
    }


def _solana_block(adapter: ChainAdapter, source: Source, identifier: int | str) -> dict[str, Any]:
    slot = identifier
    if isinstance(slot, str):
        if not slot.isascii() or not slot.isdigit():
            raise ValidationError(f"{slot!r} is not a slot number; a Solana block is identified by slot")
        slot = int(slot)
    payload = source.call(
        "getBlock",
        slot,
        {
            "encoding": "jsonParsed",
            "transactionDetails": "signatures",
            "rewards": False,
            "maxSupportedTransactionVersion": 0,
        },
    )
    if payload is None:
        raise ValidationError(f"slot {slot} not found on {adapter.chain}")
    signatures = list(payload.get("signatures") or [])
    return {
        "height": slot,
        "hash": payload.get("blockhash"),
        "parent_hash": payload.get("previousBlockhash"),
        "timestamp": payload.get("blockTime"),
        "tx_count": len(signatures),
        "txids": signatures[:100],
        "size": None,
        "extra": {
            "parent_slot": payload.get("parentSlot"),
            "rewards_present": bool(payload.get("rewards")),
            "block_height": payload.get("blockHeight"),
        },
        "fee": {"samples": 0, "average": None, "min": None, "max": None,
                "note": "a Solana node reports the fee per transaction, not a per-block average"},
    }


# -- transactions ---------------------------------------------------------
def transaction_view(adapter: ChainAdapter, txid: str) -> dict[str, Any]:
    source = Source(adapter)
    transaction = adapter.get_transaction(txid)
    source.note()
    if adapter.kind == "evm":
        details = _evm_transaction_details(adapter, source, txid, transaction.raw)
    elif adapter.kind == "bitcoin":
        details = _bitcoin_transaction_details(adapter, source, txid, transaction.raw)
    elif adapter.kind == "solana":
        details = _solana_transaction_details(transaction.raw)
    else:
        raise ValidationError(f"{adapter.chain}: no transaction view for a {adapter.kind} node")
    fee = details.pop("fee_amount", None)
    sender = transaction.from_address
    if sender is None and details.get("kind") == "bitcoin":
        sender = _input_sender(list(details.get("inputs") or []))
    return {
        "view": "transaction",
        "chain": adapter.chain,
        "transaction": {
            "txid": transaction.txid,
            "block_height": transaction.block_height,
            "block_time": transaction.block_time,
            "from": sender,
            "to": transaction.to_address,
            "value": amount(adapter.spec, transaction.value),
            "fee": amount(adapter.spec, fee if fee is not None else transaction.fee),
            "status": transaction.status,
            "details": details,
        },
        "source": source.as_dict(),
    }


def _evm_transaction_details(
    adapter: ChainAdapter, source: Source, txid: str, raw: Any
) -> dict[str, Any]:
    receipt = None
    try:
        receipt = source.call("eth_getTransactionReceipt", txid)
    except (RpcError, Exception):  # noqa: BLE001 - a pending transaction has no receipt yet
        receipt = None
    gas_used = hexint((receipt or {}).get("gasUsed"))
    effective = hexint((receipt or {}).get("effectiveGasPrice")) or hexint((raw or {}).get("gasPrice"))
    fee_amount = gas_used * effective if gas_used is not None and effective is not None else None
    data = str((raw or {}).get("input") or "0x")
    logs = []
    for item in (receipt or {}).get("logs") or []:
        logs.append(
            {
                "index": hexint(item.get("logIndex")),
                "address": item.get("address"),
                "topics": item.get("topics") or [],
                "data": item.get("data"),
            }
        )
    return {
        "kind": "evm",
        "nonce": hexint((raw or {}).get("nonce")),
        "gas_limit": hexint((raw or {}).get("gas")),
        "gas_used": gas_used,
        "gas_price": effective,
        "status_from_receipt": (
            "success" if hexint((receipt or {}).get("status")) == 1
            else "failed" if receipt else "pending"
        ),
        "contract_address": (receipt or {}).get("contractAddress"),
        "input": {
            "selector": data[:10] if len(data) >= 10 else None,
            "bytes": max(0, (len(data) - 2) // 2) if data.startswith("0x") else 0,
            "data": data if len(data) <= 2 + 2 * 512 else data[: 2 + 2 * 512] + "…",
        },
        "logs": logs,
        "logs_note": "logs come from the transaction receipt on this node",
        "fee_amount": fee_amount,
    }


def _bitcoin_transaction_details(
    adapter: ChainAdapter, source: Source, txid: str, raw: Any
) -> dict[str, Any]:
    # Verbosity 1, which the adapter asks for, carries no input values; the fee
    # needs them, so ask again at verbosity 2 and keep verbosity 1 as the
    # fallback when a node refuses (an old Core, or txindex off).
    payload = raw or {}
    try:
        detailed = source.call("getrawtransaction", txid, 2)
    except Exception:  # noqa: BLE001 - a missing detail must not hide the transaction
        detailed = None
    if isinstance(detailed, dict):
        payload = detailed
    inputs: list[dict[str, Any]] = []
    total_in = 0
    every_input_known = True
    for vin in payload.get("vin") or []:
        if vin.get("coinbase"):
            inputs.append({"coinbase": True, "value": None, "address": None, "txid": None, "vout": None})
            every_input_known = False
            continue
        prevout = vin.get("prevout") or {}
        script = prevout.get("scriptPubKey") or {}
        value = prevout.get("value")
        satoshis = int(round(float(value) * 100_000_000)) if value is not None else None
        if satoshis is None:
            every_input_known = False
        else:
            total_in += satoshis
        inputs.append(
            {
                "txid": vin.get("txid"),
                "vout": vin.get("vout"),
                "address": script.get("address"),
                "type": script.get("type"),
                "value": satoshis,
                "sequence": vin.get("sequence"),
            }
        )
    outputs: list[dict[str, Any]] = []
    total_out = 0
    for index, vout in enumerate(payload.get("vout") or []):
        script = vout.get("scriptPubKey") or {}
        satoshis = int(round(float(vout.get("value", 0)) * 100_000_000))
        total_out += satoshis
        outputs.append(
            {
                "n": vout.get("n", index),
                "address": script.get("address"),
                "type": script.get("type"),
                "value": satoshis,
                "script_hex": script.get("hex"),
                "spent": None,
            }
        )
    fee_amount = total_in - total_out if every_input_known and total_in >= total_out else None
    return {
        "kind": "bitcoin",
        "inputs": inputs,
        "outputs": outputs,
        "total_in": total_in if every_input_known else None,
        "total_out": total_out,
        "size": payload.get("size"),
        "vsize": payload.get("vsize"),
        "weight": payload.get("weight"),
        "confirmations": payload.get("confirmations"),
        "locktime": payload.get("locktime"),
        "inputs_note": (
            "input values come from the node's prevout data; without txindex=1 they are missing"
            if not every_input_known
            else ""
        ),
        "fee_amount": fee_amount,
    }


def _solana_transaction_details(raw: Any) -> dict[str, Any]:
    payload = raw or {}
    message = (payload.get("transaction") or {}).get("message") or {}
    meta = payload.get("meta") or {}
    instructions = []
    for item in message.get("instructions") or []:
        parsed = item.get("parsed")
        instructions.append(
            {
                "program": item.get("program") or item.get("programId"),
                "program_id": item.get("programId"),
                "type": parsed.get("type") if isinstance(parsed, dict) else None,
                "accounts": item.get("accounts") or [],
                "data": item.get("data") if not isinstance(parsed, dict) else None,
                "parsed": parsed if isinstance(parsed, dict) else None,
                "stack_height": item.get("stackHeight"),
            }
        )
    keys = []
    for entry in message.get("accountKeys") or []:
        if isinstance(entry, dict):
            keys.append({"pubkey": entry.get("pubkey"), "signer": entry.get("signer"),
                         "writable": entry.get("writable")})
        else:
            keys.append({"pubkey": entry, "signer": None, "writable": None})
    return {
        "kind": "solana",
        "slot": payload.get("slot"),
        "instructions": instructions,
        "accounts": keys,
        "logs": (meta.get("logMessages") or [])[:60],
        "compute_units": meta.get("computeUnitsConsumed"),
        "err": meta.get("err"),
        "signers": [key["pubkey"] for key in keys if key["signer"]],
        "fee_amount": int(meta.get("fee", 0)) if meta.get("fee") is not None else None,
        "instructions_note": "instructions come from the node's jsonParsed encoding",
    }


# -- addresses ------------------------------------------------------------
def address_view(
    adapter: ChainAdapter, address: str, *, scan_logs: bool = False, range_blocks: int = 1000
) -> dict[str, Any]:
    source = Source(adapter)
    if adapter.kind == "evm":
        body = _evm_address(adapter, source, address, scan_logs=scan_logs, range_blocks=range_blocks)
    elif adapter.kind == "bitcoin":
        body = _bitcoin_address(adapter, source, address)
    elif adapter.kind == "solana":
        body = _solana_address(adapter, source, address)
    else:
        raise ValidationError(f"{adapter.chain}: no address view for a {adapter.kind} node")
    return {
        "view": "address",
        "chain": adapter.chain,
        "address": address,
        "account": body,
        "source": source.as_dict(),
    }


def _evm_address(
    adapter: ChainAdapter,
    source: Source,
    address: str,
    *,
    scan_logs: bool,
    range_blocks: int,
) -> dict[str, Any]:
    # One normalised address for every call in this view: the node sees the
    # checksummed form everywhere, and the page shows the same one.
    checked = secp256k1.validate_address(address)
    balance = adapter.get_balance(checked)
    source.note()
    code = source.call("eth_getCode", checked, "latest")
    nonce = source.call("eth_getTransactionCount", checked, "latest")
    is_contract = bool(code) and code not in {"0x", "0x0"}
    body: dict[str, Any] = {
        "address": checked,
        "balance": amount(adapter.spec, balance.amount),
        "nonce": hexint(nonce),
        "contract": {
            "is_contract": is_contract,
            "code_size": max(0, (len(code) - 2) // 2) if code and code.startswith("0x") else 0,
            # EIP-1052's code hash, computed here from the bytes the node returned.
            "code_hash": (
                "0x" + keccak_256(bytes.fromhex(code[2:])).hex()
                if is_contract and code.startswith("0x")
                else None
            ),
        },
        "history": {
            "state": "unavailable",
            "reason": (
                "An EVM node keeps no address index. It answers a balance and a code lookup, but "
                "there is no standard JSON-RPC call that lists an address's transactions."
            ),
            "alternative": (
                "Contract events can be read with eth_getLogs filtered by address over a bounded "
                "block range, and an archive node's trace/debug API can list native transfers if "
                "you run one. This explorer does the first, below."
            ),
        },
    }
    if scan_logs:
        tip = adapter.get_block_height()
        source.note()
        start = max(0, tip - max(1, min(range_blocks, 5000)))
        try:
            logs = source.call(
                "eth_getLogs",
                {"address": checked, "fromBlock": hex(start), "toBlock": "latest"},
            )
        except RpcError as exc:
            body["logs"] = {"state": "error", "reason": exc.message}
        else:
            items = []
            for item in (logs or [])[:100]:
                items.append(
                    {
                        "block": hexint(item.get("blockNumber")),
                        "txid": item.get("transactionHash"),
                        "address": item.get("address"),
                        "topics": item.get("topics") or [],
                        "log_index": hexint(item.get("logIndex")),
                    }
                )
            body["logs"] = {
                "state": "native",
                "from_block": start,
                "to_block": tip,
                "count": len(logs or []),
                "items": items,
                "note": (
                    "events only, from eth_getLogs over the range shown; native value transfers "
                    "leave no log and are not in this list"
                ),
            }
    return body


def _bitcoin_address(adapter: ChainAdapter, source: Source, address: str) -> dict[str, Any]:
    balance = adapter.get_balance(address)
    source.note()
    if not isinstance(adapter, BitcoinAdapter):
        raise ValidationError(f"{adapter.chain}: the UTXO set comes from a Bitcoin node")
    utxos = adapter.get_utxos(address)
    source.note()
    return {
        "balance": amount(adapter.spec, balance.amount),
        "note": balance.note,
        "utxos": [
            {
                "txid": item["txid"],
                "vout": item["vout"],
                "value": amount(adapter.spec, item["value"]),
                "height": item.get("height"),
            }
            for item in utxos[:100]
        ],
        "utxo_count": len(utxos),
        "history": {
            "state": "unavailable",
            "reason": (
                "Bitcoin Core keeps no address index. scantxoutset answers the UTXO set, which is "
                "the balance and the unspent outputs, but it cannot list what an address spent."
            ),
            "alternative": (
                "A local index (chainlab's indexer, or any indexer you run) is the only way to "
                "answer that from your own data."
            ),
        },
    }


def _solana_address(adapter: ChainAdapter, source: Source, address: str) -> dict[str, Any]:
    balance = adapter.get_balance(address)
    source.note()
    info = None
    try:
        info = source.call("getAccountInfo", address, {"encoding": "jsonParsed"})
    except RpcError:
        info = None
    value = (info or {}).get("value") if isinstance(info, dict) else None
    history = adapter.get_history(address, limit=25)
    source.note()
    details: dict[str, Any] = {
        "owner": (value or {}).get("owner"),
            "executable": (value or {}).get("executable"),
            "lamports": (value or {}).get("lamports"),
            "data_len": len(((value or {}).get("data") or {}).get("parsed") or [])
            if isinstance((value or {}).get("data"), dict)
            else None,
        "rent_epoch": (value or {}).get("rentEpoch"),
    }
    return {
        "balance": amount(adapter.spec, balance.amount),
        "account": details,
        "history": {
            "state": "native",
            "reason": "",
            "items": [
                {
                    "txid": entry.txid,
                    "slot": entry.block_height,
                    "block_time": entry.block_time,
                    "direction": entry.direction,
                    "counterparty": entry.counterparty,
                    "amount": amount(adapter.spec, entry.amount),
                    "fee": amount(adapter.spec, entry.fee),
                }
                for entry in history
            ],
            "note": "getSignaturesForAddress on your node: a Solana node keeps this index itself",
        },
    }
