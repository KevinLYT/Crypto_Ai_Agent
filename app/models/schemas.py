"""HTTP contracts and the immutable inputs to a wallet review."""

import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Address = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=100)
]
Source = Literal["demo", "custom", "ethereum"]
MAX_ROWS = 5000


class Transaction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    timestamp: datetime
    from_address: Address
    to_address: Address
    amount: Decimal = Field(ge=0, max_digits=38, decimal_places=18, allow_inf_nan=False)
    token: str = Field(min_length=1, max_length=16, pattern=r"^[a-zA-Z0-9._-]+$")
    tx_type: Literal["transfer", "swap", "contract_call", "other"] = "transfer"
    tx_hash: str | None = Field(default=None, pattern=r"^0x[0-9a-fA-F]{64}$")

    @field_validator("timestamp")
    @classmethod
    def normalize_time(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @field_validator("token")
    @classmethod
    def normalize_token(cls, value: str) -> str:
        return value.upper()


class WalletInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    wallet_address: Address | None = None
    source: Source | None = Field(
        default=None, description="Defaults to custom for supplied rows, otherwise demo."
    )
    mock_transactions: list[Transaction] | None = Field(default=None, min_length=1, max_length=MAX_ROWS)

    @model_validator(mode="after")
    def validate_source(self):
        if self.source is None:
            self.source = "custom" if self.mock_transactions is not None else "demo"
        if (self.source == "custom") != (self.mock_transactions is not None):
            raise ValueError("Only custom mode accepts and requires mock_transactions.")
        if self.source != "custom" and not self.wallet_address:
            raise ValueError("Supply a wallet_address or a non-empty mock_transactions array.")
        if self.source == "ethereum" and not re.fullmatch(r"0x[0-9a-f]{40}", self.wallet_address or ""):
            raise ValueError("Ethereum requires a 0x-prefixed address with 40 hex digits.")
        return self


class AnalyzeWalletRequest(WalletInput):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"wallet_address": "0xabc"},
                {"wallet_address": "0xd8da6bf26964af9d7eed9e03e53415d37aa96045", "source": "ethereum"},
            ]
        }
    )
    explain: bool = Field(False, description="Request a model explanation when a key is configured.")


class AssetFlow(BaseModel):
    token: str
    count: int
    incoming: Decimal
    outgoing: Decimal
    net: Decimal
    large_threshold: Decimal


class ExtractedFeatures(BaseModel):
    total_transactions: int
    # Compatibility fields are approximate and undefined across different units.
    total_amount_out: float | None
    total_amount_in: float | None
    net_flow: float | None
    average_transaction_amount: float | None
    large_transaction_count: int
    large_transaction_threshold: float | None
    unique_counterparty_count: int
    active_days: int
    transactions_per_active_day: float
    high_frequency_flag: bool
    high_frequency_notes: str
    by_asset: list[AssetFlow] = Field(default_factory=list)
    peak_window_count: int = 0


class Signal(BaseModel):
    id: str
    rule: Literal["frequency", "large_transfer", "concentration"]
    title: str
    detail: str
    followup: str
    tx_ids: list[int] = Field(description="One-based row numbers in the chronological report ledger.")


class AIAnalysis(BaseModel):
    wallet_summary: str
    risk_level: Literal["insufficient_data", "low", "medium", "high"]
    risk_reasons: list[str]
    unusual_patterns: list[str]
    suggested_followup: list[str]


class Provenance(BaseModel):
    source: Source
    rows_received: int
    rows_excluded: int
    has_more: bool = False
    scope: str
    snapshot_id: str


class Citation(BaseModel):
    id: str
    evidence: str


class Explanation(BaseModel):
    answer: str
    citations: list[Citation]


class AnalyzeWalletResponse(BaseModel):
    wallet_address: str
    provenance: Provenance
    extracted_features: ExtractedFeatures
    ai_analysis: AIAnalysis
    signals: list[Signal]
    transactions: list[Transaction]
    explanation: Explanation | None = None
    explanation_status: Literal["disabled", "unconfigured", "completed", "fallback"] = "disabled"
