import asyncio

import httpx
import pytest

from app.services.ethereum import EthereumSource

WALLET = "0x" + "a" * 40
PEER = "0x" + "b" * 40
ROW = {
    "timestamp": "2025-04-01T10:00:00Z",
    "from": {"hash": PEER},
    "to": {"hash": WALLET},
    "status": "ok",
    "hash": "0x" + "c" * 64,
    "value": "1000000000000000001",
}
BODY = {"source": "ethereum", "wallet_address": WALLET}


def test_live_normalization_scope_dedup_and_cache(client, mock_http):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "items": [
                    ROW,
                    ROW,
                    {**ROW, "to": None},
                    {**ROW, "status": "error"},
                    {**ROW, "status": None},
                    {**ROW, "value": "0", "hash": "0x" + "d" * 64},
                ],
                "next_page_params": {"block": 123},
            },
        )

    mock_http(handler)
    first, second = [client.post("/analyze-wallet", json=BODY).json() for _ in range(2)]
    assert first == second and len(requests) == 1
    assert requests[0].url.host == "eth.blockscout.com"
    assert requests[0].url.path == f"/api/v2/addresses/{WALLET}/transactions"
    assert first["provenance"]["source"] == "ethereum"
    assert first["provenance"]["rows_received"] == 6
    assert first["provenance"]["rows_excluded"] == 5
    assert first["provenance"]["has_more"]
    assert first["transactions"][0]["tx_hash"] == ROW["hash"]
    assert first["extracted_features"]["by_asset"][0]["net"] == "1.000000000000000001"


@pytest.mark.parametrize(
    "failure, expected",
    [
        (429, 503),
        (500, 502),
        (httpx.ReadTimeout("timeout"), 504),
        ({"items": [{}]}, 502),
        ({"items": [{**ROW, "value": "-1"}]}, 502),
        ({"items": [{**ROW, "from": None}]}, 502),
        ({"items": [{**ROW, "status": "unrecognized"}]}, 502),
        ({"items": [{**ROW, "to": {"hash": "bad-address"}}]}, 502),
        ({"items": "bad"}, 502),
    ],
)
def test_source_errors_never_produce_demo_or_poison_cache(client, mock_http, failure, expected):
    def bad(_):
        if isinstance(failure, Exception):
            raise failure
        if isinstance(failure, int):
            return httpx.Response(failure)
        return httpx.Response(200, json=failure)

    mock_http(bad)
    assert client.post("/analyze-wallet", json=BODY).status_code == expected
    mock_http(lambda _: httpx.Response(200, json={"items": []}))
    report = client.post("/analyze-wallet", json=BODY).json()
    assert report["ai_analysis"]["risk_level"] == "insufficient_data"


def test_transient_server_error_retries_once(client, mock_http):
    replies = iter([httpx.Response(503), httpx.Response(200, json={"items": [ROW]})])
    mock_http(lambda _: next(replies))
    response = client.post("/analyze-wallet", json=BODY)
    assert response.status_code == 200
    assert response.json()["transactions"][0]["amount"] == "1.000000000000000001"


def test_single_flight_expiration_and_eviction():
    async def run():
        requests = []

        async def handler(request):
            requests.append(request)
            await asyncio.sleep(0)
            return httpx.Response(200, json={"items": [ROW]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            provider = EthereumSource(http, capacity=1)
            await asyncio.gather(*(provider.fetch(WALLET) for _ in range(20)))
            assert len(requests) == 1
            provider.ttl = 0
            await provider.fetch(PEER)
            await provider.fetch(PEER)
            await provider.fetch(WALLET)
            assert len(requests) == 4
            assert len(provider.cache) == 1

    asyncio.run(run())
