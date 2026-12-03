from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Response
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import get_current_user
from app.modules.marketplace.models import AvailabilitySlot
from app.modules.orders.models import Order, OrderStatus
from app.modules.services.models import Service
from app.modules.users.models import User

router = APIRouter(prefix="/availability", tags=["Availability"])


class SlotInput(BaseModel):
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class SlotResponse(SlotInput):
    id: int
    booked: bool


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
            AvailabilitySlot.provider_id == service_provider_id(service),
        )
        .with_for_update()
    )
    if (
        slot is None
        or slot.starts_at <= datetime.now(UTC)
        or slot.ends_at - slot.starts_at < timedelta(minutes=service.duration_minutes or 60)
        or db.scalar(select(slot_is_booked()).where(AvailabilitySlot.id == slot.id))
    ):
        raise ConflictError("Это время уже недоступно. Выберите другое.", code="SLOT_UNAVAILABLE")
    return slot


def query_slots(db: Session, provider_id: int, duration: int | None = None) -> list[SlotResponse]:
    booked = slot_is_booked()
    stmt = select(AvailabilitySlot, booked).where(
        AvailabilitySlot.provider_id == provider_id, AvailabilitySlot.starts_at > datetime.now(UTC)
    )
    if duration is not None:
        stmt = stmt.where(
            ~booked,
            AvailabilitySlot.ends_at - AvailabilitySlot.starts_at >= timedelta(minutes=duration),
        )
    rows = db.execute(stmt.order_by(AvailabilitySlot.starts_at).limit(120)).all()
    return [
        SlotResponse(id=slot.id, starts_at=slot.starts_at, ends_at=slot.ends_at, booked=reserved)
        for slot, reserved in rows
    ]


@router.get("/services/{service_id}", response_model=list[SlotResponse])
def service_slots(service_id: int, db: Session = Depends(get_db)) -> list[SlotResponse]:
    service = db.get(Service, service_id)
    if service is None:
        raise NotFoundError("Услуга не найдена")
    provider_id = service_provider_id(service)
    if provider_id is None or not service.is_available:
        return []
    return query_slots(db, provider_id, service.duration_minutes or 60)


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
    # Serialize edits to a provider's schedule, including simultaneous additions.
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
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
    return SlotResponse(id=slot.id, starts_at=slot.starts_at, ends_at=slot.ends_at, booked=False)


@router.delete("/me/{slot_id}", status_code=204)
def remove_slot(
    slot_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    slot = db.scalar(
        select(AvailabilitySlot)
        .where(AvailabilitySlot.id == slot_id, AvailabilitySlot.provider_id == user.id)
        .with_for_update()
    )
    if slot is None:
        raise NotFoundError("Интервал не найден")
    if db.scalar(select(slot_is_booked()).where(AvailabilitySlot.id == slot.id)):
        raise ConflictError("Этот интервал уже занят заказом.")
    db.delete(slot)
    db.commit()
    return Response(status_code=204)
