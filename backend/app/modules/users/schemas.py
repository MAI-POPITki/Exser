from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import UserRole


class ProfilePrivateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    full_name: str
    bio: str | None = None
    district: str | None = None
    skills: list[str] = Field(default_factory=list)
    phone: str | None = None
    is_provider: bool
    is_available: bool
    rating: float
    reviews_count: int
    latitude: float | None = None
    longitude: float | None = None


class UserMeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: UserRole
    can_moderate_disputes: bool = False
    is_active: bool
    is_verified: bool
    created_at: datetime
    profile: ProfilePrivateResponse


class UserProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    bio: str | None = Field(default=None, max_length=2000)
    district: str | None = Field(default=None, max_length=120)
    skills: list[str] | None = Field(default=None, max_length=30)
    phone: str | None = Field(default=None, max_length=32)
    is_provider: bool | None = None
    is_available: bool | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)


class PublicUserProfileResponse(BaseModel):
    id: int
    full_name: str
    bio: str | None = None
    district: str | None = None
    skills: list[str] = Field(default_factory=list)
    is_provider: bool
    is_available: bool
    rating: float
    reviews_count: int
    is_verified: bool
    created_at: datetime
    services: list[dict[str, Any]] = Field(default_factory=list)
