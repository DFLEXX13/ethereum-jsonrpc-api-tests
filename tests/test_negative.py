"""Error handling. JSON-RPC 2.0 error codes: -32700 parse error, -32600 invalid request,
-32601 method not found, -32602 invalid params.

Some checks come in pairs:
  * a "strict" test that follows the spec (marked xfail where dRPC differs - this is a documented finding),
  * a "tolerant" test that proves the server at least rejects the input cleanly.
"""
import pytest

from rpc import config
from rpc.assertions import assert_error_envelope, assert_success, first_error_item


def test_unknown_method_returns_32601(client):
    # Why: clients rely on this code to detect "method not supported by this node".
    err = assert_error_envelope(first_error_item(client.call("eth_thisMethodDoesNotExist")), request_id=1)
    assert err["code"] == -32601


# ---- invalid params -------------------------------------------------------
INVALID_PARAMS_CASES = [
    pytest.param("eth_getBalance", ["0x123", "latest"], id="address-too-short"),
    pytest.param("eth_getBalance", [], id="missing-params"),
]


@pytest.mark.parametrize("method,params", INVALID_PARAMS_CASES)
def test_invalid_params_are_rejected_with_a_clean_error(client, method, params):
    # Why (tolerant): bad input must produce a well-formed error, never a result or a crash.
    resp = client.call(method, params)
    assert resp.status in (200, 400), f"unexpected HTTP status {resp.status}"
    assert_error_envelope(first_error_item(resp), request_id=1)


@pytest.mark.spec_deviation
@pytest.mark.xfail(
    reason="dRPC answers HTTP 400 with code -32601 (for missing params the text even mentions '-32602'); the spec requires -32602.",
    strict=False,
    raises=AssertionError,
)
@pytest.mark.parametrize("method,params", INVALID_PARAMS_CASES)
def test_invalid_params_return_32602(client, method, params):
    # Why (strict): the code tells a developer "your arguments are wrong", not "method missing".
    err = assert_error_envelope(first_error_item(client.call(method, params)), request_id=1)
    assert err["code"] == -32602


# ---- malformed JSON -------------------------------------------------------
BROKEN_JSON = '{"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": ['


def test_malformed_json_is_rejected_with_a_clean_error(client):
    # Why (tolerant): a broken body must not crash the node or return a fake result.
    resp = client.post_raw(BROKEN_JSON)
    assert resp.status in (200, 400)
    assert_error_envelope(first_error_item(resp))


@pytest.mark.spec_deviation
@pytest.mark.xfail(
    reason="dRPC returns code -32601 inside a one-item array; the spec requires a single object with -32700.",
    strict=False,
    raises=AssertionError,
)
def test_malformed_json_returns_32700(client):
    # Why (strict): "parse error" tells the developer the problem is the JSON itself.
    resp = client.post_raw(BROKEN_JSON)
    assert isinstance(resp.body, dict), "a parse error must be a single object, not an array"
    err = assert_error_envelope(resp.body)
    assert err["code"] == -32700


# ---- invalid request ------------------------------------------------------
@pytest.mark.spec_deviation
@pytest.mark.xfail(
    reason="dRPC returns -32601 'method is not available' when the 'method' field is missing; spec says -32600.",
    strict=False,
    raises=AssertionError,
)
def test_request_without_method_returns_32600(client):
    # Why: a request object without "method" is structurally invalid, not "method not found".
    resp = client.post_json({"jsonrpc": "2.0", "id": 1, "params": []})
    err = assert_error_envelope(first_error_item(resp))
    assert err["code"] == -32600


@pytest.mark.spec_deviation
@pytest.mark.xfail(
    reason="dRPC answers an empty batch [] with HTTP 200 and []; the spec requires one -32600 error object.",
    strict=False,
    raises=AssertionError,
)
def test_empty_batch_returns_32600(client):
    # Why: an empty batch is an invalid request by definition.
    resp = client.post_json([])
    assert isinstance(resp.body, dict), f"expected one error object, got: {resp.text[:100]}"
    assert assert_error_envelope(resp.body)["code"] == -32600


# ---- "not found" is NOT an error -----------------------------------------
def test_unknown_transaction_hash_returns_null_result(client):
    # Why: "nothing found" is a normal answer (result: null), not an error. Apps rely on that difference.
    result = assert_success(client.call("eth_getTransactionByHash", [config.MISSING_TX_HASH]))
    assert result is None


def test_block_far_in_the_future_returns_null_result(client):
    # Why: same rule for blocks - a block that does not exist yet is null, not an error.
    result = assert_success(client.call("eth_getBlockByNumber", ["0xffffffffff", False]))
    assert result is None
