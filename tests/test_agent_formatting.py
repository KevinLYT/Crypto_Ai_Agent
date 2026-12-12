"""Contract checks for structured explanations and server-resolved citations."""

import json

import pytest

from app.services.agent_formatting import resolve_answer


def test_only_server_evidence_is_returned():
    draft = json.dumps({"answer": "Check the burst.", "citations": ["S1", "S1", "tx:3"]})
    answer = resolve_answer(draft, {"S1": "Burst", "tx:3": "Third", "S2": "Other"})
    assert answer.answer == "Check the burst."
    assert [c.evidence for c in answer.citations] == ["Burst", "Third"]


@pytest.mark.parametrize(
    "change",
    [
        {"answer": "   "},
        {"answer": '{"risk_level":"low"}'},
        {"citations": []},
        {"citations": ["S1", "unknown"]},
        {"risk_level": "high"},
        {"citations": ["S1"] * 9},
    ],
)
def test_reject_unusable_answers(change):
    draft = {"answer": "Review this.", "citations": ["S1"], **change}
    with pytest.raises(ValueError):
        resolve_answer(json.dumps(draft), {"S1": "Burst"})
