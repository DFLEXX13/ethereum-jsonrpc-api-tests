# Test Cases

Eight key cases. Each one is automated in `tests/` and available in the Postman collection.
Endpoint: `https://eth.drpc.org` (variable `RPC_URL` / `base_url`).

---

### TC-01 - Endpoint is alive and is Ethereum mainnet
**Preconditions:** Internet access. No API key needed.
**Steps:**
1. Send `POST` with `{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}`.

**Expected:**
- HTTP 200.
- Body has `jsonrpc: "2.0"`, `id: 1`, and `result: "0x1"`. There is no `error` field.

*Automated:* `test_eth_chain_id_is_mainnet`

---

### TC-02 - Block number is valid and grows
**Preconditions:** TC-01 passed.
**Steps:**
1. Call `eth_blockNumber`. Save the value as A.
2. Wait up to 40 seconds, calling `eth_blockNumber` every 4 seconds.

**Expected:**
- Every result is a hex string like `0x196a84f` (no leading zeros).
- A is above 20,000,000.
- A newer value B with B > A appears within 40 seconds.

*Automated:* `test_eth_block_number_is_valid_hex_and_realistic`, `test_eth_block_number_grows_over_time`

---

### TC-03 - Latest block has the required fields and types
**Preconditions:** TC-01 passed.
**Steps:**
1. Call `eth_getBlockByNumber` with params `["latest", false]`.

**Expected:**
- `result` is an object.
- `number`, `timestamp`, `gasLimit`, `gasUsed`, `baseFeePerGas` are valid hex quantities.
- `hash`, `parentHash`, `stateRoot` are 32-byte hex hashes (66 characters).
- `transactions` is a list of hashes. `gasUsed` is not greater than `gasLimit`.

*Automated:* `test_eth_get_block_by_number_latest_has_required_fields_and_types`

---

### TC-04 - Batch request returns one answer per request
**Preconditions:** TC-01 passed.
**Steps:**
1. Send one `POST` with a JSON array of three requests (ids 1, 2, 3): `eth_chainId`, `eth_blockNumber`, `eth_getBalance` for the WETH contract.

**Expected:**
- HTTP 200 and an array with exactly 3 responses.
- The ids are 1, 2 and 3 (the order can differ). No response has `error`.
- Response 1 is `"0x1"`. Responses 2 and 3 are valid hex quantities.

*Automated:* `test_batch_of_three_methods_returns_one_answer_per_request`

---

### TC-05 - Unknown method returns error -32601
**Preconditions:** TC-01 passed.
**Steps:**
1. Send `{"jsonrpc":"2.0","id":1,"method":"eth_thisMethodDoesNotExist","params":[]}`.

**Expected:**
- The body has `error.code = -32601` and a text `error.message`.
- There is no `result` field. The `id` is 1.

*Automated:* `test_unknown_method_returns_32601`

---

### TC-06 - Invalid params return error -32602
**Preconditions:** TC-01 passed.
**Steps:**
1. Send `eth_getBalance` with params `["0x123", "latest"]` (the address is too short).
2. Send `eth_getBalance` with empty params `[]`.

**Expected (JSON-RPC spec):**
- `error.code = -32602`, with no `result`.

**Actual on dRPC (known finding):** HTTP 400 and `error.code = -32601`. The strict test is marked `xfail`; the tolerant test (clean error, no result) passes.

*Automated:* `test_invalid_params_return_32602`, `test_invalid_params_are_rejected_with_a_clean_error`

---

### TC-07 - Malformed JSON returns error -32700
**Preconditions:** TC-01 passed.
**Steps:**
1. Send the body `{"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": [` (cut off, not valid JSON).

**Expected (JSON-RPC spec):**
- A single error object with `error.code = -32700`.

**Actual on dRPC (known finding):** HTTP 400 and an array with code -32601. The strict test is `xfail`; the tolerant test (the server rejects it cleanly) passes.

*Automated:* `test_malformed_json_returns_32700`, `test_malformed_json_is_rejected_with_a_clean_error`

---

### TC-08 - Unknown transaction hash returns `null`, not an error
**Preconditions:** TC-01 passed.
**Steps:**
1. Call `eth_getTransactionByHash` with `["0x0000000000000000000000000000000000000000000000000000000000000000"]`.

**Expected:**
- HTTP 200. The body has `"result": null` and no `error` field.

*Automated:* `test_unknown_transaction_hash_returns_null_result`
