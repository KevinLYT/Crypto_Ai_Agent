"""Read-only evidence views. The model never supplies the wallet, ledger or statistics."""

from app.models.schemas import AnalyzeWalletResponse

TOOLS = {
    "get_wallet_transactions": "Inspect the five latest transfers, directions, amounts and timestamps.",
    "extract_wallet_features": "Inspect activity, counts and per-asset flows for up to 12 assets.",
    "assess_wallet_risk": "Read rule-based review priority, up to 12 signals and examples of flagged rows.",
}


def definitions(names: list[str]) -> list[dict]:
    return [
        {
            "type": "function",
            "name": name,
            "description": TOOLS[name],
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        }
        for name in names
    ]


def _transfer(report: AnalyzeWalletResponse, index: int) -> str:
    row = report.transactions[index - 1]
    direction = "sent" if row.from_address == report.wallet_address else "received"
    return f"Row {index} at {row.timestamp.isoformat()} · {direction} {row.amount:f} {row.token}"


def evidence_for(name: str, report: AnalyzeWalletResponse) -> dict[str, str]:
    facts = {}
    features = report.extracted_features
    if name == "get_wallet_transactions":
        n = features.total_transactions
        facts["ledger"] = f"Showing the latest {min(5, n)} of {n} qualifying transfers."
        for i in range(n, max(0, n - 5), -1):
            facts[f"tx:{i}"] = _transfer(report, i)
    elif name == "extract_wallet_features":
        facts["activity"] = report.ai_analysis.wallet_summary + f" {len(features.by_asset)} assets."
        for flow in features.by_asset[:12]:
            facts[f"flow:{flow.token}"] = (
                f"{flow.token} · {flow.count} transfers, {flow.incoming:f} in, "
                f"{flow.outgoing:f} out, net {flow.net:f}."
            )
    elif name == "assess_wallet_risk":
        facts["policy"] = f"Review priority {report.ai_analysis.risk_level}. {len(report.signals)} signals."
        for signal in report.signals[:12]:
            facts[signal.id] = f"{signal.detail} {signal.followup}"
            for i in signal.tx_ids[:2]:
                facts[f"tx:{i}"] = _transfer(report, i)
    else:
        raise ValueError("Unknown tool")
    return facts
