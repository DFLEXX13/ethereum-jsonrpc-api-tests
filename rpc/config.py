"""Settings. Everything can be overridden with environment variables; no secrets here."""
import os

# Public dRPC endpoint for Ethereum mainnet (listed on https://drpc.org/chainlist/ethereum-mainnet-rpc).
RPC_URL = os.getenv("RPC_URL", "https://eth.drpc.org")

# A response slower than this (in ms) is treated as a performance problem.
MAX_RESPONSE_MS = int(os.getenv("MAX_RESPONSE_MS", "2000"))

# Per-request network timeout in seconds.
REQUEST_TIMEOUT_S = float(os.getenv("REQUEST_TIMEOUT_S", "10"))

# Retry policy. Only transport problems are retried (see rpc/client.py).
MAX_ATTEMPTS = int(os.getenv("RPC_MAX_ATTEMPTS", "6"))
BACKOFF_S = float(os.getenv("RPC_BACKOFF_S", "1"))
# The free public endpoint allows only a few requests per minute, so a 429 needs a long pause.
RATE_LIMIT_WAIT_S = float(os.getenv("RPC_RATE_LIMIT_WAIT_S", "15"))

# WETH contract: public, always has a balance and always has code.
KNOWN_ADDRESS = os.getenv("KNOWN_ADDRESS", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2")
# First transaction ever sent on Ethereum mainnet (block 46147). Immutable history.
KNOWN_TX_HASH = "0x5c504ed432cb51138bcf09aa5e8a410dd4a1e204ef84bfed1be16dfba1b22060"
KNOWN_TX_BLOCK = 46147
# A well-formed transaction hash that does not exist.
MISSING_TX_HASH = "0x" + "0" * 64
