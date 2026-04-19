"""Schemas for the LangChain agent API."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.schemas import AIAnalysis, ExtractedFeatures


class AgentAnalyzeWalletRequest(BaseModel):
    """POST /agent/analyze-wallet body."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "wallet_address": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb",
                "question": "Is this wallet suspicious? Summarize the main risk signals.",
            }
        }
    }

    wallet_address: str = Field(..., min_length=1, description="Target wallet (hex-style string for MVP mocks).")
    question: str = Field(..., min_length=1, description="Natural-language question about the wallet.")

    @field_validator("wallet_address", "question")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("must not be empty")
        return s


class ToolTraceSummary(BaseModel):
    """Human-readable summary of one tool invocation (product / debug friendly)."""

    tool: str
    summary: str


class AgentAnalyzeWalletResponse(BaseModel):
    """POST /agent/analyze-wallet response envelope."""

    wallet_address: str = Field(..., description="Normalized wallet address analyzed by the agent.")
    question: str = Field(..., description="Original natural-language question from the user.")
    agent_answer: str = Field(
        ...,
        description="Natural-language answer suitable for direct UI display.",
    )
    risk_assessment: Optional[AIAnalysis] = Field(
        default=None,
        description="Structured risk output (same shape as /analyze-wallet ai_analysis).",
    )
    extracted_features: Optional[ExtractedFeatures] = Field(
        default=None,
        description="Structured features, if the extraction tool was used during the run.",
    )
    tool_trace: List[ToolTraceSummary] = Field(default_factory=list)
    error: Optional[str] = Field(
        default=None,
        description="Reserved field for future productized agent error surfacing.",
    )
