from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from app.modules.media.photos import PhotoInput
from app.modules.orders.schemas import OrderResponse

CaseStatus = Literal["OPEN", "NEEDS_INFO", "RESOLVED"]
Outcome = Literal["FULL", "PARTIAL", "REJECTED"]
AuthorKind = Literal["customer", "provider", "moderator"]
Explanation = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=4000)
]


class EntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: Explanation
    photos: list[PhotoInput] = Field(default_factory=list, max_length=3)


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Outcome
    reason: Explanation
    amount: int | None = Field(default=None, gt=0)


class InfoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Explanation


class EntryResult(BaseModel):
    id: int
    author_kind: AuthorKind
    body: str
    created_at: datetime
    photo_ids: list[int]


class CaseSummary(BaseModel):
    id: int
    order_id: int
    title: str
    status: CaseStatus
    created_at: datetime
    updated_at: datetime


class CaseDetail(CaseSummary):
    order: OrderResponse
    viewer: AuthorKind
    entries: list[EntryResult]
    outcome: Outcome | None
    recommended_amount: int | None
    decision_reason: str | None
    decided_at: datetime | None



class ModeratorActivationInput(BaseModel):
    # Hide the invite value from model error representations and logs.
    model_config = ConfigDict(extra="forbid")
    code: SecretStr = Field(min_length=43, max_length=43)
