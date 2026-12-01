from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.reviews import service
from app.modules.reviews.schemas import ReviewCreateRequest, ReviewResponse
from app.modules.users.models import User

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def create_review(
    payload: ReviewCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReviewResponse:
    return service.create_review(db, current_user, payload)


@router.get("", response_model=list[ReviewResponse])
def get_reviews(
    target_user_id: int | None = Query(default=None, ge=1),
    target_company_id: int | None = Query(default=None, ge=1),
    order_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[ReviewResponse]:
    return service.list_reviews(
        db,
        target_user_id=target_user_id,
        target_company_id=target_company_id,
        order_id=order_id,
    )
