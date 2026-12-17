# Test Plan

## 1. Goal

Check that the public dRPC Ethereum mainnet endpoint (`https://eth.drpc.org`) behaves like a correct
JSON-RPC 2.0 / Ethereum node: right answers for normal requests, right errors for bad requests, and
acceptable speed.

## 2. Approach

- **Black-box API tests.** We only send HTTP requests and check responses. We know nothing about the server's code.
- **Oracle = specification.** Expected results come from the [JSON-RPC 2.0 spec](https://www.jsonrpc.org/specification)
  and the [Ethereum JSON-RPC docs](https://ethereum.org/en/developers/docs/apis/json-rpc/), not from "what the server returns today".
- **Stable data only.** We use the immutable past (the first transaction ever, the WETH contract) or properties that are
  always true (a hash has 32 bytes, `gasUsed <= gasLimit`). We never compare to a hard-coded "current" value.
- **Strict + tolerant pairs for error codes.** Where dRPC differs from the spec, one test follows the spec and is marked
  `xfail` (a documented finding). A second test checks the minimum: the server rejects the input cleanly.
- **Strict envelope checks.** Every success is checked for HTTP 200, `jsonrpc: "2.0"`, matching `id`, exactly one of
  `result` / `error`, and hex/hash formats by regular expression.
- **Honest retries.** We retry only when there is no usable answer (timeout, connection error, HTTP 429/502/503/504).
  A wrong answer is never retried, and an endpoint that stays down makes the test fail. The retry rules have their own offline tests.

## 3. In scope

| Area | Examples |
|---|---|
| Chain and state methods | `eth_chainId`, `eth_blockNumber`, `eth_getBalance`, `eth_gasPrice`, `eth_call` |
| Blocks and transactions | `eth_getBlockByNumber`, `eth_getBlockByHash`, `eth_getTransactionByHash` |
| Batch requests | normal batch, batch with one bad item |
| Error handling | -32700, -32600, -32601, -32602, `null` for "not found" |
| Non-functional | response time (median of 3), retry policy |

## 4. Out of scope

- Write methods (`eth_sendRawTransaction`) - they need keys and cost money.
- WebSocket subscriptions (`eth_subscribe`).
- Other chains, paid plans, API keys, and authentication.
- Load, stress and security testing. A public free endpoint must not be hammered.
- Data correctness against a second node (we check internal consistency instead, e.g. block by number vs. by hash).
- Debug/trace methods and archive-depth history.

## 5. Test data

| Item | Value | Why |
|---|---|---|
| Address | WETH contract `0xC02a...Cc2` | Public, always has ETH and code |
| Transaction | First mainnet tx `0x5c50...2060`, block 46147 | Immutable history |
| Missing tx | `0x00...00` (32 zero bytes) | Valid format, does not exist |
| Future block | `0xffffffffff` | Far beyond the chain head |

## 6. Entry / exit criteria

- **Entry:** the endpoint answers `eth_chainId` (this is the smoke test).
- **Pass:** all non-`xfail` tests are green. `xfail` tests are expected to fail and are reported separately.
- **Attention:** an `XPASS` (an xfail test that passes) means the provider fixed a deviation - update the test.

## 7. Risks and how we handle them

| Risk | Impact | Mitigation |
|---|---|---|
| **Rate limit**: the free endpoint allows about 9 requests per minute, then returns HTTP 429 for ~1 minute | A full run takes about 4-5 minutes; naive tests would fail | Client waits and retries on 429; tests share data (fixtures); the slow test runs only on schedule |
| Public endpoint is slow or down | False failures | Retries for transport errors only; an endpoint that stays down fails the run (no silent skip) |
| Chain keeps moving | "Latest" data changes between calls | Assert properties, not values; use a block 64 behind head for lookups by hash |
| Load-balanced backends are slightly out of sync | Rare flaky results on "latest" | No strict "never goes backwards" check; growth test allows 40 s |
| Provider differs from the spec | Strict tests fail forever | Documented `xfail` with a reason; `XPASS` signals a fix |
| CI runners share IPs and may hit the rate limit more often | Slower or failing CI | Long wait on 429; the daily schedule shows trends |
| Test data changes | Broken tests | Only immutable history and long-lived contracts |

## 8. Known findings (provider vs. spec)

| # | Input | dRPC answer | Spec says |
|---|---|---|---|
| 1 | Broken JSON | HTTP 400, array with code -32601 | One object, code -32700 |
| 2 | Wrong params | HTTP 400, code -32601 | Code -32602 |
| 3 | Request without `method` | code -32601 | Code -32600 |
| 4 | Empty batch `[]` | HTTP 200, `[]` | One error, code -32600 |
| 5 | Batch with one unknown method | Whole batch rejected, HTTP 400 | Only the bad item gets an error |
| 6 | Rate limit | HTTP 429, error code `15` | (provider-specific) |
