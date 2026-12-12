"""Review priority is a deterministic policy. The model may only explain it."""

from app.models.schemas import AIAnalysis, ExtractedFeatures, Signal


def rule_based_analysis(features: ExtractedFeatures, signals: list[Signal]) -> AIAnalysis:
    if not features.total_transactions:
        return AIAnalysis(
            wallet_summary="No qualifying transfers in this sample.",
            risk_level="insufficient_data",
            risk_reasons=[],
            unusual_patterns=[],
            suggested_followup=["Check the data source and the observation window."],
        )
    families = len({signal.rule for signal in signals})
    level = "high" if families >= 2 else "medium" if families else "low"
    return AIAnalysis(
        wallet_summary=(
            f"{features.total_transactions} transfers involving {features.unique_counterparty_count} "
            f"counterparties across {features.active_days} active UTC days. "
            f"{families} of 3 review rules triggered."
        ),
        risk_level=level,
        risk_reasons=[s.detail for s in signals],
        unusual_patterns=[s.title for s in signals],
        suggested_followup=list(dict.fromkeys(s.followup for s in signals))
        or ["Check a longer time window before drawing conclusions."],
    )
