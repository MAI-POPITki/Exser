from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import (
    PublicUserProfileResponse,
    UserMeResponse,
    UserProfileUpdateRequest,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserMeResponse)
def patch_me(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    return service.update_user_profile(db, current_user, payload)


@router.get("/{user_id}", response_model=PublicUserProfileResponse)
def get_public_user(
    user_id: int,
    db: Session = Depends(get_db),
) -> PublicUserProfileResponse:
    return service.get_public_user_profile(db, user_id)
