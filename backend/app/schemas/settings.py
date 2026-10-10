from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

AiModel = Literal["claude-haiku-4-5", "claude-sonnet-5-5"]
DailyGoal = Annotated[int, Field(ge=1, le=1000)]


class AiModelOption(BaseModel):
    id: AiModel
    label: str


AI_MODEL_OPTIONS = [
    AiModelOption(id="claude-haiku-4-5", label="Haiku（速い・低コスト）"),
    AiModelOption(id="claude-sonnet-5-5", label="Sonnet（高品質・高コスト）"),
]


class SettingsRead(BaseModel):
    ai_model: AiModel
    daily_goal: int
    available_models: list[AiModelOption] = AI_MODEL_OPTIONS


class SettingsUpdate(BaseModel):
    """Partial update: omitted fields are untouched; null is not allowed."""

    ai_model: AiModel | None = None
    daily_goal: DailyGoal | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
