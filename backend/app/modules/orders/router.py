from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.orders import service
from app.modules.orders.schemas import (
    OrderCreateRequest,
    OrderResponse,
    OrderRoleFilter,
    OrderStatusUpdateRequest,
)
from app.modules.users.models import User

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return service.create_direct_order(db, current_user, payload)


@router.get("/me", response_model=list[OrderResponse])
def get_my_orders(
    role: OrderRoleFilter = Query(default="all"),
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    return service.list_my_orders(db, current_user, role=role, limit=limit, offset=offset)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return service.get_order_detail(db, order_id, current_user)


@router.patch("/{order_id}/status", response_model=OrderResponse)
def patch_order_status(
    order_id: int,
    payload: OrderStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return service.update_order_status(db, order_id, payload.status, current_user)


@router.post("/{order_id}/submit-work", response_model=OrderResponse)
def submit_work(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return service.submit_work(db, order_id, current_user)
