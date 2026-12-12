"""One question over one read-only wallet snapshot."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.schemas import AIAnalysis, Citation, ExtractedFeatures, Provenance, WalletInput


class AgentAnalyzeWalletRequest(WalletInput):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"wallet_address": "0xabc", "question": "Which transfers should I review first?"}
        }
    )
    question: str = Field(min_length=1, max_length=1500)
    expected_snapshot_id: str | None = Field(None, pattern=r"^[0-9a-f]{64}$")

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value):
        return value.strip() if isinstance(value, str) else value


class ToolTraceSummary(BaseModel):
    tool: str
    summary: str


class AgentUsage(BaseModel):
    model: str
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class AgentAnalyzeWalletResponse(BaseModel):
    wallet_address: str
    question: str
    agent_answer: str
    risk_assessment: AIAnalysis
    extracted_features: ExtractedFeatures
    tool_trace: list[ToolTraceSummary]
    provenance: Provenance
    citations: list[Citation]
    usage: AgentUsage
