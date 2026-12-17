# Ethereum JSON-RPC API tests

[![API tests](https://github.com/DFLEXX13/ethereum-jsonrpc-api-tests/actions/workflows/tests.yml/badge.svg)](https://github.com/DFLEXX13/ethereum-jsonrpc-api-tests/actions/workflows/tests.yml)

Automated API tests for the **public dRPC Ethereum mainnet endpoint** (`https://eth.drpc.org`), written in Python with `pytest` and `requests`.
No API keys, no secrets, no extra dependencies.

## What is checked

| Group | Examples |
|---|---|
| **Positive** | `eth_chainId` is `0x1`; `eth_blockNumber` is valid hex and grows; `eth_getBalance`, `eth_gasPrice`, `eth_call`; latest block has all required fields and types; block by number and by hash agree; a known historic transaction |
| **Batch** | three methods in one request; batch with one bad item |
| **Negative** | unknown method (-32601), invalid params (-32602), malformed JSON (-32700), missing `method` / empty batch (-32600), unknown transaction and future block return `null` |
| **Non-functional** | median response time below a limit; retry policy (offline tests) |

### Finding: the provider differs from the JSON-RPC 2.0 spec

Six checks follow the spec strictly and are marked `xfail` with a reason. For example, a broken JSON body gets
code `-32601` (HTTP 400) instead of `-32700`. They are *documented findings*, not hidden failures: if dRPC fixes one,
pytest reports `XPASS` and the test should be updated. Full table: [docs/test-plan.md](docs/test-plan.md#8-known-findings-provider-vs-spec).

## Run locally (3 commands)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```

> **Note:** the free public endpoint allows only about 9 requests per minute and then answers HTTP 429.
> The client waits and retries, so a full run takes about 4-6 minutes on my machine. This is expected. (GitHub runners were not rate-limited: CI finishes in seconds.)

Useful variants:

```bash
pytest -m "not slow"        # skip the test that waits for new blocks
pytest -m smoke             # one request: is the endpoint alive?
pytest tests/unit           # offline tests of the retry logic (no network)
RPC_URL=https://other-endpoint pytest   # test another endpoint
```

Settings (environment variables, all optional): `RPC_URL` (default `https://eth.drpc.org`), `MAX_RESPONSE_MS` (default `2000`),
`REQUEST_TIMEOUT_S`, `RPC_MAX_ATTEMPTS`, `RPC_RATE_LIMIT_WAIT_S`.

## How the tests are built

```
rpc/
  config.py       settings and test data (env variables with defaults)
  client.py       small JSON-RPC client; retries ONLY when there is no usable answer
  assertions.py   reusable checks: JSON-RPC envelope, hex / hash / address formats
tests/
  test_positive.py, test_batch.py, test_negative.py, test_nonfunctional.py
  unit/           offline tests that prove the retry logic cannot hide a wrong answer
docs/             test-plan.md, test-cases.md
postman/          collection + environment with the same requests
.github/workflows/tests.yml
```

Design rules:

- **The spec is the oracle**, not "what the server returns today".
- **Every test has a one-line "why"** comment.
- **No false greens.** Retries happen only for timeouts, connection errors and HTTP 429/502/503/504. A wrong answer is never retried,
  and an endpoint that stays down fails the run instead of skipping it. `xfail` is limited to `AssertionError`, so a network problem cannot hide behind it.
- **Stable data.** Tests use immutable history (the first mainnet transaction) and properties that are always true, never "current" values.

## CI

GitHub Actions ([tests.yml](.github/workflows/tests.yml)) runs on every push and pull request (without the slow test) and
**every day at 06:17 UTC** (everything). Results are in the job log, a short summary on the run page, and a JUnit artifact.

## Postman

Import `postman/ethereum-jsonrpc.postman_collection.json` and `postman/drpc-public.postman_environment.json`,
select the environment, and run the folders one by one (mind the rate limit).

## How I worked

Test design and all decisions about *what* to test are mine: scope, negative scenarios, pass criteria, how to handle
an unstable public endpoint, and the choice to document spec deviations as `xfail`. The code was written with
[Claude Code](https://claude.com/claude-code) and reviewed by me. I ran the suite against the live endpoint and
investigated each failure instead of adjusting the tests to fit the responses; that is how the rate limit and the spec deviations were found.

## License

MIT
