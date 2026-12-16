from datetime import UTC, datetime, timedelta
from itertools import combinations
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError
from app.core.security import get_current_user
from app.modules.logistics.grouper import haversine_km
from app.modules.marketplace.availability import check_manual_assignments, service_provider_id
from app.modules.marketplace.models import AvailabilitySlot, Deal, Enrollment, MoveOffer
from app.modules.marketplace.together import active, offered
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.schemas import OrderCreateRequest
from app.modules.orders.service import stage_order
from app.modules.services.models import Service
from app.modules.users.models import User

router = APIRouter(prefix="/deals", tags=["Deals"])


class Publish(BaseModel):
    kind: Literal["queue", "group", "combo"]
    title: str = Field(min_length=2, max_length=100)
    ids: list[int] = Field(min_length=1, max_length=5)
    minimum: int = Field(ge=2, le=20)
    discount: int = Field(ge=0, le=80)


class Schedule(BaseModel):
    starts_at: AwareDatetime
    count: int


class Proposal(BaseModel):
    neighbor: int
    starts_at: AwareDatetime
    discount: int = Field(ge=1, le=80)


class Decision(BaseModel):
    token: str
    accept: bool


def reduced(price, percent):
    return (price * (100 - percent) + 50) // 100


def rate(deal, count):
    if deal.kind == "group":
        return min(90, deal.discount + max(0, count - deal.minimum) * 5)
    return deal.discount


def members(db, deal):
    return db.scalars(
        select(Enrollment.user_id).where(Enrollment.deal_id == deal.id)
        .order_by(Enrollment.joined_at, Enrollment.user_id)
    ).all()


def lock_deal(db, deal_id):
    deal = db.get(Deal, deal_id, with_for_update=True)
    if not deal or deal.closed:
        raise ConflictError("Предложение закрыто")
    return deal


def available(db, deal):
    for item in deal.items:
        service = db.get(Service, item["id"], with_for_update=True)
        if (
            not service or not service.is_available
            or service_provider_id(service) != deal.owner_id
            or service.price_min != item["price"]
            or service.company_id != item["company"]
        ):
            raise ConflictError("Услуга или её цена изменилась. Обновите предложение.")


@router.post("")
def publish(data: Publish, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ids = sorted(set(data.ids))
    services = [db.get(Service, key) for key in ids]
    if any(not s or not s.is_available or service_provider_id(s) != user.id for s in services):
        raise ForbiddenError()
    if data.kind == "combo":
        companies = {s.company_id for s in services}
        if len(ids) < 2 or None in companies or len(companies) != 1:
            raise BadRequestError("Выберите разные услуги одной компании")
    elif len(ids) != 1:
        raise BadRequestError("Для выезда выберите одну услугу")
    if len(data.title.strip()) < 2 or (data.kind != "queue" and not data.discount):
        raise BadRequestError("Проверьте название и скидку")
    items = [
        dict(id=s.id, title=s.title, price=s.price_min, company=s.company_id)
        for s in services
    ]
    deal = Deal(kind=data.kind, owner_id=user.id, title=data.title.strip(), items=items,
                minimum=data.minimum, discount=data.discount)
    db.add(deal)
    db.flush()
    result = {"id": deal.id}
    db.commit()
    return result


@router.put("/{key}/join")
def join(key: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    deal = lock_deal(db, key)
    if user.id == deal.owner_id or deal.kind == "combo":
        raise ForbiddenError()
    available(db, deal)
    people = members(db, deal)
    if user.id not in people:
        if len(people) >= 20:
            raise ConflictError("Мест больше нет")
        db.add(Enrollment(deal_id=key, user_id=user.id))
    db.commit()
    return {"ok": True}


@router.put("/{key}/leave")
def leave(key: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lock_deal(db, key)
    row = db.get(Enrollment, (key, user.id))
    if row:
        db.delete(row)
    db.commit()
    return {"ok": True}


@router.put("/{key}/close")
def close(key: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    deal = lock_deal(db, key)
    if deal.owner_id != user.id:
        raise ForbiddenError()
    deal.closed = True
    db.commit()
    return {"ok": True}


def free_time(db, provider, start, end, exclude=None):
    if start <= datetime.now(UTC):
        raise ConflictError("Выберите будущее время")
    check_manual_assignments(db, provider, start, end, exclude)
    slots = select(AvailabilitySlot.id).where(
        AvailabilitySlot.provider_id == provider,
        AvailabilitySlot.starts_at < end,
        AvailabilitySlot.ends_at > start,
    )
    if exclude:
        old_slot = db.get(Order, exclude).availability_slot_id
        if old_slot:
            slots = slots.where(AvailabilitySlot.id != old_slot)
    if db.scalar(slots):
        raise ConflictError("В календаре на это время уже опубликован интервал")
    jobs = db.scalars(select(Order).where(
        Order.provider_user_id == provider, Order.id != exclude,
        Order.status.in_([OrderStatus.CREATED, OrderStatus.CONFIRMED, OrderStatus.IN_PROGRESS]),
        Order.scheduled_at < end, Order.scheduled_at >= start - timedelta(days=1),
    ))
    for job in jobs:
        duration = (job.service.duration_minutes if job.service else None) or 60
        if job.scheduled_at + timedelta(minutes=duration) > start:
            raise ConflictError("В это время есть другой заказ")


@router.post("/{key}/book")
def book(key: int, data: Schedule, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    deal = lock_deal(db, key)
    combo = deal.kind == "combo"
    if (combo and deal.owner_id == user.id) or (not combo and deal.owner_id != user.id):
        raise ForbiddenError()
    people = [user.id] if combo else members(db, deal)
    if not combo and (len(people) < deal.minimum or len(people) != data.count):
        raise ConflictError("Состав выезда изменился. Обновите страницу.")
    db.get(User, deal.owner_id, with_for_update=True)
    available(db, deal)
    percent = rate(deal, len(people))
    start = data.starts_at
    batch = f"deal-{key}-{user.id}-{int(start.timestamp())}"
    prior = db.scalars(select(Order.id).where(
        Order.plan_key == batch, Order.status != OrderStatus.CANCELLED,
    )).all()
    if prior:
        return {"orders": prior}
    orders = []
    for customer in people:
        for item in deal.items:
            service = db.get(Service, item["id"])
            end = start + timedelta(minutes=service.duration_minutes or 60)
            if not combo:
                free_time(db, deal.owner_id, start, end)
            payload = OrderCreateRequest(service_id=service.id, scheduled_at=start,
                                         comment=deal.title, expected_price=item["price"])
            order = stage_order(db, db.get(User, customer), payload)
            order.price = reduced(item["price"], percent)
            order.discount_pct = percent
            order.plan_key = batch
            if not combo:
                order.assigned_id = deal.owner_id
            orders.append(order.id)
            start = end + timedelta(minutes=15)
    if not combo:
        deal.closed = True
    db.commit()
    return {"orders": orders}


def nearby(a, b):
    return (
        a.customer_id != b.customer_id
        and a.service.category_id == b.service.category_id
        and not a.batch_key and not b.batch_key
        and (a.company_id, a.provider_user_id, a.assigned_id)
        == (b.company_id, b.provider_user_id, b.assigned_id)
        and abs(a.scheduled_at - b.scheduled_at) <= timedelta(hours=3)
        and haversine_km(a.visit_lat, a.visit_lon, b.visit_lat, b.visit_lon) <= 3
    )


def move_check(db, order, other, start):
    if not nearby(order, other):
        raise ConflictError("Заказы больше не подходят для переноса")
    gap = 5 + 4 * haversine_km(order.visit_lat, order.visit_lon, other.visit_lat, other.visit_lon)
    end = start + timedelta(minutes=order.service.duration_minutes or 60)
    other_end = other.scheduled_at + timedelta(minutes=other.service.duration_minutes or 60)
    if (start == order.scheduled_at or abs(start - other.scheduled_at) > timedelta(hours=3)
            or (end + timedelta(minutes=gap) > other.scheduled_at
                and other_end + timedelta(minutes=gap) > start)):
        raise ConflictError("Оставьте время на работу и дорогу в пределах трёх часов")
    provider = order.assigned_id or service_provider_id(order.service)
    db.get(User, provider, with_for_update=True)
    free_time(db, provider, start, end, order.id)


def pair_for(db, actor, key, neighbor):
    rows = db.scalars(offered(db, actor).where(Order.id.in_([key, neighbor]))
                      .order_by(Order.id).with_for_update(of=Order)).all()
    if len(rows) != 2:
        raise ForbiddenError()
    by_id = {o.id: o for o in rows}
    return by_id[key], by_id[neighbor]


@router.put("/move/{key}")
def propose(key: int, data: Proposal, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    order, other = pair_for(db, user, key, data.neighbor)
    move_check(db, order, other, data.starts_at)
    db.merge(MoveOffer(order_id=key, neighbor_id=other.id, starts_at=data.starts_at,
                       original=order.scheduled_at, author_id=user.id, price=order.price,
                       discount=data.discount, token=uuid4().hex))
    db.commit()
    return {"ok": True}


@router.put("/answer/{key}")
def answer(key: int, data: Decision, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    offer = db.get(MoveOffer, key)
    if not offer or offer.token != data.token:
        raise ConflictError("Предложение устарело")
    order = db.get(Order, key)
    if order.customer_id != user.id:
        raise ForbiddenError()
    if data.accept:
        order, other = pair_for(db, db.get(User, offer.author_id), key, offer.neighbor_id)
        db.refresh(order)
        offer = db.get(MoveOffer, key, with_for_update=True, populate_existing=True)
        if not offer:
            raise ConflictError("Предложение уже обработано")
        if (offer.token != data.token or order.scheduled_at != offer.original
                or order.price != offer.price):
            raise ConflictError("Условия изменились")
        move_check(db, order, other, offer.starts_at)
        order.scheduled_at = offer.starts_at
        order.availability_slot_id = None
        order.price = reduced(order.price, offer.discount)
        base = order.base_price or offer.price
        order.discount_pct = round(100 * (1 - order.price / base)) if base else 0
        if not order.assigned_id:
            order.assigned_id = other.assigned_id = service_provider_id(order.service)
        order.batch_key = other.batch_key = str(uuid4())
    else:
        offer = db.get(MoveOffer, key, with_for_update=True, populate_existing=True)
        if not offer:
            raise ConflictError("Предложение уже обработано")
        if offer.token != data.token:
            raise ConflictError("Предложение изменилось")
    db.delete(offer)
    db.commit()
    return {"ok": True}


@router.get("/pending")
def pending(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"count": len(db.scalars(incoming(user)).all())}


def incoming(user):
    return select(MoveOffer).join(Order, Order.id == MoveOffer.order_id).where(
        Order.customer_id == user.id, *active(), Order.visit_lat.is_not(None),
        Order.batch_key.is_(None), MoveOffer.starts_at > datetime.now(UTC),
        MoveOffer.original == Order.scheduled_at, MoveOffer.price == Order.price,
    )


@router.get("")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    catalog = []
    for service in db.scalars(select(Service).where(Service.is_available)):
        if service_provider_id(service) == user.id:
            catalog.append(dict(id=service.id, title=service.title, company=service.company_id))
    cards = []
    for deal in db.scalars(select(Deal).where(~Deal.closed).order_by(Deal.id.desc())):
        people = members(db, deal)
        percent = rate(deal, len(people))
        cards.append(dict(
            id=deal.id, title=deal.title, kind=deal.kind, items=deal.items,
            own=deal.owner_id == user.id, joined=user.id in people, count=len(people),
            position=people.index(user.id) + 1 if user.id in people else None,
            maximum=sum(reduced(i["price"], deal.discount) for i in deal.items),
            minimum=deal.minimum, discount=percent,
            total=sum(reduced(i["price"], percent) for i in deal.items),
        ))
    rows = db.scalars(offered(db, user).order_by(Order.scheduled_at).limit(200)).all()
    pairs = []
    for a, b in combinations(rows, 2):
        if nearby(a, b):
            pairs.append(dict(
                orders=[dict(id=o.id, title=o.title, time=o.scheduled_at) for o in (a, b)],
                km=round(haversine_km(a.visit_lat, a.visit_lon, b.visit_lat, b.visit_lon), 2),
            ))
    offers = db.scalars(incoming(user)).all()
    return dict(catalog=catalog, cards=cards, pairs=pairs, offers=[
        dict(id=o.order_id, time=o.starts_at, old=o.original, price=o.price,
             total=reduced(o.price, o.discount), token=o.token)
        for o in offers
    ])
