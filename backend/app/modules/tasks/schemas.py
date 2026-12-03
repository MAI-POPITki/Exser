from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.categories.schemas import CategoryResponse
from app.modules.media.photos import PhotoInput
from app.modules.tasks.models import TaskStatus


class TaskCustomerSummary(BaseModel):
    id: int
    full_name: str
    district: str | None = None
    is_verified: bool


class TaskCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(ge=1)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=4000)
    budget: int | None = Field(default=None, ge=0)
    district: str | None = Field(default=None, max_length=120)
    scheduled_date: datetime | None = None
    photos: list[PhotoInput] = Field(default_factory=list, max_length=3)


class TaskUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    budget: int | None = Field(default=None, ge=0)
    district: str | None = Field(default=None, max_length=120)
    scheduled_date: datetime | None = None


class TaskResponse(BaseModel):
    id: int
    customer_id: int
    customer: TaskCustomerSummary
    category_id: int
    category: CategoryResponse
    title: str
    description: str
    budget: int | None = None
    district: str | None = None
    scheduled_date: datetime | None = None
    status: TaskStatus
    applications_count: int = 0
    photo_ids: list[int] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    total: int
    page: int
    page_size: int
    pages: int
