"""Tiny JSON-RPC client with a careful retry policy.

Why retries are limited to transport problems:
  A test must never turn green because we retried until the answer "looked right".
  So we retry ONLY when we got no usable answer at all (timeout, connection error,
  HTTP 429/502/503/504). If the server answers with a real JSON-RPC response -
  even a wrong one - we return it immediately and let the test judge it.
  If all attempts fail, we raise EndpointUnavailable and the test FAILS (never skips).
"""
import json
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

import requests

from rpc import config

RETRY_STATUSES = {429, 502, 503, 504}


class EndpointUnavailable(Exception):
    """The endpoint gave no usable answer after all attempts."""


@dataclass
class RpcResponse:
    status: int
    text: str
    elapsed_ms: float

    @property
    def body(self) -> Any:
        """Parsed JSON, or None if the body is not valid JSON."""
        try:
            return json.loads(self.text)
        except ValueError:
            return None


class RpcClient:
    def __init__(
        self,
        url: str = config.RPC_URL,
        timeout: float = config.REQUEST_TIMEOUT_S,
        max_attempts: int = config.MAX_ATTEMPTS,
        backoff: float = config.BACKOFF_S,
        rate_limit_wait: float = config.RATE_LIMIT_WAIT_S,
        session: Optional[requests.Session] = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.url = url
        self.timeout = timeout
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.rate_limit_wait = rate_limit_wait
        self.session = session or requests.Session()
        self.sleep = sleep
        self.requests_sent = 0

    # --- low level -------------------------------------------------------
    def post_raw(self, payload: "str | bytes") -> RpcResponse:
        """Send raw bytes/text as the HTTP body (lets tests send broken JSON)."""
        if isinstance(payload, str):
            payload = payload.encode()
        last_problem = "no attempt made"
        for attempt in range(1, self.max_attempts + 1):
            self.requests_sent += 1
            try:
                resp = self.session.post(
                    self.url,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=self.timeout,
                )
            except (requests.ConnectionError, requests.Timeout) as exc:
                last_problem = f"{type(exc).__name__}: {exc}"
                resp = None
            else:
                if resp.status_code not in RETRY_STATUSES:
                    return RpcResponse(
                        status=resp.status_code,
                        text=resp.text,
                        elapsed_ms=resp.elapsed.total_seconds() * 1000,
                    )
                last_problem = f"HTTP {resp.status_code}"
            if attempt < self.max_attempts:
                self.sleep(self._wait_time(attempt, resp))
        raise EndpointUnavailable(
            f"{self.url} gave no usable answer after {self.max_attempts} attempts ({last_problem})"
        )

    def _wait_time(self, attempt: int, resp: Optional[requests.Response]) -> float:
        if resp is not None and resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "")
            if retry_after.isdigit():
                return float(retry_after)
            return self.rate_limit_wait * attempt
        return self.backoff * 2 ** (attempt - 1)

    # --- JSON-RPC helpers ------------------------------------------------
    def post_json(self, obj: Any) -> RpcResponse:
        return self.post_raw(json.dumps(obj))

    def call(self, method: str, params: Optional[list] = None, request_id: Any = 1) -> RpcResponse:
        return self.post_json(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params if params is not None else []}
        )

    def batch(self, calls: "list[tuple[str, list]]") -> RpcResponse:
        return self.post_json(
            [{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls, start=1)]
        )
