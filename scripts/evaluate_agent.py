"""Check a fixed evidence set or opt in to paid routing/citation evaluations."""

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from time import perf_counter

import httpx

from app.models.schemas import WalletInput
from app.services.agent_runner import ModelError, run_wallet_agent
from app.services.agent_tools import evidence_for
from app.services.report import build_report
from utils.config import Settings


@dataclass(frozen=True)
class Case:
    question: str
    tool: str
    evidence_id: str
    expected: str


CASES = [
    Case("How many transfers are in this sample?", "extract_wallet_features", "activity", "62 transfers"),
    Case("What is the net flow in ETH?", "extract_wallet_features", "flow:ETH", "net 13.78"),
    Case("What is the net flow in USDC?", "extract_wallet_features", "flow:USDC", "net -929"),
    Case("Which review priority was assigned?", "assess_wallet_risk", "policy", "priority high"),
    Case("How many transfers were in the burst?", "assess_wallet_risk", "S1", "7 transfers"),
    Case("How many ETH transfers met the size rule?", "assess_wallet_risk", "S2", "1 of 53"),
    Case(
        "What amount and asset was sent most recently?", "get_wallet_transactions", "tx:62", "sent 1.85 ETH"
    ),
    Case(
        "What did the wallet receive immediately before the last transfer?",
        "get_wallet_transactions",
        "tx:61",
        "received 2.44 ETH",
    ),
]


async def evaluate(live: bool):
    cfg = Settings() if live else Settings(_env_file=None, openai_api_key=None)
    if live and not cfg.api_key:
        raise SystemExit("Set OPENAI_API_KEY for --live. Omit --live to check the dataset offline.")
    # Keep rule thresholds fixed even when the local server has custom .env values.
    defaults = {
        key: field.default for key, field in Settings.model_fields.items() if not key.startswith("openai_")
    }
    report = await build_report(WalletInput(wallet_address="demo"), None, cfg.model_copy(update=defaults))
    results = []
    async with httpx.AsyncClient(timeout=30) as client:
        for case in CASES:
            evidence = evidence_for(case.tool, report)
            if case.expected not in evidence.get(case.evidence_id, ""):
                raise ValueError(f"Fixture no longer matches the tool output: {case}")
            if not live:
                continue
            start = perf_counter()
            record = {**asdict(case), "route_hit": False, "citation_hit": False}
            try:
                answer = await run_wallet_agent(client, cfg, report, case.question)
                record.update(
                    route_hit=case.tool in {t.tool for t in answer.tool_trace},
                    citation_hit=case.evidence_id in {c.id for c in answer.citations},
                    answer=answer.agent_answer,
                    usage=answer.usage.model_dump(),
                )
            except ModelError:
                record["error"] = "model_or_contract_failure"
            record["elapsed_ms"] = round(1000 * (perf_counter() - start))
            results.append(record)
    if not live:
        print(f"Verified {len(CASES)} expected evidence fixtures offline. No model calls.")
        return
    summary = {metric: sum(row[metric] for row in results) for metric in ("route_hit", "citation_hit")}
    print(
        json.dumps(
            {"model": cfg.openai_model, "cases": len(results), "hits": summary, "results": results},
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Send all eight synthetic questions to the model. Incurs cost."
    )
    asyncio.run(evaluate(parser.parse_args().live))
