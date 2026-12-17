"""Reusable checks. Each helper verifies the JSON-RPC envelope first, then returns the payload."""
import re

from rpc.client import RpcResponse

# JSON-RPC "quantity": 0x-prefixed hex, no leading zeros (0x0 is the only zero).
QUANTITY = re.compile(r"^0x(0|[1-9a-f][0-9a-f]*)$")
HASH32 = re.compile(r"^0x[0-9a-f]{64}$")
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")


def assert_quantity(value, name="value"):
    assert isinstance(value, str) and QUANTITY.match(value), f"{name} is not a valid hex quantity: {value!r}"
    return int(value, 16)


def assert_success(resp: RpcResponse, request_id=1):
    """HTTP 200 + valid JSON-RPC 2.0 success envelope. Returns `result` (may be None)."""
    assert resp.status == 200, f"expected HTTP 200, got {resp.status}: {resp.text[:200]}"
    body = resp.body
    assert isinstance(body, dict), f"response is not a JSON object: {resp.text[:200]}"
    assert body.get("jsonrpc") == "2.0", f"bad jsonrpc field: {body.get('jsonrpc')!r}"
    assert body.get("id") == request_id, f"id mismatch: sent {request_id!r}, got {body.get('id')!r}"
    assert "error" not in body, f"unexpected error: {body.get('error')}"
    assert "result" in body, f"no 'result' in response: {body}"
    return body["result"]


def assert_error_envelope(item, request_id=None):
    """A single JSON-RPC error object: jsonrpc, id, error{code:int, message:str}, and no result."""
    assert isinstance(item, dict), f"error response is not a JSON object: {item!r}"
    assert item.get("jsonrpc") == "2.0", f"bad jsonrpc field: {item.get('jsonrpc')!r}"
    assert "result" not in item, f"error response must not contain 'result': {item}"
    err = item.get("error")
    assert isinstance(err, dict), f"no 'error' object: {item}"
    assert isinstance(err.get("code"), int), f"error.code must be an integer: {err}"
    assert isinstance(err.get("message"), str) and err["message"], f"error.message must be text: {err}"
    if request_id is not None:
        assert item.get("id") == request_id, f"id mismatch: sent {request_id!r}, got {item.get('id')!r}"
    return err


def first_error_item(resp: RpcResponse):
    """Some servers wrap a single error in a one-item array. Accept both shapes."""
    body = resp.body
    assert body is not None, f"response is not JSON: {resp.text[:200]}"
    if isinstance(body, list):
        assert len(body) >= 1, "empty array instead of an error response"
        return body[0]
    return body
