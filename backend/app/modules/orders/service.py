from datetime import UTC, datetime

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.modules.companies.models import Company
from app.modules.disputes.models import OrderDispute
from app.modules.marketplace.availability import discount, lock_available_slot, price
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.schemas import (
    OrderCreateRequest,
    OrderPartySummary,
    OrderResponse,
    OrderRoleFilter,
)
from app.modules.services.models import Service
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User, UserRole

# Allowed transitions: (from_status, to_status) -> allowed actor roles
ALLOWED_TRANSITIONS: dict[tuple[OrderStatus, OrderStatus], set[str]] = {
    (OrderStatus.CREATED, OrderStatus.CONFIRMED): {"provider"},
    (OrderStatus.CREATED, OrderStatus.CANCELLED): {"customer", "provider"},
    (OrderStatus.CONFIRMED, OrderStatus.IN_PROGRESS): {"provider"},
    (OrderStatus.CONFIRMED, OrderStatus.CANCELLED): {"customer", "provider"},
    (OrderStatus.IN_PROGRESS, OrderStatus.COMPLETED): {"customer"},
    (OrderStatus.IN_PROGRESS, OrderStatus.DISPUTED): {"customer", "provider"},
    (OrderStatus.DISPUTED, OrderStatus.COMPLETED): {"admin"},
    (OrderStatus.DISPUTED, OrderStatus.CANCELLED): {"admin"},
}


def to_order_response(order: Order) -> OrderResponse:
    cust_profile = order.customer.profile
    customer = OrderPartySummary(
        type="user",
        id=order.customer.id,
        name=cust_profile.full_name if cust_profile else "",
        district=cust_profile.district if cust_profile else None,
    )
    if order.company is not None:
        provider = OrderPartySummary(
            type="company",
            id=order.company.id,
            name=order.company.name,
            district=order.company.district,
        )
    elif order.provider_user is not None:
        prov_profile = order.provider_user.profile
        provider = OrderPartySummary(
            type="user",
            id=order.provider_user.id,
            name=prov_profile.full_name if prov_profile else "",
            district=prov_profile.district if prov_profile else None,
        )
    else:
        provider = OrderPartySummary(type="user", id=0, name="Исполнитель", district=None)

    return OrderResponse(
        id=order.id,
        customer_id=order.customer_id,
        customer=customer,
        provider_user_id=order.provider_user_id,
        company_id=order.company_id,
        provider_actor_id=order.company.owner_id if order.company else order.provider_user_id,
        provider=provider,
        service_id=order.service_id,
        task_id=order.task_id,
        title=order.title,
        description=order.description,
        price=order.price,
        base_price=order.base_price,
        discount_pct=order.discount_pct,
        assigned_id=order.assigned_id,
        scheduled_at=order.scheduled_at,
        status=order.status,
        work_submitted_at=order.work_submitted_at,
        dispute_id=order.dispute_id,
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def load_order(db: Session, order_id: int, *, lock: bool = False) -> Order | None:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.customer).joinedload(User.profile),
            joinedload(Order.provider_user).joinedload(User.profile),
            joinedload(Order.company),
        )
        .where(Order.id == order_id)
    )
    if lock:
        stmt = stmt.with_for_update(of=Order).execution_options(populate_existing=True)
    return db.scalar(stmt)


def is_order_provider(order: Order, user: User) -> bool:
    if order.provider_user_id is not None and order.provider_user_id == user.id:
        return True
    if order.company is not None and order.company.owner_id == user.id:
        return True
    return False


def is_order_participant(order: Order, user: User) -> bool:
    return order.customer_id == user.id or is_order_provider(order, user)


def stage_order(
    db: Session,
    current_user: User,
    payload: OrderCreateRequest,
) -> Order:
    stmt = (
        select(Service)
        .options(joinedload(Service.company))
        .where(Service.id == payload.service_id)
        .with_for_update(of=Service, read=True)
        .execution_options(populate_existing=True)
    )
    svc = db.scalar(stmt)
    if svc is None:
        raise NotFoundError("Услуга не найдена", code="SERVICE_NOT_FOUND")
    if not svc.is_available:
        raise ConflictError("Услуга временно недоступна для заказа", code="SERVICE_UNAVAILABLE")

    if svc.provider_user_id == current_user.id or (
        svc.company is not None and svc.company.owner_id == current_user.id
    ):
        raise BadRequestError(
            "Нельзя оформить заказ на собственную услугу",
            code="CANNOT_ORDER_OWN_SERVICE",
        )

    description = svc.description
    if payload.comment and payload.comment.strip():
        description = f"{svc.description}\n\nКомментарий заказчика: {payload.comment.strip()}"

    slot = (
        lock_available_slot(db, svc, payload.availability_slot_id)
        if payload.availability_slot_id is not None
        else None
    )
    if payload.scheduled_at and (slot or payload.scheduled_at <= datetime.now(UTC)):
        raise BadRequestError("Выберите интервал или желаемое время в будущем")
    if slot and slot.provider_id == current_user.id:
        raise BadRequestError("Нельзя забронировать свою смену")
    total = price(svc, slot) if slot else svc.price_min
    if (
        slot and slot.discount_pct or payload.expected_price is not None
    ) and total != payload.expected_price:
        raise ConflictError("Цена изменилась. Выберите время заново.", code="SLOT_UNAVAILABLE")
    order = Order(
        base_price=svc.price_min,
        discount_pct=discount(slot) if slot else 0,
        assigned_id=slot.provider_id if slot and svc.company_id else None,
        availability_slot_id=slot.id if slot else None,
        customer_id=current_user.id,
        provider_user_id=svc.provider_user_id,
        company_id=svc.company_id,
        service_id=svc.id,
        task_id=None,
        title=svc.title,
        description=description,
        price=total,
        scheduled_at=slot.starts_at if slot else payload.scheduled_at,
        status=OrderStatus.CREATED,
    )
    db.add(order)
    db.flush()
    return order


def create_direct_order(
    db: Session, current_user: User, payload: OrderCreateRequest
) -> OrderResponse:
    order = stage_order(db, current_user, payload)
    db.commit()

    loaded = load_order(db, order.id)
    assert loaded is not None
    return to_order_response(loaded)


def list_my_orders(
    db: Session,
    current_user: User,
    role: OrderRoleFilter = "all",
    limit: int | None = None,
    offset: int = 0,
) -> list[OrderResponse]:
    owned_company_ids = list(
        db.scalars(select(Company.id).where(Company.owner_id == current_user.id)).all()
    )

    provider_conditions = [Order.provider_user_id == current_user.id]
    if owned_company_ids:
        provider_conditions.append(Order.company_id.in_(owned_company_ids))
    provider_expr = or_(*provider_conditions)

    stmt = select(Order).options(
        joinedload(Order.customer).joinedload(User.profile),
        joinedload(Order.provider_user).joinedload(User.profile),
        joinedload(Order.company),
    )

    if role == "customer":
        stmt = stmt.where(Order.customer_id == current_user.id)
    elif role == "provider":
        stmt = stmt.where(provider_expr)
    else:
        stmt = stmt.where(or_(Order.customer_id == current_user.id, provider_expr))

    ordered_stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    ordered_stmt = ordered_stmt.offset(offset).limit(limit)
    orders = list(db.scalars(ordered_stmt).unique().all())
    return [to_order_response(order) for order in orders]


def get_order_detail(db: Session, order_id: int, current_user: User) -> OrderResponse:
    order = load_order(db, order_id)
    if order is None:
        raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")
    if current_user.role != UserRole.ADMIN and not is_order_participant(order, current_user):
        raise ForbiddenError("Доступ к заказу разрешён только его участникам", code="FORBIDDEN")
    return to_order_response(order)


def update_order_status(
    db: Session,
    order_id: int,
    new_status: OrderStatus,
    current_user: User,
) -> OrderResponse:
    order = load_order(db, order_id, lock=True)
    if order is None:
        raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")

    if current_user.role != UserRole.ADMIN and not is_order_participant(order, current_user):
        raise ForbiddenError("Изменять заказ могут только его участники.")
    if order.dispute_id is not None and (
        new_status == OrderStatus.DISPUTED
        or db.scalar(
            select(OrderDispute.id).where(
                OrderDispute.id == order.dispute_id, OrderDispute.decided_at.is_(None)
            )
        )
        is not None
    ):
        raise ConflictError("Управляйте спором на странице обращения.", code="ORDER_HAS_DISPUTE")

    allowed_actors = ALLOWED_TRANSITIONS.get((order.status, new_status))
    if allowed_actors is None:
        raise ConflictError(
            f"Переход статуса заказа {order.status.value} -> {new_status.value} недопустим",
            code="INVALID_STATUS_TRANSITION",
        )

    actor_roles: set[str] = set()
    if current_user.role == UserRole.ADMIN:
        actor_roles.add("admin")
    if order.customer_id == current_user.id:
        actor_roles.add("customer")
    if is_order_provider(order, current_user):
        actor_roles.add("provider")

    if not (actor_roles & allowed_actors):
        raise ForbiddenError(
            f"Ваша роль не позволяет перевести заказ в статус {new_status.value}",
            code="FORBIDDEN_TRANSITION",
        )

    if (
        order.status == OrderStatus.IN_PROGRESS
        and new_status == OrderStatus.COMPLETED
        and not order.work_submitted_at
    ):
        raise ConflictError("Исполнитель ещё не сдал работу")
    apply_order_status(db, order, new_status)
    db.commit()

    loaded = load_order(db, order.id)
    assert loaded is not None
    return to_order_response(loaded)


def ungroup(db: Session, order: Order):
    if order.batch_key:
        db.execute(update(Order).where(Order.batch_key == order.batch_key).values(batch_key=None))
        order.batch_key = None


def apply_order_status(db: Session, order: Order, new_status: OrderStatus) -> None:
    if new_status in (OrderStatus.CANCELLED, OrderStatus.IN_PROGRESS):
        ungroup(db, order)
        order.visit_lat = None
        order.visit_lon = None
    order.status = new_status
    db.add(order)

    if order.task_id is not None:
        task = db.scalar(select(Task).where(Task.id == order.task_id))
        if task is not None:
            if new_status == OrderStatus.COMPLETED:
                task.status = TaskStatus.COMPLETED
                db.add(task)
            elif new_status == OrderStatus.CANCELLED:
                task.status = TaskStatus.CANCELLED
                db.add(task)


def submit_work(db: Session, order_id: int, user: User) -> OrderResponse:
    order = load_order(db, order_id, lock=True)
    if order is None:
        raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")
    if not is_order_provider(order, user):
        raise ForbiddenError("Отметить работу выполненной может только исполнитель.")
    if order.status != OrderStatus.IN_PROGRESS:
        raise ConflictError("Заказ должен быть в работе.")
    if order.work_submitted_at is None:
        order.work_submitted_at = datetime.now(UTC)
        db.commit()
    return to_order_response(order)
