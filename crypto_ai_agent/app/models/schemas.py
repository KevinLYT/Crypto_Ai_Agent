"""Request/response and domain models."""

from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class Transaction(BaseModel):
    """Single on-chain style transfer record (MVP: mock-friendly)."""

    timestamp: datetime = Field(..., description="Transaction timestamp in ISO-8601 format.")
    from_address: str = Field(..., description="Source wallet address.")
    to_address: str = Field(..., description="Destination wallet address.")
    amount: float = Field(..., ge=0, description="Transferred amount in the given token unit.")
    token: str = Field(..., description="Token symbol, for example USDT or ETH.")
    tx_type: Literal["transfer", "swap", "contract_call", "other"] = Field(
        default="transfer",
        description="Simplified transaction type used by the MVP.",
    )


class AnalyzeWalletRequest(BaseModel):
    """POST /analyze-wallet body."""

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "wallet_address": "0xtestwallet0000000000000000000000000001",
                },
                {
                    "mock_transactions": [
                        {
                            "timestamp": "2024-06-01T10:00:00Z",
                            "from_address": "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                            "to_address": "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                            "amount": 100.0,
                            "token": "USDT",
                            "tx_type": "transfer",
                        }
                    ]
                },
            ]
        }
    }

    wallet_address: Optional[str] = Field(
        default=None,
        description="Target wallet address. If omitted, the API can infer one from mock_transactions.",
    )
    mock_transactions: Optional[List[Transaction]] = Field(
        default=None,
        description="Optional custom transaction list. If omitted, the API generates deterministic mock data.",
    )

    @field_validator("wallet_address")
    @classmethod
    def strip_wallet(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = v.strip()
        return s or None

    @model_validator(mode="after")
    def require_input(self) -> "AnalyzeWalletRequest":
        if not self.wallet_address and not self.mock_transactions:
            raise ValueError("必须提供 wallet_address 或 mock_transactions 之一")
        return self


class ExtractedFeatures(BaseModel):
    """Deterministic features passed to LLM / rules engine."""

    total_transactions: int
    total_amount_out: float
    total_amount_in: float
    net_flow: float
    average_transaction_amount: float
    large_transaction_count: int
    large_transaction_threshold: float
    unique_counterparty_count: int
    active_days: int
    transactions_per_active_day: float
    high_frequency_flag: bool
    high_frequency_notes: str


class AIAnalysis(BaseModel):
    """Structured output from LLM or local template."""

    wallet_summary: str
    risk_level: Literal["low", "medium", "high"]
    risk_reasons: List[str]
    unusual_patterns: List[str]
    suggested_followup: List[str]


class AnalyzeWalletResponse(BaseModel):
    """API envelope."""

    wallet_address: str = Field(..., description="Normalized subject wallet address used for analysis.")
    extracted_features: ExtractedFeatures = Field(..., description="Deterministic behavioral features.")
    ai_analysis: AIAnalysis = Field(..., description="Structured risk analysis from rules or OpenAI.")
