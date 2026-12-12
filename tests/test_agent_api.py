"""Exercise the entire Responses API loop without an account or network."""

import json

import httpx
import pytest

from utils.config import get_settings

BODY = {"wallet_address": "0xAbC", "question": " What should I check first? "}
RISK = "assess_wallet_risk"
FEATURES = "extract_wallet_features"
LEDGER = "get_wallet_transactions"


def call(name, args="{}"):
    return {"type": "function_call", "call_id": f"call_{name}", "name": name, "arguments": args}


def answer(*ids):
    return {
        "type": "message",
        "content": [
            {
                "type": "output_text",
                "text": json.dumps({"answer": "Review the synthetic sample.", "citations": list(ids)}),
            }
        ],
    }


@pytest.fixture
def replay(monkeypatch, mock_http):
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fixture")
    get_settings.cache_clear()

    def configure(*steps):
        requests = []

        def handler(request):
            assert request.url.path == "/v1/responses"
            assert request.headers["authorization"] == "Bearer offline-fixture"
            step = steps[len(requests)]
            requests.append(json.loads(request.content))
            if isinstance(step, Exception):
                raise step
            if isinstance(step, int):
                return httpx.Response(step, text="upstream private error")
            return httpx.Response(
                200,
                json={
                    "status": "completed",
                    "output": step,
                    "usage": {"input_tokens": 14, "output_tokens": 6},
                },
            )

        mock_http(handler)
        return requests

    return configure


@pytest.mark.parametrize("question", ["", " ", "a" * 1501])
def test_agent_validation(client, question):
    assert client.post("/agent/analyze-wallet", json={**BODY, "question": question}).status_code == 422


def test_missing_key(client):
    response = client.post("/agent/analyze-wallet", json=BODY)
    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["detail"]
    assert "/analyze-wallet" in response.json()["detail"]
    report = client.post("/analyze-wallet", json={"wallet_address": "abc", "explain": True}).json()
    assert report["explanation_status"] == "unconfigured"


def test_multi_tool_loop_preserves_evidence_and_enforces_budget(client, replay):
    requests = replay([call(RISK)], [call(FEATURES)], [call(LEDGER)], [answer("S1", "flow:ETH", "tx:62")])
    baseline = client.post("/analyze-wallet", json={"wallet_address": "0xabc"}).json()
    result = client.post(
        "/agent/analyze-wallet",
        json={**BODY, "expected_snapshot_id": baseline["provenance"]["snapshot_id"]},
    )
    assert result.status_code == 200
    body = result.json()
    assert body["wallet_address"] == "0xabc"
    assert body["question"] == BODY["question"].strip()
    assert body["agent_answer"] == "Review the synthetic sample."
    assert body["provenance"] == baseline["provenance"]
    assert body["risk_assessment"] == baseline["ai_analysis"]
    assert body["extracted_features"] == baseline["extracted_features"]
    assert [t["tool"] for t in body["tool_trace"]] == [RISK, FEATURES, LEDGER]
    assert all(t["summary"] for t in body["tool_trace"])
    assert body["citations"][1]["evidence"].endswith("net 13.78.")
    assert body["usage"] == {"model": "test-model", "requests": 4, "input_tokens": 56, "output_tokens": 24}
    assert requests[0]["tool_choice"] == "required"
    assert requests[1]["tool_choice"] == "auto"
    assert requests[1]["input"][-1]["call_id"] == f"call_{RISK}"
    assert [len(r.get("tools", [])) for r in requests] == [3, 2, 1, 0]
    for req in requests:
        assert req["store"] is False and req["text"]["format"]["strict"]
        assert "0xabc" not in json.dumps(req).lower()
        for tool in req.get("tools", []):
            assert tool["strict"] and not tool["parameters"]["properties"]


@pytest.mark.parametrize(
    "steps",
    [
        [[call(RISK)], [answer("flow:ETH")]],
        [[answer("S1")]],
        [[call(RISK)], [call(RISK)]],
        [[call("unknown")]],
        [[call(LEDGER, '{"wallet_address":"other"}')]],
        [[call(RISK), call(LEDGER)]],
        [[]],
        [[{"type": "message", "content": [{"type": "refusal"}]}]],
        [429],
        [httpx.ReadTimeout("timeout")],
    ],
)
def test_agent_never_accepts_unobserved_claims_or_illegal_tools(client, replay, steps):
    replay(*steps)
    result = client.post("/agent/analyze-wallet", json=BODY)
    assert result.status_code == 502
    assert "private" not in result.text and "offline-fixture" not in result.text


def test_stale_snapshot_rejected_before_model_request(client, replay):
    requests = replay()
    result = client.post("/agent/analyze-wallet", json={**BODY, "expected_snapshot_id": "0" * 64})
    assert result.status_code == 409 and not requests


def test_partial_model_response_is_never_presented_as_final(client, replay, mock_http):
    mock_http(lambda _: httpx.Response(200, json={"status": "incomplete", "output": [answer("S1")]}))
    r = client.post("/analyze-wallet", json={"wallet_address": "0xabc", "explain": True})
    assert r.json()["explanation_status"] == "fallback"
    assert r.json()["explanation"] is None


def test_fixed_pipeline_explanation_is_opt_in_and_falls_back(client, replay):
    requests = replay([answer("S1")], [answer("absent")], 500)
    data = {"wallet_address": "abc"}
    baseline = client.post("/analyze-wallet", json=data).json()
    assert not requests
    for status in ["completed", "fallback", "fallback"]:
        body = client.post("/analyze-wallet", json={**data, "explain": True}).json()
        assert body["explanation_status"] == status
        assert body["ai_analysis"] == baseline["ai_analysis"]
        assert bool(body["explanation"]) == (status == "completed")
    assert all("tools" not in req for req in requests)
