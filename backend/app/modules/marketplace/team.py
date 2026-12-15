from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError
from app.core.security import get_current_user
from app.modules.companies.models import Company
from app.modules.marketplace.availability import check_manual_assignments
from app.modules.marketplace.models import AvailabilitySlot, Staff
from app.modules.orders.models import Order, OrderStatus
from app.modules.services.models import Service
from app.modules.services.service import _to_service_response
from app.modules.users.models import User

router = APIRouter(prefix="/team", tags=["Companies"])


class Member(BaseModel):
    user_id: int
    role: Literal["master", "dispatcher", "remove"]


@router.get("")
def workspace(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    roles = dict(
        db.execute(select(Staff.company_id, Staff.role).where(Staff.user_id == user.id)).all()
    )
    result = []
    for c in db.scalars(
        select(Company).where(or_(Company.owner_id == user.id, Company.id.in_(roles.keys())))
    ):
        role = "owner" if c.owner_id == user.id else roles[c.id]
        orders = select(Order).where(
            Order.company_id == c.id,
            Order.status.in_([OrderStatus.CREATED, OrderStatus.CONFIRMED, OrderStatus.IN_PROGRESS]),
        )
        if role == "master":
            orders = orders.where(Order.assigned_id == user.id)
        result.append(
            dict(
                id=c.id,
                name=c.name,
                role=role,
                staff=[
                    dict(
                        user_id=s.user_id,
                        role=s.role,
                        name=db.get(User, s.user_id).profile.full_name,
                    )
                    for s in db.scalars(select(Staff).where(Staff.company_id == c.id))
                ]
                if role != "master"
                else [],
                orders=[
                    dict(
                        id=o.id,
                        title=o.title,
                        status=o.status,
                        scheduled_at=o.scheduled_at,
                        assigned_id=o.assigned_id,
                        locked=o.availability_slot_id is not None and o.assigned_id is not None,
                    )
                    for o in db.scalars(orders.order_by(Order.id.desc()))
                ],
            )
        )
    return result


@router.put("/{company_id}")
def member(
    company_id: int,
    payload: Member,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = db.get(Company, company_id, with_for_update=True)
    if not company or company.owner_id != user.id:
        raise ForbiddenError()
    target = db.get(User, payload.user_id)
    if not target or target.id == user.id or not target.is_active:
        raise BadRequestError("Выберите другого действующего пользователя")
    row = db.get(Staff, (company_id, target.id))
    if row and row.role == "master" and payload.role != "master":
        from app.modules.orders.service import ungroup

        for order in db.scalars(
            select(Order)
            .where(
                Order.assigned_id == target.id,
                Order.company_id == company_id,
                Order.status.in_(
                    [OrderStatus.CREATED, OrderStatus.CONFIRMED, OrderStatus.IN_PROGRESS]
                ),
            )
            .order_by(Order.id)
            .with_for_update()
        ):
            ungroup(db, order)
            order.assigned_id = None
    if payload.role == "remove":
        if row:
            db.delete(row)
    else:
        db.merge(Staff(company_id=company_id, user_id=target.id, role=payload.role))
    db.commit()
    return {"ok": True}


@router.put("/{company_id}/orders/{order_id}")
def assign(
    company_id: int,
    order_id: int,
    user_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = db.get(Company, company_id, with_for_update=True)
    actor = db.get(Staff, (company_id, user.id))
    if not company or (company.owner_id != user.id and (not actor or actor.role != "dispatcher")):
        raise ForbiddenError()
    master = db.get(Staff, (company_id, user_id))
    order = db.get(Order, order_id, with_for_update=True)
    if (
        not master
        or master.role != "master"
        or not order
        or order.company_id != company_id
        or order.customer_id == user_id
    ):
        raise BadRequestError("Проверьте заказ и мастера")
    if (order.availability_slot_id and order.assigned_id) or order.status not in (
        OrderStatus.CREATED,
        OrderStatus.CONFIRMED,
    ):
        raise ConflictError("Заказ уже в работе или закреплён за сменой")
    from app.modules.orders.service import ungroup

    if order.scheduled_at:
        db.scalar(select(User.id).where(User.id == user_id).with_for_update())
        start = order.scheduled_at
        duration = (order.service.duration_minutes if order.service else None) or 60
        end = start + timedelta(minutes=duration)
        check_manual_assignments(db, user_id, start, end, order.id)
        if db.scalar(
            select(AvailabilitySlot.id)
            .where(
                AvailabilitySlot.provider_id == user_id,
                AvailabilitySlot.starts_at < end,
                AvailabilitySlot.ends_at > start,
            )
            .limit(1)
        ):
            raise ConflictError("В календаре мастера уже есть интервал")
    ungroup(db, order)
    order.assigned_id = user_id
    db.commit()
    return {"ok": True}


@router.get("/owned")
def owned_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned = select(Company.id).where(Company.owner_id == user.id)
    stmt = (
        select(Service)
        .options(
            joinedload(Service.company),
            joinedload(Service.category),
            joinedload(Service.provider_user).joinedload(User.profile),
        )
        .where(or_(Service.provider_user_id == user.id, Service.company_id.in_(owned)))
        .order_by(Service.id.desc())
    )
    return [_to_service_response(s) for s in db.scalars(stmt)]


@router.get("/services")
def catalog(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned = select(Company.id).where(Company.owner_id == user.id)
    masters = select(Staff.company_id).where(Staff.user_id == user.id, Staff.role == "master")
    return [
        dict(id=s.id, title=s.title, company_id=s.company_id)
        for s in db.scalars(
            select(Service).where(
                or_(
                    Service.provider_user_id == user.id,
                    Service.company_id.in_(owned),
                    Service.company_id.in_(masters),
                )
            )
        )
    ]
