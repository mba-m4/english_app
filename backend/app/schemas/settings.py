from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

AiModel = Literal[
    "claude-haiku-5-5",
    "claude-sonnet-5-5",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "claude-haiku-4-5",
]
DailyGoal = Annotated[int, Field(ge=1, le=1000)]
TimeLimit = Literal[3, 5, 7, 10]


class AiModelOption(BaseModel):
    id: AiModel
    label: str


AI_MODEL_OPTIONS = [
    AiModelOption(id="claude-haiku-5-5", label="Haiku 5.5（速い・低コスト）"),
    AiModelOption(id="claude-sonnet-5-5", label="Sonnet 5.5（高品質・高コスト）"),
    # Gemini models need GEMINI_API_KEY.
    AiModelOption(id="gemini-3.1-flash-lite", label="Gemini 3.1 Flash-Lite（Google・低コスト）"),
    AiModelOption(id="gemini-3.8-flash", label="Gemini 3.8 Flash（Google・中コスト）"),
    # Kept so a setting saved before Haiku 5.5 stays valid.
    AiModelOption(id="claude-haiku-4-5", label="Haiku 4.5（旧モデル）"),
]


class SettingsRead(BaseModel):
    ai_model: AiModel
    daily_goal: int
    time_limit_seconds: TimeLimit | None
    available_models: list[AiModelOption] = AI_MODEL_OPTIONS


class SettingsUpdate(BaseModel):
    """Partial update: omitted fields are untouched; only time_limit_seconds may be null."""

    ai_model: AiModel | None = None
    daily_goal: DailyGoal | None = None
    time_limit_seconds: TimeLimit | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        for field in self.model_fields_set - {"time_limit_seconds"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
