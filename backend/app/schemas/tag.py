from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.common import NonEmptyStr

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]


class TagCreate(BaseModel):
    name: NonEmptyStr
    color: HexColor | None = None


class TagRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str
    # "scene" (the learner's own) or "ielts" (an IELTS topic).
    kind: str = "scene"


class TagWithCount(TagRead):
    entry_count: int
    vocab_count: int


class TagUpdate(BaseModel):
    """Partial update: omitted fields are untouched; null is not allowed."""

    name: NonEmptyStr | None = None
    color: HexColor | None = None

    @model_validator(mode="after")
    def _reject_nulls(self) -> Self:
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class TagEntriesChange(BaseModel):
    entry_ids: list[int] = Field(min_length=1)
