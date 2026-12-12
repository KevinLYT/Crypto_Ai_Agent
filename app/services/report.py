"""Shared pipeline for the dashboard, API and agent."""

from hashlib import sha256

from pydantic import TypeAdapter

from app.models.schemas import AnalyzeWalletResponse, Provenance, Transaction, WalletInput
from app.services.ai_analysis import rule_based_analysis
from app.services.ethereum import EthereumSource
from app.services.feature_extraction import analyze_rows, related_rows
from app.services.mock_data import build_default_mock_transactions
from app.services.wallet_resolve import resolve_wallet_address
from utils.config import Settings

_LEDGER = TypeAdapter(list[Transaction])


async def build_report(
    body: WalletInput, ethereum: EthereumSource | None, settings: Settings
) -> AnalyzeWalletResponse:
    wallet = resolve_wallet_address(body.wallet_address, body.mock_transactions or [])
    has_more = False
    if body.source == "ethereum":
        if ethereum is None:
            raise RuntimeError("Ethereum client requires application lifespan")
        page = await ethereum.fetch(wallet)
        raw = list(page.transactions)
        received, has_more = page.received, page.has_more
        scope = (
            "Blockscout first page only. Successful external ETH value movements. "
            "Excludes fees, internal transfers and token logs."
        )
    elif body.source == "custom":
        raw = body.mock_transactions or []
        received = len(raw)
        scope = "User-provided transfers. Token symbols are treated as distinct units."
    else:
        raw = build_default_mock_transactions(wallet)
        received = len(raw)
        scope = "Synthetic four-week ledger. No blockchain lookup."

    rows = related_rows(wallet, raw)
    features, signals = analyze_rows(wallet, rows, settings)
    policy = rule_based_analysis(features, signals)
    digest = sha256(f"v1|{body.source}|{wallet}|{received}|{has_more}|".encode())
    digest.update(_LEDGER.dump_json(rows))
    digest.update(features.model_dump_json().encode())
    for signal in signals:
        digest.update(signal.model_dump_json().encode())
    return AnalyzeWalletResponse(
        wallet_address=wallet,
        transactions=rows,
        extracted_features=features,
        ai_analysis=policy,
        signals=signals,
        provenance=Provenance(
            source=body.source,
            rows_received=received,
            rows_excluded=received - len(rows),
            has_more=has_more,
            scope=scope,
            snapshot_id=digest.hexdigest(),
        ),
    )
