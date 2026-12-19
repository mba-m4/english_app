from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

AiModel = Literal[
    "claude-haiku-5-5",
    "claude-sonnet-5-5",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
    "claude-haiku-4-5",
]
Provider = Literal["anthropic", "gemini"]
DailyGoal = Annotated[int, Field(ge=1, le=1000)]
# Seconds per question (a minute at most) and questions per session (up to 100).
TimeLimit = Annotated[int, Field(ge=1, le=60)]
SessionSize = Annotated[int, Field(ge=1, le=100)]
# The quiz shows the AI's explanation by itself after every answer, after a miss, or never
# (only from the button).
AutoExplanation = Literal["always", "missed", "never"]
# Minutes a day the menu of the day is sized for.
DailyMinutes = Literal[15, 30, 60]


class AiModelOption(BaseModel):
    id: AiModel
    label: str
    # Whose API key the model needs.
    provider: Provider


AI_MODEL_OPTIONS = [
    AiModelOption(id="claude-haiku-5-5", label="Haiku 5.5（速い・低コスト）", provider="anthropic"),
    AiModelOption(
        id="claude-sonnet-5-5", label="Sonnet 5.5（高品質・高コスト）", provider="anthropic"
    ),
    AiModelOption(
        id="gemini-3.1-flash-lite",
        label="Gemini 3.1 Flash-Lite（Google・低コスト）",
        provider="gemini",
    ),
    AiModelOption(
        id="gemini-3.8-flash", label="Gemini 3.8 Flash（Google・中コスト）", provider="gemini"
    ),
    # Kept so a setting saved before Haiku 5.5 stays valid.
    AiModelOption(id="claude-haiku-4-5", label="Haiku 4.5（旧モデル）", provider="anthropic"),
]


class ApiKeyStatus(BaseModel):
    """Whether a provider's key is set and where; the key itself is never sent back."""

    provider: Provider
    label: str
    # "app": entered on the settings screen, "env": from backend/.env, None: not set.
    source: Literal["app", "env"] | None
    last4: str | None
    # The key with its middle hidden, e.g. "sk-ant-••••••••9wAA".
    masked: str | None


class SettingsRead(BaseModel):
    ai_model: AiModel
    daily_goal: int
    time_limit_seconds: TimeLimit | None
    session_size: SessionSize
    auto_explanation: AutoExplanation
    daily_minutes: DailyMinutes
    available_models: list[AiModelOption] = AI_MODEL_OPTIONS
    api_keys: list[ApiKeyStatus] = []


class KeyCheck(BaseModel):
    ok: bool
    message: str


class SettingsUpdate(BaseModel):
    """Partial update: omitted fields are untouched; only time_limit_seconds may be null."""

    ai_model: AiModel | None = None
    daily_goal: DailyGoal | None = None
    time_limit_seconds: TimeLimit | None = None
    session_size: SessionSize | None = None
    auto_explanation: AutoExplanation | None = None
    daily_minutes: DailyMinutes | None = None
    # A key to keep; null or blank removes it.
    anthropic_api_key: Annotated[str, Field(max_length=500)] | None = None
    gemini_api_key: Annotated[str, Field(max_length=500)] | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        nullable = {"time_limit_seconds", "anthropic_api_key", "gemini_api_key"}
        for field in self.model_fields_set - nullable:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self
