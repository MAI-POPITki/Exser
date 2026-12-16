from datetime import UTC, datetime
from itertools import combinations
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.security import get_current_user
from app.modules.companies.models import Company
from app.modules.logistics.grouper import GeoOrder, HaversineOrderGrouper, haversine_km
from app.modules.marketplace.models import Staff
from app.modules.orders.models import Order, OrderStatus
from app.modules.users.models import User

router = APIRouter(prefix="/together", tags=["Together"])


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Pair(BaseModel):
    ids: list[int] = Field(min_length=2, max_length=2)


def active():
    return (
        Order.status.in_([OrderStatus.CREATED, OrderStatus.CONFIRMED]),
        Order.scheduled_at > datetime.now(UTC),
        Order.service_id.is_not(None),
    )


def offered(db, user):
    companies = select(Company.id).where(Company.owner_id == user.id)
    dispatch = select(Staff.company_id).where(
        Staff.user_id == user.id, Staff.role == "dispatcher"
    )
    masters = select(Staff.company_id).where(Staff.user_id == user.id, Staff.role == "master")
    return select(Order).where(
        *active(),
        Order.visit_lat.is_not(None),
        or_(
            Order.provider_user_id == user.id,
            Order.company_id.in_(companies),
            Order.company_id.in_(dispatch),
            and_(Order.company_id.in_(masters), Order.assigned_id == user.id),
        ),
    )


def compatible(a, b):
    if (a.company_id, a.provider_user_id, a.assigned_id, a.service.category_id) != (
        b.company_id,
        b.provider_user_id,
        b.assigned_id,
        b.service.category_id,
    ) or a.customer_id == b.customer_id:
        return False
    geo = [GeoOrder(o.id, o.visit_lat, o.visit_lon, o.scheduled_at) for o in (a, b)]
    if len(HaversineOrderGrouper().group_orders(geo, max_time_diff_minutes=180)) != 1:
        return False
    first, second = sorted((a, b), key=lambda o: o.scheduled_at)
    distance = haversine_km(a.visit_lat, a.visit_lon, b.visit_lat, b.visit_lon)
    return (second.scheduled_at - first.scheduled_at).total_seconds() / 60 >= (
        first.service.duration_minutes or 60
    ) + 5 + distance * 4


@router.get("")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mine = db.scalars(select(Order).where(*active(), Order.customer_id == user.id)).all()
    rows = db.scalars(offered(db, user).order_by(Order.scheduled_at).limit(200)).all()
    pairs = []
    for a, b in combinations(rows, 2):
        if (b.scheduled_at - a.scheduled_at).total_seconds() > 10800:
            continue
        if a.batch_key == b.batch_key and compatible(a, b):
            pairs.append(
                dict(
                    ids=[a.id, b.id],
                    titles=[a.title, b.title],
                    times=[a.scheduled_at, b.scheduled_at],
                    distance=round(
                        haversine_km(a.visit_lat, a.visit_lon, b.visit_lat, b.visit_lon), 1
                    ),
                    grouped=bool(a.batch_key),
                )
            )
    return dict(
        orders=[
            dict(
                id=o.id,
                title=o.title,
                time=o.scheduled_at,
                joined=o.visit_lat is not None,
                grouped=bool(o.batch_key),
            )
            for o in mine
        ],
        pairs=pairs,
    )


@router.put("/pair")
def pair(payload: Pair, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        offered(db, user).where(Order.id.in_(payload.ids)).order_by(Order.id).with_for_update()
    ).all()
    if len(rows) != 2 or not compatible(*rows) or any(o.batch_key for o in rows):
        raise ConflictError("Заказы больше не подходят для объединения")
    rows[0].batch_key = rows[1].batch_key = str(uuid4())
    db.commit()
    return {"ok": True}


@router.put("/{order_id}")
def consent(
    order_id: int,
    point: Point | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.modules.orders.service import ungroup

    order = db.scalar(
        select(Order)
        .where(Order.id == order_id, Order.customer_id == user.id, *active())
        .with_for_update()
    )
    if not order:
        raise ForbiddenError()
    ungroup(db, order)
    order.visit_lat = round(point.lat, 3) if point else None
    order.visit_lon = round(point.lon, 3) if point else None
    db.commit()
    return {"ok": True}
