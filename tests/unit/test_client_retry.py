"""Offline tests for the retry policy (no network, no waiting).

Goal: prove that retries help with real network trouble, and can NEVER hide a wrong answer.
"""
import pytest
import requests

from rpc.client import EndpointUnavailable, RpcClient

OK_BODY = '{"jsonrpc":"2.0","id":1,"result":"0x1"}'


def make_response(status, text=OK_BODY, headers=None):
    r = requests.Response()
    r.status_code = status
    r._content = text.encode()
    r.headers.update(headers or {})
    return r


class ScriptedSession:
    """Returns (or raises) the scripted items one by one and counts the calls."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls = 0

    def post(self, *args, **kwargs):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def client_for(session, attempts=3):
    return RpcClient(url="http://fake", session=session, max_attempts=attempts, sleep=lambda s: None)


def test_retries_after_503_and_returns_the_later_good_answer():
    # Why: a short outage must not fail the run.
    session = ScriptedSession(make_response(503, ""), make_response(200))
    resp = client_for(session).call("eth_chainId")
    assert resp.status == 200 and session.calls == 2


def test_retries_after_connection_error_and_timeout():
    # Why: dropped connections and timeouts are the classic "flaky network" cases.
    session = ScriptedSession(requests.ConnectionError("reset"), requests.Timeout("slow"), make_response(200))
    assert client_for(session).call("eth_chainId").status == 200
    assert session.calls == 3


def test_retries_after_rate_limit_429():
    # Why: the free public endpoint rate-limits; waiting and retrying is the correct reaction.
    session = ScriptedSession(make_response(429, '{"error":{"code":15}}'), make_response(200))
    assert client_for(session).call("eth_chainId").status == 200


def test_does_not_retry_when_server_gives_a_real_error_answer():
    # Why: an HTTP 400 with a JSON-RPC error is a real answer. Retrying could hide a real bug.
    error_body = '{"jsonrpc":"2.0","id":1,"error":{"code":-32601,"message":"nope"}}'
    session = ScriptedSession(make_response(400, error_body), make_response(200))
    resp = client_for(session).call("eth_nope")
    assert resp.status == 400 and session.calls == 1


def test_does_not_retry_when_200_contains_wrong_content():
    # Why: a wrong value in a 200 response must reach the test and fail it, not be retried until it "looks right".
    wrong = '{"jsonrpc":"2.0","id":1,"result":"0x5"}'
    session = ScriptedSession(make_response(200, wrong), make_response(200))
    resp = client_for(session).call("eth_chainId")
    assert resp.body["result"] == "0x5" and session.calls == 1


def test_raises_instead_of_passing_when_all_attempts_fail():
    # Why: if the endpoint stays down, the test must FAIL loudly, never silently pass or skip.
    session = ScriptedSession(*[make_response(503, "") for _ in range(3)])
    with pytest.raises(EndpointUnavailable):
        client_for(session, attempts=3).call("eth_chainId")
    assert session.calls == 3
