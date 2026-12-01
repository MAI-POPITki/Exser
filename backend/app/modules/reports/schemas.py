from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.reports.models import ReportStatus, ReportTargetType


class ReportCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: ReportTargetType
    target_id: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=2000)


class ReportUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ReportStatus


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reporter_id: int
    target_type: ReportTargetType
    target_id: int
    reason: str
    status: ReportStatus
    created_at: datetime
