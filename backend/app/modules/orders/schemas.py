from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.orders.models import OrderStatus

OrderRoleFilter = Literal["customer", "provider", "all"]


class OrderPartySummary(BaseModel):
    type: Literal["user", "company"]
    id: int
    name: str
    district: str | None = None


class OrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: int = Field(ge=1)
    availability_slot_id: int | None = Field(default=None, ge=1)
    scheduled_at: AwareDatetime | None = None
    expected_price: int | None = Field(default=None, ge=0)
    comment: str | None = Field(default=None, max_length=2000)


class OrderStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class OrderResponse(BaseModel):
    id: int
    customer_id: int
    customer: OrderPartySummary
    provider_user_id: int | None = None
    company_id: int | None = None
    provider_actor_id: int | None = None
    provider: OrderPartySummary
    service_id: int | None = None
    task_id: int | None = None
    title: str
    description: str
    price: int
    base_price: int | None = None
    discount_pct: int | None = None
    assigned_id: int | None = None
    scheduled_at: datetime | None = None
    status: OrderStatus
    work_submitted_at: datetime | None = None
    dispute_id: int | None = None
    created_at: datetime
    updated_at: datetime
