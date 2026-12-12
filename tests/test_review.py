from datetime import UTC, datetime, timedelta
from random import Random

import pytest

from app.models.schemas import Transaction
from app.services.feature_extraction import peak_window

ROW = {
    "from_address": "A",
    "to_address": "B",
    "token": "ETH",
    "amount": "1",
    "timestamp": "2026-02-01T00:00:00Z",
}


def test_filter_and_separate_units_without_rounding(client):
    rows = [
        ROW,
        {**ROW, "amount": "0.000000000000000001", "from_address": "b", "to_address": "a"},
        {**ROW, "token": "usdc", "amount": "500"},
        {**ROW, "from_address": "b"},
        {**ROW, "from_address": "c"},
        {**ROW, "amount": 0},
        {**ROW, "to_address": "a"},
    ]
    response = client.post("/analyze-wallet", json={"wallet_address": " A ", "mock_transactions": rows})
    body = response.json()
    features = body["extracted_features"]
    assert body["provenance"]["rows_excluded"] == 4
    assert features["total_transactions"] == 3 and features["net_flow"] is None
    assert [x["token"] for x in features["by_asset"]] == ["ETH", "USDC"]
    assert features["by_asset"][0]["net"] == "-0.999999999999999999"
    assert features["unique_counterparty_count"] == 1
    assert response.headers["X-Request-ID"] and response.headers["Cache-Control"] == "no-store"


def test_normalize_naive_and_offsets_to_utc():
    tx = Transaction(**ROW)
    for timestamp in ("2026-01-31T19:00:00-05:00", "2026-02-01T00:00:00"):
        assert Transaction(**{**ROW, "timestamp": timestamp}).timestamp == tx.timestamp


def test_inclusive_window_boundary_and_first_tie():
    start = datetime.now(UTC)
    times = [start + timedelta(seconds=i) for i in (0, 3600, 3601, 7202)]
    assert peak_window(times, 3600) == (0, 2)


def test_peak_matches_brute_force_on_random_timelines():
    rng = Random(42)
    start = datetime.now(UTC)
    for _ in range(200):
        times = sorted(start + timedelta(seconds=rng.randrange(500)) for _ in range(rng.randrange(60)))
        window = rng.randrange(1, 200)
        counts = [
            sum((t - first).total_seconds() <= window for t in times[i:]) for i, first in enumerate(times)
        ]
        lo, hi = peak_window(times, window)
        assert hi - lo == max(counts, default=0)
        assert lo == (counts.index(max(counts)) if counts else 0)


def test_concentration_and_row_ids(client):
    rows = [
        {**ROW, "amount": amount, "to_address": peer}
        for amount, peer in [(1, "x"), (1, "y"), (3, "x"), (1, "x")]
    ]
    body = client.post("/analyze-wallet", json={"wallet_address": "a", "mock_transactions": rows}).json()
    assert body["ai_analysis"]["risk_level"] == "medium"
    assert body["signals"][0]["tx_ids"] == [1, 3, 4]
    assert body["signals"][0]["rule"] == "concentration"


def test_demo_evidence(client):
    body = client.post("/analyze-wallet", json={"wallet_address": "0xabc"}).json()
    assert body["ai_analysis"]["risk_level"] == "high"
    assert [s["rule"] for s in body["signals"]] == ["frequency", "large_transfer"]
    (index,) = body["signals"][1]["tx_ids"]
    assert body["transactions"][index - 1]["amount"] == "8.65"
    assert body["provenance"]["source"] == "demo"


def test_frequent_day_without_burst_links_all_supporting_rows(client):
    rows = [{**ROW, "timestamp": f"2026-02-01T{hour:02d}:00:00Z"} for hour in range(8)]
    body = client.post("/analyze-wallet", json={"wallet_address": "b", "mock_transactions": rows}).json()
    assert body["extracted_features"]["peak_window_count"] == 2
    assert body["signals"][0]["title"] == "Frequent activity"
    assert body["signals"][0]["tx_ids"] == list(range(1, 9))
    assert body["ai_analysis"]["risk_level"] == "medium"


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"wallet_address": " "},
        {"wallet_address": "abc", "mock_transactions": []},
        {"source": "ethereum", "wallet_address": "abc"},
        {"source": "custom", "wallet_address": "abc"},
        {"source": "demo", "mock_transactions": [ROW]},
        {"wallet_address": "abc", "source": "fake"},
        {"mock_transactions": [{**ROW, "amount": "NaN"}]},
        {"mock_transactions": [{**ROW, "amount": -3}]},
        {"mock_transactions": [{**ROW, "token": "invalid token"}]},
    ],
)
def test_source_and_row_validation(client, invalid):
    assert client.post("/analyze-wallet", json=invalid).status_code == 422
