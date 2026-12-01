from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CompanyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    district: str | None = Field(default=None, max_length=120)
    inn_or_requisites: str | None = Field(default=None, max_length=120)


class CompanyUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=3000)
    district: str | None = Field(default=None, max_length=120)
    inn_or_requisites: str | None = Field(default=None, max_length=120)


class CompanyServiceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    title: str
    description: str
    price_min: int
    price_max: int | None = None
    duration_minutes: int | None = None
    district: str | None = None
    is_available: bool
    created_at: datetime


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    name: str
    description: str | None = None
    district: str | None = None
    inn_or_requisites: str | None = None
    is_verified: bool
    rating: float
    reviews_count: int
    created_at: datetime


class CompanyDetailResponse(CompanyResponse):
    services: list[CompanyServiceSummary] = Field(default_factory=list)


class CompanyListResponse(BaseModel):
    items: list[CompanyResponse]
    total: int
    page: int
    page_size: int
    pages: int
