from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError
from app.core.security import get_current_user
from app.modules.marketplace.availability import query_slots, service_provider_id
from app.modules.orders.models import Order
from app.modules.orders.schemas import OrderCreateRequest
from app.modules.orders.service import stage_order
from app.modules.services.models import Service
from app.modules.users.models import User

router = APIRouter(prefix="/smartday", tags=["SmartDay"])


class Window(BaseModel):
    service_ids: list[int] = Field(min_length=2, max_length=5)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    budget: int = Field(ge=0)
    buffer: int = Field(default=15, ge=0, le=180)


class Booking(Window):
    slots: dict[int, int]
    prices: dict[int, int]
    key: UUID


def propose(db, user, window):
    ids = window.service_ids
    span = window.ends_at - window.starts_at
    if len(set(ids)) != len(ids) or not timedelta(0) < span <= timedelta(days=1):
        raise BadRequestError("Выберите разные услуги и окно до 24 часов")
    candidates = []
    for i, service_id in enumerate(ids):
        svc = db.get(Service, service_id)
        if not svc or not svc.is_available or service_provider_id(svc) == user.id:
            raise ConflictError("Услуга недоступна для заказа")
        slots = query_slots(
            db,
            service_provider_id(svc),
            svc,
            start=window.starts_at,
            end=window.ends_at,
            exclude=user.id,
        )
        for slot in slots:
            end = slot.starts_at + timedelta(minutes=svc.duration_minutes or 60)
            if window.starts_at <= slot.starts_at and end <= window.ends_at:
                candidates.append((slot.starts_at, end, i, slot, svc.title))
    # For each subset keep only states that improve cost at a given finish time.
    states = {0: [(window.starts_at, 0, [])]}
    for start, end, i, slot, title in sorted(candidates, key=lambda row: row[0]):
        for mask, options in list(states.items()):
            if mask & (1 << i):
                continue
            best = min((o for o in options if o[0] <= start), key=lambda o: o[1], default=None)
            if best is None:
                continue
            total = best[1] + slot.price
            finish = end + timedelta(minutes=window.buffer)
            frontier = states.setdefault(mask | (1 << i), [])
            if any(t <= finish and cost <= total for t, cost, _ in frontier):
                continue
            frontier[:] = [o for o in frontier if o[0] < finish or o[1] < total]
            item = dict(
                service_id=ids[i],
                title=title,
                slot_id=slot.id,
                starts_at=start,
                ends_at=end,
                price=slot.price,
                discount_pct=slot.discount_pct,
            )
            frontier.append((finish, total, [*best[2], item]))
    options = states.get((1 << len(ids)) - 1)
    if not options:
        raise ConflictError("Нет совместимых интервалов. Измените день или запас времени.")
    _, total, items = min(options, key=lambda o: (o[1], o[0]))
    if total > window.budget:
        raise ConflictError(f"Минимальная стоимость плана {total} ₽. Увеличьте бюджет.")
    return {"items": items, "total": total}


@router.post("/preview")
def preview(window: Window, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return propose(db, user, window)


@router.post("/confirm")
def confirm(window: Booking, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    key = str(window.key)
    existing = db.scalars(
        select(Order).where(Order.customer_id == user.id, Order.plan_key == key)
    ).all()
    if existing:
        if {o.service_id: o.availability_slot_id for o in existing} != window.slots or {
            o.service_id: o.price for o in existing
        } != window.prices:
            raise ConflictError("Ключ плана уже использован")
        return {"order_ids": [o.id for o in existing]}
    # Lock resources in a stable order before verifying the current offer.
    db.scalars(
        select(Service)
        .where(Service.id.in_(window.service_ids))
        .order_by(Service.id)
        .with_for_update(read=True)
    ).all()
    plan = propose(db, user, window)
    if {r["service_id"]: r["slot_id"] for r in plan["items"]} != window.slots or {
        r["service_id"]: r["price"] for r in plan["items"]
    } != window.prices:
        raise ConflictError("План изменился. Рассчитайте его заново.")
    ids = []
    for service_id, slot in sorted(window.slots.items(), key=lambda pair: pair[1]):
        order = stage_order(
            db,
            user,
            OrderCreateRequest(
                service_id=service_id,
                availability_slot_id=slot,
                expected_price=window.prices[service_id],
            ),
        )
        order.plan_key = key
        ids.append(order.id)
    db.commit()
    return {"order_ids": ids}
