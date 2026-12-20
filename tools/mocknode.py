"""A recorded Solana localnet node, for development and for the tests.

This is not a validator. It answers the JSON-RPC calls the explorer makes with
deterministic data derived from a hash, so a machine without the Solana
toolchain can still exercise the Solana path end to end: block, transaction,
balance, account and signature history. Every value it returns is synthetic and
says so in ``getVersion``.

The real adapter is chainlab's, tested against responses recorded from a real
validator; this file exists so the explorer's own routes, views and fallback
behaviour can be run without one.

    python tools/mocknode.py --port 8899
"""

from __future__ import annotations

import argparse
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

SYSTEM_PROGRAM = "11111111111111111111111111111111"
LAMPORTS_PER_SOL = 1_000_000_000

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58(data: bytes) -> str:
    number = int.from_bytes(data, "big")
    out = ""
    while number:
        number, remainder = divmod(number, 58)
        out = ALPHABET[remainder] + out
    padding = len(data) - len(data.lstrip(b"\x00"))
    return "1" * padding + (out or "1")


def digest(label: str, size: int) -> bytes:
    material = hashlib.sha256(label.encode()).digest()
    while len(material) < size:
        material += hashlib.sha256(material).digest()
    return material[:size]


def address(index: int) -> str:
    return b58(digest(f"explorerlab-address-{index}", 32))


def signature(slot: int, index: int) -> str:
    return b58(digest(f"explorerlab-signature-{slot}-{index}", 64))


FIRST_SLOT = 40
LAST_SLOT = 44
BASE_TIME = 1_766_000_000
FEE_LAMPORTS = 5_000
TRANSFER_LAMPORTS = 250_000_000


def block_payload(slot: int) -> dict[str, Any]:
    signatures = [signature(slot, index) for index in range(2)]
    return {
        "blockhash": b58(digest(f"explorerlab-blockhash-{slot}", 32)),
        "previousBlockhash": b58(digest(f"explorerlab-blockhash-{slot - 1}", 32)),
        "parentSlot": slot - 1,
        "blockTime": BASE_TIME + slot,
        "blockHeight": slot + 1000,
        "signatures": signatures,
        "rewards": [],
    }


def transaction_payload(slot: int, index: int) -> dict[str, Any]:
    sender = address(1)
    recipient = address(2)
    return {
        "slot": slot,
        "blockTime": BASE_TIME + slot,
        "transaction": {
            "message": {
                "accountKeys": [
                    {"pubkey": sender, "signer": True, "writable": True},
                    {"pubkey": recipient, "signer": False, "writable": True},
                    {"pubkey": SYSTEM_PROGRAM, "signer": False, "writable": False},
                ],
                "instructions": [
                    {
                        "program": "system",
                        "programId": SYSTEM_PROGRAM,
                        "stackHeight": None,
                        "parsed": {
                            "type": "transfer",
                            "info": {
                                "destination": recipient,
                                "lamports": TRANSFER_LAMPORTS,
                                "source": sender,
                            },
                        },
                    }
                ],
            },
            "signatures": [signature(slot, index)],
        },
        "meta": {
            "err": None,
            "fee": FEE_LAMPORTS,
            "preBalances": [10 * LAMPORTS_PER_SOL, 1 * LAMPORTS_PER_SOL, 1],
            "postBalances": [10 * LAMPORTS_PER_SOL - TRANSFER_LAMPORTS - FEE_LAMPORTS,
                             1 * LAMPORTS_PER_SOL + TRANSFER_LAMPORTS, 1],
            "computeUnitsConsumed": 150,
            "logMessages": [
                f"Program {SYSTEM_PROGRAM} invoke [1]",
                f"Program log: Transfer {TRANSFER_LAMPORTS} lamports",
                f"Program {SYSTEM_PROGRAM} success",
            ],
        },
    }


class Node:
    """The state the mock node serves, keyed the way a validator keys it."""

    def __init__(self) -> None:
        self.signatures: dict[str, dict[str, Any]] = {}
        for slot in range(FIRST_SLOT, LAST_SLOT + 1):
            for index in range(2):
                self.signatures[signature(slot, index)] = transaction_payload(slot, index)

    def answer(self, method: str, params: list[Any]) -> Any:
        if method == "getVersion":
            return {"solana-core": "2.1.0 (explorerlab mock node)", "feature-set": 0}
        if method == "getHealth":
            return "ok"
        if method == "getSlot":
            return LAST_SLOT
        if method == "getBlockHeight":
            return LAST_SLOT + 1000
        if method == "getEpochInfo":
            return {"epoch": 0, "slotIndex": LAST_SLOT, "slotsInEpoch": 432_000, "absoluteSlot": LAST_SLOT}
        if method == "getBlock":
            slot = int(params[0])
            if not FIRST_SLOT <= slot <= LAST_SLOT:
                return None
            return block_payload(slot)
        if method == "getTransaction":
            return self.signatures.get(str(params[0]))
        if method == "getBalance":
            return {"context": {"slot": LAST_SLOT}, "value": 12_500_000_000}
        if method == "getAccountInfo":
            return {
                "context": {"slot": LAST_SLOT},
                "value": {
                    "lamports": 12_500_000_000,
                    "owner": SYSTEM_PROGRAM,
                    "executable": False,
                    "rentEpoch": 0,
                    "space": 0,
                    "data": {"program": "system", "parsed": [], "space": 0},
                },
            }
        if method == "getSignaturesForAddress":
            limit = 25
            options = params[1] if len(params) > 1 else {}
            if isinstance(options, dict) and isinstance(options.get("limit"), int):
                limit = options["limit"]
            items = []
            for slot in range(LAST_SLOT, FIRST_SLOT - 1, -1):
                for index in range(2):
                    items.append(
                        {
                            "signature": signature(slot, index),
                            "slot": slot,
                            "blockTime": BASE_TIME + slot,
                            "err": None,
                            "memo": None,
                            "confirmationStatus": "finalized",
                        }
                    )
            return items[:limit]
        if method == "getFeeForMessage":
            return {"context": {"slot": LAST_SLOT}, "value": FEE_LAMPORTS}
        if method == "getLatestBlockhash":
            return {
                "context": {"slot": LAST_SLOT},
                "value": {"blockhash": block_payload(LAST_SLOT)["blockhash"], "lastValidBlockHeight": LAST_SLOT + 150},
            }
        raise KeyError(method)


class Handler(BaseHTTPRequestHandler):
    node: Node

    def log_message(self, *args: Any) -> None:
        return None

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        requests = body if isinstance(body, list) else [body]
        answers = []
        for request in requests:
            method = request.get("method", "")
            params = request.get("params") or []
            try:
                result = self.node.answer(method, params)
                answers.append({"jsonrpc": "2.0", "id": request.get("id"), "result": result})
            except KeyError:
                answers.append(
                    {
                        "jsonrpc": "2.0",
                        "id": request.get("id"),
                        "error": {"code": -32601, "message": f"method not found: {method}"},
                    }
                )
        raw = json.dumps(answers if isinstance(body, list) else answers[0]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def serve(host: str = "127.0.0.1", port: int = 8899) -> None:
    handler = type("BoundHandler", (Handler,), {"node": Node()})
    server = ThreadingHTTPServer((host, port), handler)
    print(f"mock solana node on http://{host}:{port} (synthetic data, not a validator)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def start_in_thread(port: int = 0) -> tuple[ThreadingHTTPServer, int]:
    """For the tests: a node on a free port, already serving."""
    handler = type("BoundHandler", (Handler,), {"node": Node()})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, int(server.server_address[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="a recorded Solana localnet node")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8899)
    args = parser.parse_args()
    serve(args.host, args.port)
