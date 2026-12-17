"""Happy-path checks: the node answers correctly to valid, common requests."""
import time

import pytest

from rpc import config
from rpc.assertions import ADDRESS, HASH32, assert_quantity, assert_success


@pytest.mark.smoke
def test_eth_chain_id_is_mainnet(client):
    # Why: proves the endpoint is alive AND is really Ethereum mainnet (chain id 1), not a testnet.
    result = assert_success(client.call("eth_chainId"))
    assert result == "0x1"


def test_eth_block_number_is_valid_hex_and_realistic(client):
    # Why: block height is the heartbeat of the chain; it must be well-formed hex and plausible.
    height = assert_quantity(assert_success(client.call("eth_blockNumber")), "eth_blockNumber")
    assert height > 20_000_000, "mainnet is far past block 20M; a small number means a stale/wrong node"


@pytest.mark.slow
def test_eth_block_number_grows_over_time(client):
    # Why: a node that is stuck on one block looks alive but is useless. Blocks come every ~12 s.
    first = assert_quantity(assert_success(client.call("eth_blockNumber")))
    deadline = time.monotonic() + 40
    latest = first
    while time.monotonic() < deadline and latest <= first:
        time.sleep(4)
        latest = assert_quantity(assert_success(client.call("eth_blockNumber")))
    assert latest > first, f"block number did not grow in 40 s (stayed at {first})"


def test_eth_get_balance_of_known_contract_is_valid_hex(client):
    # Why: checks a state query (not just chain metadata) and the hex format of big numbers (wei).
    result = assert_success(client.call("eth_getBalance", [config.KNOWN_ADDRESS, "latest"]))
    assert assert_quantity(result, "balance") > 0, "WETH contract always holds ETH"


def test_eth_get_block_by_number_latest_has_required_fields_and_types(latest_block):
    # Why: apps parse this object field by field; a missing or mistyped field breaks them.
    block = latest_block
    assert block is not None, "'latest' block must exist"
    for name in ("number", "timestamp", "gasLimit", "gasUsed", "baseFeePerGas", "difficulty", "size"):
        assert_quantity(block.get(name), name)
    for name in ("hash", "parentHash", "stateRoot", "transactionsRoot", "receiptsRoot", "sha3Uncles"):
        assert isinstance(block.get(name), str) and HASH32.match(block[name]), f"{name} is not a 32-byte hash"
    assert ADDRESS.match(block.get("miner", "")), "miner is not an address"
    assert isinstance(block.get("transactions"), list)
    assert all(HASH32.match(t) for t in block["transactions"]), "with full=false, transactions must be hashes"
    assert int(block["gasUsed"], 16) <= int(block["gasLimit"], 16), "gasUsed cannot exceed gasLimit"


def test_block_fetched_by_number_and_by_hash_is_the_same_block(client, latest_block):
    # Why: two different lookup paths must agree. We use a block 64 behind head so a reorg cannot confuse us.
    number = hex(int(latest_block["number"], 16) - 64)
    by_number = assert_success(client.call("eth_getBlockByNumber", [number, False]))
    by_hash = assert_success(client.call("eth_getBlockByHash", [by_number["hash"], False]))
    assert by_hash["hash"] == by_number["hash"]
    assert by_hash["number"] == number


def test_eth_gas_price_is_positive_hex(client):
    # Why: wallets use this to suggest fees; zero or malformed output would break fee estimation.
    assert assert_quantity(assert_success(client.call("eth_gasPrice")), "gasPrice") > 0


def test_eth_call_reads_weth_decimals(client):
    # Why: eth_call runs contract code. WETH.decimals() is a stable, known answer: 18.
    result = assert_success(
        client.call("eth_call", [{"to": config.KNOWN_ADDRESS, "data": "0x313ce567"}, "latest"])
    )
    assert int(result, 16) == 18


def test_known_historic_transaction_is_returned_with_expected_data(client):
    # Why: history is immutable, so this is a stable positive twin of the "missing transaction" test.
    tx = assert_success(client.call("eth_getTransactionByHash", [config.KNOWN_TX_HASH]))
    assert tx is not None, "the first mainnet transaction must be found"
    assert tx["hash"] == config.KNOWN_TX_HASH
    assert int(tx["blockNumber"], 16) == config.KNOWN_TX_BLOCK
