import pytest

from rpc.client import RpcClient
from rpc.assertions import assert_success


@pytest.fixture(scope="session")
def client():
    return RpcClient()


@pytest.fixture(scope="session")
def latest_block(client):
    """Fetched once and shared: the public endpoint allows very few requests per minute."""
    resp = client.call("eth_getBlockByNumber", ["latest", False])
    return assert_success(resp)
