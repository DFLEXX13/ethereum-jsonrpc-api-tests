"""Batch requests: several calls in one HTTP request (saves round trips, used by many dApps)."""
import pytest

from rpc import config
from rpc.assertions import assert_quantity


def test_batch_of_three_methods_returns_one_answer_per_request(client):
    # Why: the spec says each request in a batch gets its own response, matched by `id` (order may differ).
    resp = client.batch(
        [("eth_chainId", []), ("eth_blockNumber", []), ("eth_getBalance", [config.KNOWN_ADDRESS, "latest"])]
    )
    assert resp.status == 200
    body = resp.body
    assert isinstance(body, list) and len(body) == 3, f"expected 3 responses, got: {resp.text[:200]}"
    by_id = {item["id"]: item for item in body}
    assert set(by_id) == {1, 2, 3}
    assert all("error" not in item and item["jsonrpc"] == "2.0" for item in body)
    assert by_id[1]["result"] == "0x1"
    assert_quantity(by_id[2]["result"])
    assert_quantity(by_id[3]["result"])


@pytest.mark.spec_deviation
@pytest.mark.xfail(
    reason="dRPC rejects the WHOLE batch (HTTP 400, -32601 for every item) if one method is unknown; "
    "JSON-RPC 2.0 says only the bad item should get an error.",
    strict=False,
    raises=AssertionError,
)
def test_batch_with_one_unknown_method_fails_only_that_item(client):
    # Why: one bad request must not poison the good ones in the same batch.
    resp = client.batch([("eth_chainId", []), ("eth_doesNotExist", [])])
    body = resp.body
    assert isinstance(body, list) and len(body) == 2
    by_id = {item["id"]: item for item in body}
    assert by_id[1].get("result") == "0x1"
    assert by_id[2]["error"]["code"] == -32601
