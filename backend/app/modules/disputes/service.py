from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.modules.companies.models import Company
from app.modules.disputes.models import DisputeEntry, DisputePhoto, OrderDispute
from app.modules.disputes.schemas import (
    AuthorKind,
    CaseDetail,
    CaseSummary,
    EntryInput,
    EntryResult,
    ReviewInput,
)
from app.modules.media.photos import prepare_photo
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.service import (
    apply_order_status,
    is_order_provider,
    load_order,
    to_order_response,
)
from app.modules.users.models import User

OPENABLE_STATUSES = (OrderStatus.IN_PROGRESS, OrderStatus.COMPLETED, OrderStatus.DISPUTED)


def is_dispute_moderator(user: User) -> bool:
    return user.can_moderate_disputes and not user.email.endswith("@exser.local")


def get_order_and_viewer(db: Session, order_id: int, user: User, *, lock: bool = False):
    order = load_order(db, order_id, lock=lock)
    if order is None:
        raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")
    viewer: AuthorKind
    if order.customer_id == user.id:
        viewer = "customer"
    elif is_order_provider(order, user):
        viewer = "provider"
    elif is_dispute_moderator(user):
        viewer = "moderator"
    else:
        raise ForbiddenError("Нет доступа к материалам этого спора.")
    return order, viewer


def get_case(db: Session, order_id: int) -> OrderDispute | None:
    return db.scalar(select(OrderDispute).where(OrderDispute.order_id == order_id))


def require_case(db: Session, order_id: int, *, open_only: bool = False) -> OrderDispute:
    case = get_case(db, order_id)
    if case is None:
        raise NotFoundError("Обращение не найдено.")
    if open_only and case.status == "RESOLVED":
        raise ConflictError("По обращению уже принято решение.")
    return case


def summary(order: Order, case: OrderDispute) -> CaseSummary:
    return CaseSummary(
        id=case.id,
        order_id=order.id,
        title=order.title,
        status=case.status,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


def detail(db: Session, order: Order, case: OrderDispute, viewer: AuthorKind) -> CaseDetail:
    entries = db.scalars(
        select(DisputeEntry)
        .where(DisputeEntry.dispute_id == case.id)
        .options(selectinload(DisputeEntry.photos))
        .order_by(DisputeEntry.id)
    )
    return CaseDetail(
        **summary(order, case).model_dump(),
        order=to_order_response(order),
        viewer=viewer,
        entries=[
            EntryResult(
                id=entry.id,
                author_kind=entry.author_kind,
                body=entry.body,
                created_at=entry.created_at,
                photo_ids=[photo.id for photo in entry.photos],
            )
            for entry in entries
        ],
        outcome=case.outcome,
        recommended_amount=case.recommended_amount,
        decision_reason=case.decision_reason,
        decided_at=case.decided_at,
    )


def add_entry(
    db: Session, case: OrderDispute, user: User, viewer: AuthorKind, payload: EntryInput
) -> None:
    entry = DisputeEntry(
        dispute=case,
        author_id=user.id,
        author_kind=viewer,
        body=payload.body,
        photos=[DisputePhoto(data=prepare_photo(encoded)) for encoded in payload.photos],
    )
    db.add(entry)
    case.updated_at = datetime.now(UTC)


def list_queue(db: Session, user: User, *, resolved: bool, page: int) -> list[CaseSummary]:
    if not is_dispute_moderator(user):
        raise ForbiddenError("Требуются права модератора споров.")
    stmt = (
        select(Order, OrderDispute)
        .join(OrderDispute, OrderDispute.order_id == Order.id)
        .outerjoin(Company, Company.id == Order.company_id)
        .where(
            Order.customer_id != user.id,
            or_(Order.provider_user_id.is_(None), Order.provider_user_id != user.id),
            or_(Order.company_id.is_(None), Company.owner_id != user.id),
        )
        .offset((page - 1) * 25)
        .limit(25)
    )
    if resolved:
        stmt = stmt.where(OrderDispute.status == "RESOLVED").order_by(
            OrderDispute.decided_at.desc(), OrderDispute.id.desc()
        )
    else:
        stmt = stmt.where(OrderDispute.status != "RESOLVED").order_by(
            OrderDispute.created_at, OrderDispute.id
        )
    return [summary(order, case) for order, case in db.execute(stmt)]


def get_dispute(db: Session, order_id: int, user: User) -> CaseDetail | None:
    order, viewer = get_order_and_viewer(db, order_id, user)
    case = get_case(db, order.id)
    if case is None:
        if viewer == "moderator":
            raise NotFoundError("Обращение не найдено.")
        return None
    return detail(db, order, case, viewer)


def open_dispute(db: Session, order_id: int, user: User, payload: EntryInput) -> CaseDetail:
    order, viewer = get_order_and_viewer(db, order_id, user, lock=True)
    if viewer != "customer":
        raise ForbiddenError("Открыть обращение может только заказчик.")
    if get_case(db, order.id) is not None:
        raise ConflictError("По этому заказу уже есть обращение.")
    if order.status not in OPENABLE_STATUSES:
        raise ConflictError("Обращение доступно по заказу в работе или после завершения.")
    prior = OrderStatus.IN_PROGRESS if order.status == OrderStatus.DISPUTED else order.status
    case = OrderDispute(order_id=order.id, previous_order_status=prior.value, status="OPEN")
    add_entry(db, case, user, viewer, payload)
    apply_order_status(db, order, OrderStatus.DISPUTED)
    db.commit()
    db.refresh(order)
    return detail(db, order, case, viewer)


def reply(db: Session, order_id: int, user: User, payload: EntryInput) -> CaseDetail:
    order, viewer = get_order_and_viewer(db, order_id, user, lock=True)
    case = require_case(db, order.id, open_only=True)
    if viewer == "moderator":
        raise ForbiddenError("Для уточнений используйте запрос модератора.")
    add_entry(db, case, user, viewer, payload)
    case.status = "OPEN"
    db.commit()
    return detail(db, order, case, viewer)


def request_info(db: Session, order_id: int, user: User, reason: str) -> CaseDetail:
    order, viewer = get_order_and_viewer(db, order_id, user, lock=True)
    if viewer != "moderator":
        raise ForbiddenError("Только модератор может запросить уточнение.")
    case = require_case(db, order.id, open_only=True)
    add_entry(db, case, user, viewer, EntryInput(body=reason))
    case.status = "NEEDS_INFO"
    db.commit()
    return detail(db, order, case, viewer)


def decide(db: Session, order_id: int, user: User, payload: ReviewInput) -> CaseDetail:
    order, viewer = get_order_and_viewer(db, order_id, user, lock=True)
    if viewer != "moderator":
        raise ForbiddenError("Решение по спору принимает независимый модератор.")
    case = require_case(db, order.id, open_only=True)
    if payload.outcome == "PARTIAL":
        if payload.amount is None or payload.amount >= order.price:
            raise BadRequestError("Укажите сумму больше нуля и меньше стоимости заказа.")
        amount = payload.amount
    else:
        if payload.amount is not None:
            raise BadRequestError("Сумма вручную указывается только для частичного возврата.")
        amount = order.price if payload.outcome == "FULL" else None
    case.status = "RESOLVED"
    case.outcome = payload.outcome
    case.decision_reason = payload.reason
    case.recommended_amount = amount
    case.decided_at = datetime.now(UTC)
    case.decided_by_id = user.id
    order_status = OrderStatus(case.previous_order_status)
    if payload.outcome == "FULL" and order_status == OrderStatus.IN_PROGRESS:
        order_status = OrderStatus.CANCELLED
    apply_order_status(db, order, order_status)
    db.commit()
    return detail(db, order, case, viewer)


def get_photo(db: Session, order_id: int, photo_id: int, user: User) -> bytes:
    order, _ = get_order_and_viewer(db, order_id, user)
    case = require_case(db, order.id)
    data = db.scalar(
        select(DisputePhoto.data)
        .join(DisputeEntry, DisputeEntry.id == DisputePhoto.entry_id)
        .where(DisputeEntry.dispute_id == case.id, DisputePhoto.id == photo_id)
    )
    if data is None:
        raise NotFoundError("Фото не найдено.")
    return data
