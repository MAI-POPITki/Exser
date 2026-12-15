from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Response
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import get_current_user
from app.modules.companies.models import Company
from app.modules.marketplace.models import AvailabilitySlot, Staff
from app.modules.orders.models import Order, OrderStatus
from app.modules.services.models import Service
from app.modules.users.models import User

router = APIRouter(prefix="/availability", tags=["Availability"])


class SlotInput(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    company_id: int | None = None
    service_id: int | None = None
    discount_pct: int = Field(default=0, ge=0, le=90)
    expires_at: AwareDatetime | None = None


class SlotResponse(SlotInput):
    id: int
    booked: bool
    price: int | None = None


def check_manual_assignments(db, provider_id, start, end, exclude_id=None):
    # Caller holds the provider row while assigning a visit or publishing a shift.
    jobs = db.scalars(
        select(Order).where(
            Order.assigned_id == provider_id,
            Order.id != exclude_id,
            Order.availability_slot_id.is_(None),
            Order.status.in_([OrderStatus.CREATED, OrderStatus.CONFIRMED, OrderStatus.IN_PROGRESS]),
            Order.scheduled_at < end,
            Order.scheduled_at > start - timedelta(days=1),
        )
    )
    for job in jobs:
        minutes = (job.service.duration_minutes if job.service else None) or 60
        if job.scheduled_at + timedelta(minutes=minutes) > start:
            raise ConflictError("Мастеру уже назначен заказ на это время")


def discount(slot):
    return slot.discount_pct if not slot.expires_at or slot.expires_at > datetime.now(UTC) else 0


def price(service, slot):
    return (service.price_min * (100 - discount(slot)) + 50) // 100


def eligible(service):
    slot = AvailabilitySlot
    owner = slot.provider_id == service_provider_id(service)
    scope = and_(owner, slot.company_id.is_(None))
    if service.company_id:
        staff = exists().where(
            Staff.company_id == service.company_id,
            Staff.user_id == slot.provider_id,
            Staff.role == "master",
        )
        scope = or_(scope, and_(slot.company_id == service.company_id, or_(owner, staff)))
    return and_(scope, or_(slot.service_id.is_(None), slot.service_id == service.id))


def present(slot, booked, service=None):
    return SlotResponse(
        id=slot.id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        booked=booked,
        company_id=slot.company_id,
        service_id=slot.service_id,
        discount_pct=discount(slot),
        expires_at=slot.expires_at,
        price=price(service, slot) if service else None,
    )


def slot_is_booked():
    return exists().where(
        Order.availability_slot_id == AvailabilitySlot.id,
        Order.status != OrderStatus.CANCELLED,
    )


def service_provider_id(service: Service) -> int | None:
    return service.company.owner_id if service.company is not None else service.provider_user_id


def lock_available_slot(db: Session, service: Service, slot_id: int) -> AvailabilitySlot:
    slot = db.scalar(
        select(AvailabilitySlot)
        .where(
            AvailabilitySlot.id == slot_id,
            eligible(service),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        slot is None
        or slot.starts_at <= datetime.now(UTC)
        or slot.ends_at - slot.starts_at < timedelta(minutes=service.duration_minutes or 60)
        or db.scalar(select(slot_is_booked()).where(AvailabilitySlot.id == slot.id))
    ):
        raise ConflictError("Это время уже недоступно. Выберите другое.", code="SLOT_UNAVAILABLE")
    return slot


def query_slots(
    db: Session,
    provider_id: int,
    service: Service | None = None,
    *,
    start=None,
    end=None,
    exclude=None,
) -> list[SlotResponse]:
    booked = slot_is_booked()
    stmt = select(AvailabilitySlot, booked).where(
        (eligible(service) if service else AvailabilitySlot.provider_id == provider_id),
        AvailabilitySlot.starts_at > datetime.now(UTC),
    )
    if service is not None:
        duration = service.duration_minutes or 60
        stmt = stmt.where(
            ~booked,
            AvailabilitySlot.ends_at - AvailabilitySlot.starts_at >= timedelta(minutes=duration),
        )
    if start is not None:
        stmt = stmt.where(
            AvailabilitySlot.starts_at >= start,
            AvailabilitySlot.starts_at < end,
            AvailabilitySlot.provider_id != exclude,
        )
    else:
        stmt = stmt.limit(120)
    rows = db.execute(stmt.order_by(AvailabilitySlot.starts_at, AvailabilitySlot.id)).all()
    return [present(slot, reserved, service) for slot, reserved in rows]


@router.get("/services/{service_id}", response_model=list[SlotResponse])
def service_slots(service_id: int, db: Session = Depends(get_db)) -> list[SlotResponse]:
    service = db.get(Service, service_id)
    if service is None:
        raise NotFoundError("Услуга не найдена")
    provider_id = service_provider_id(service)
    if provider_id is None or not service.is_available:
        return []
    return query_slots(db, provider_id, service)


@router.get("/me", response_model=list[SlotResponse])
def my_slots(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[SlotResponse]:
    return query_slots(db, user.id)


@router.post("/me", status_code=201, response_model=SlotResponse)
def add_slot(
    payload: SlotInput, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> SlotResponse:
    now = datetime.now(UTC)
    if (
        payload.starts_at <= now
        or payload.ends_at > now + timedelta(days=90)
        or not timedelta(minutes=5) <= payload.ends_at - payload.starts_at <= timedelta(days=1)
    ):
        raise BadRequestError("Укажите интервал от 5 минут до 24 часов в ближайшие 90 дней.")
    if payload.company_id is not None:
        company = db.get(Company, payload.company_id)
        member = db.get(Staff, (payload.company_id, user.id))
        if not company or (company.owner_id != user.id and (not member or member.role != "master")):
            raise BadRequestError("Недоступная компания")
    if payload.service_id is not None:
        svc = db.get(Service, payload.service_id)
        if (
            not svc
            or svc.company_id != payload.company_id
            or (not svc.company_id and svc.provider_user_id != user.id)
        ):
            raise BadRequestError("Недоступная услуга")
        if payload.ends_at - payload.starts_at < timedelta(minutes=svc.duration_minutes or 60):
            raise BadRequestError("Интервал короче услуги")
    if payload.discount_pct and not payload.service_id:
        raise BadRequestError("Укажите услугу для скидки")
    if payload.expires_at and not now < payload.expires_at <= payload.starts_at:
        raise BadRequestError("Проверьте срок скидки")
    # Serialize edits to a provider's schedule, including simultaneous additions.
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    check_manual_assignments(db, user.id, payload.starts_at, payload.ends_at)
    overlap = db.scalar(
        select(AvailabilitySlot.id)
        .where(
            AvailabilitySlot.provider_id == user.id,
            AvailabilitySlot.starts_at < payload.ends_at,
            AvailabilitySlot.ends_at > payload.starts_at,
        )
        .limit(1)
    )
    if overlap is not None:
        raise ConflictError("Это время пересекается с другим интервалом.")
    slot = AvailabilitySlot(provider_id=user.id, **payload.model_dump())
    db.add(slot)
    db.commit()
    return present(slot, False)


@router.delete("/me/{slot_id}", status_code=204)
def remove_slot(
    slot_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    slot = db.scalar(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.id == slot_id, AvailabilitySlot.provider_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if slot is None:
        raise NotFoundError("Интервал не найден")
    if db.scalar(select(slot_is_booked()).where(AvailabilitySlot.id == slot.id)):
        raise ConflictError("Этот интервал уже занят заказом.")
    db.delete(slot)
    db.commit()
    return Response(status_code=204)


@router.get("/offers")
def offers(db: Session = Depends(get_db)):
    now = datetime.now(UTC)
    rows = db.execute(
        select(AvailabilitySlot, Service)
        .join(Service, Service.id == AvailabilitySlot.service_id)
        .where(
            AvailabilitySlot.starts_at > now,
            AvailabilitySlot.discount_pct > 0,
            Service.is_available,
            or_(AvailabilitySlot.expires_at.is_(None), AvailabilitySlot.expires_at > now),
            ~slot_is_booked(),
        )
        .order_by(AvailabilitySlot.starts_at)
        .limit(200)
    )
    result = []
    for slot, svc in rows:
        if slot.provider_id != service_provider_id(svc):
            member = db.get(Staff, (svc.company_id, slot.provider_id)) if svc.company_id else None
            if not member or member.role != "master":
                continue
        if slot.ends_at - slot.starts_at >= timedelta(minutes=svc.duration_minutes or 60):
            result.append(
                dict(slot=present(slot, False, svc), title=svc.title, base_price=svc.price_min)
            )
    return result
