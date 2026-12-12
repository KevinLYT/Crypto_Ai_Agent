"""Validate model output and resolve references exclusively from observed evidence."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.schemas import Citation, Explanation


class ModelAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: str = Field(min_length=1, max_length=3000)
    citations: list[str] = Field(min_length=1, max_length=8)

    @field_validator("answer")
    @classmethod
    def require_prose(cls, value: str) -> str:
        if value.startswith(("{", "[", "```")):
            raise ValueError("Expected prose")
        return value


def resolve_answer(text: str, observed: dict[str, str]) -> Explanation:
    draft = ModelAnswer.model_validate_json(text)
    if not set(draft.citations).issubset(observed):
        raise ValueError("Unobserved evidence reference")
    return Explanation(
        answer=draft.answer,
        citations=[Citation(id=key, evidence=observed[key]) for key in dict.fromkeys(draft.citations)],
    )
