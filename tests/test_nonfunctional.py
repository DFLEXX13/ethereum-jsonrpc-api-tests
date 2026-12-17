"""Performance of the live endpoint. Retry behaviour is tested offline in tests/unit."""
import statistics

from rpc import config
from rpc.assertions import assert_success


def test_median_response_time_is_below_threshold(client):
    # Why: one slow call can be network noise, so we judge the MEDIAN of 3 calls.
    # Only the successful attempt's own time is measured; waiting for retries is not counted.
    timings = []
    for _ in range(3):
        resp = client.call("eth_chainId")
        assert_success(resp)
        timings.append(resp.elapsed_ms)
    median = statistics.median(timings)
    assert median < config.MAX_RESPONSE_MS, (
        f"median {median:.0f} ms is above the {config.MAX_RESPONSE_MS} ms limit (samples: {timings})"
    )
