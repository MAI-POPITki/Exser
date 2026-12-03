from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.categories.schemas import CategoryResponse

ProviderType = Literal["user", "company"]
ServiceSortBy = Literal["price_asc", "price_desc", "rating_desc", "newest"]


class ServiceProviderSummary(BaseModel):
    type: ProviderType
    id: int
    name: str
    district: str | None = None
    rating: float
    reviews_count: int
    is_verified: bool


class ServiceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(ge=1)
    company_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=4000)
    price_min: int = Field(ge=0)
    price_max: int | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    district: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_available: bool = True

    @model_validator(mode="after")
    def validate_price_range(self) -> "ServiceCreateRequest":
        if self.price_max is not None and self.price_max < self.price_min:
            raise ValueError("price_max не может быть меньше price_min")
        return self


class ServiceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=4000)
    price_min: int | None = Field(default=None, ge=0)
    price_max: int | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    district: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_available: bool | None = None


class ServiceResponse(BaseModel):
    id: int
    category_id: int
    category: CategoryResponse
    provider_user_id: int | None = None
    company_id: int | None = None
    provider: ServiceProviderSummary
    title: str
    description: str
    price_min: int
    price_max: int | None = None
    duration_minutes: int | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    distance_km: float | None = None
    is_available: bool
    created_at: datetime
    updated_at: datetime


class ServiceListResponse(BaseModel):
    items: list[ServiceResponse]
    total: int
    page: int
    page_size: int
    pages: int
