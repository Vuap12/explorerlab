"""Search: shape first, then the node."""

from __future__ import annotations

import pytest
from chainlab.errors import ValidationError

from explorerlab.search import namehash, resolve, resolve_ens
from explorerlab.views import Source
from tests.support import adapter_for

# Published ENS namehashes (EIP-137). If these two match, the implementation is
# the standard's, not something that merely looks like a hash.
NAMEHASH_VECTORS = {
    "eth": "0x93cdeb708b7545dc668eb9280176169d1c33cfd8ed6f04690a0bcc88a93fc4ae",
    "vitalik.eth": "0xee6c4522aab0003e8d14cd40a6af439055fd2577951148c14b6cea9a53475835",
}


@pytest.mark.parametrize("name, expected", NAMEHASH_VECTORS.items())
def test_namehash_matches_the_published_vectors(name: str, expected: str) -> None:
    assert namehash(name) == expected


def test_ens_resolution_reads_the_registry_then_the_resolver() -> None:
    adapter = adapter_for(
        "ethereum",
        [
            {"method": "eth_getCode", "params": ["0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e", "latest"], "result": "0x6080"},
            {
                "method": "eth_call",
                "params": [
                    {
                        "to": "0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e",
                        "data": "0x0178b8bf" + namehash("vitalik.eth")[2:],
                    },
                    "latest",
                ],
                "result": "0x0000000000000000000000004976fb03c32e5b8cfe2b6ccb31c09ba78ebaba41",
            },
            {
                "method": "eth_call",
                "params": [
                    {
                        "to": "0x4976fb03c32e5b8cfe2b6ccb31c09ba78ebaba41",
                        "data": "0x3b3b57de" + namehash("vitalik.eth")[2:],
                    },
                    "latest",
                ],
                "result": "0x000000000000000000000000d8da6bf26964af9d7eed9e03e53415d37aa96045",
            },
        ],
    )
    address = resolve_ens(adapter, Source(adapter), "vitalik.eth")
    assert address.lower() == "0xd8da6bf26964af9d7eed9e03e53415d37aa96045"


def test_ens_says_so_when_the_node_has_no_registry() -> None:
    adapter = adapter_for(
        "ethereum",
        [{"method": "eth_getCode", "params": ["0x00000000000C2E074eC69A0dFb2997BA6C7d2e1e", "latest"], "result": "0x"}],
    )
    with pytest.raises(ValidationError) as caught:
        resolve_ens(adapter, Source(adapter), "vitalik.eth")
    assert "no ENS registry" in str(caught.value)


def test_a_height_is_a_block() -> None:
    adapter = adapter_for("ethereum", [])
    assert resolve(adapter, "12345").kind == "block"


def test_an_evm_address_is_an_address_without_asking_the_node() -> None:
    adapter = adapter_for("ethereum", [])
    found = resolve(adapter, "0x70997970C51812dc3A010C7d01b50e0d17dc79C8")
    assert found.kind == "address"
    assert adapter.client.attempts == ()


def test_a_64_character_hash_is_resolved_by_asking_which_one_exists() -> None:
    block_hash = "0x" + "ab" * 32
    adapter = adapter_for(
        "ethereum",
        [
            {"method": "eth_getBlockByHash", "params": [block_hash, False], "result": {"number": "0x1"}},
            {"method": "eth_getTransactionByHash", "params": [block_hash], "result": None},
        ],
    )
    assert resolve(adapter, block_hash).kind == "block"

    tx_hash = "0x" + "cd" * 32
    adapter = adapter_for(
        "ethereum",
        [
            {"method": "eth_getBlockByHash", "params": [tx_hash, False], "result": None},
            {"method": "eth_getTransactionByHash", "params": [tx_hash], "result": {"hash": tx_hash}},
        ],
    )
    assert resolve(adapter, tx_hash).kind == "transaction"


def test_a_hash_that_is_neither_says_both_calls_were_tried() -> None:
    missing = "0x" + "ef" * 32
    adapter = adapter_for(
        "ethereum",
        [
            {"method": "eth_getBlockByHash", "params": [missing, False], "result": None},
            {"method": "eth_getTransactionByHash", "params": [missing], "result": None},
        ],
    )
    with pytest.raises(ValidationError) as caught:
        resolve(adapter, missing)
    assert "eth_getBlockByHash" in str(caught.value)


def test_a_bitcoin_transaction_id_is_a_transaction_and_needs_txindex() -> None:
    txid = "4c10219c88234b3123233482ba3e247c3f76e35850bfef5f8e2e60a6e3df05e1"
    adapter = adapter_for(
        "bitcoin",
        [{"method": "getrawtransaction", "params": [txid, True], "result": {"txid": txid}}],
    )
    assert resolve(adapter, txid).kind == "transaction"

    adapter = adapter_for(
        "bitcoin",
        [
            {"method": "getrawtransaction", "params": [txid, True], "result": None},
            {"method": "getblock", "params": [txid], "result": None},
        ],
    )
    with pytest.raises(ValidationError) as caught:
        resolve(adapter, txid)
    assert "txindex=1" in str(caught.value)


def test_a_bech32_address_is_an_address() -> None:
    adapter = adapter_for("bitcoin", [])
    assert resolve(adapter, "bcrt1qrsrkmc9xg394mtlk0cdavu7ts22qth7su38y60").kind == "address"


def test_a_solana_signature_and_address_are_told_apart_by_length() -> None:
    adapter = adapter_for("solana", [])
    signature = "nfkza8CdewwfmceEhD87dkZSihwEH4kgUWtUEGF5b2S6btzRRWUMRpteiYunZ544KzL9SeCziXqKa5Z2r3UDHH7"
    address = "9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM"
    assert resolve(adapter, signature).kind == "transaction"
    assert resolve(adapter, address).kind == "address"


def test_nonsense_is_refused_with_what_was_expected() -> None:
    adapter = adapter_for("ethereum", [])
    with pytest.raises(ValidationError) as caught:
        resolve(adapter, "0xnothex")
    assert "not hexadecimal" in str(caught.value)
    with pytest.raises(ValidationError) as caught:
        resolve(adapter, "0x1234")
    assert "40" in str(caught.value) and "64" in str(caught.value)
