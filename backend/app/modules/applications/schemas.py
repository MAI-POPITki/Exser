from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.applications.models import ApplicationStatus
from app.modules.orders.schemas import OrderResponse


class ApplicantSummary(BaseModel):
    type: Literal["user", "company"]
    id: int
    name: str
    district: str | None = None
    rating: float
    reviews_count: int
    is_verified: bool


class ApplicationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_id: int | None = Field(default=None, ge=1)
    proposed_price: int = Field(ge=0)
    message: str = Field(min_length=5, max_length=2000)


class ApplicationResponse(BaseModel):
    id: int
    task_id: int
    applicant_user_id: int | None = None
    company_id: int | None = None
    applicant: ApplicantSummary
    proposed_price: int
    message: str
    status: ApplicationStatus
    created_at: datetime


class AcceptApplicationResponse(BaseModel):
    application: ApplicationResponse
    order: OrderResponse
