import math

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.categories.models import Category
from app.modules.categories.schemas import CategoryResponse
from app.modules.media.photos import prepare_photo
from app.modules.tasks.models import Task, TaskPhoto, TaskStatus
from app.modules.tasks.schemas import (
    TaskCreateRequest,
    TaskCustomerSummary,
    TaskListResponse,
    TaskResponse,
    TaskUpdateRequest,
)
from app.modules.users.models import User, UserRole


def _to_task_response(task: Task) -> TaskResponse:
    profile = task.customer.profile
    customer = TaskCustomerSummary(
        id=task.customer.id,
        full_name=profile.full_name if profile else "",
        district=profile.district if profile else None,
        is_verified=task.customer.is_verified,
    )
    return TaskResponse(
        id=task.id,
        customer_id=task.customer_id,
        customer=customer,
        category_id=task.category_id,
        category=CategoryResponse.model_validate(task.category),
        title=task.title,
        description=task.description,
        budget=task.budget,
        district=task.district,
        scheduled_date=task.scheduled_date,
        status=task.status,
        applications_count=len(task.applications),
        photo_ids=[photo.id for photo in task.photos],
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


def _load_task(db: Session, task_id: int) -> Task | None:
    stmt = (
        select(Task)
        .options(
            joinedload(Task.category),
            joinedload(Task.customer).joinedload(User.profile),
            selectinload(Task.applications),
            selectinload(Task.photos),
        )
        .where(Task.id == task_id)
    )
    return db.scalar(stmt)


def list_tasks(
    db: Session,
    *,
    q: str | None = None,
    category_id: int | None = None,
    district: str | None = None,
    status: TaskStatus | None = None,
    customer_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> TaskListResponse:
    stmt = select(Task).join(Category, Task.category_id == Category.id)

    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Task.title.ilike(pattern),
                Task.description.ilike(pattern),
                Task.district.ilike(pattern),
                Category.name.ilike(pattern),
            )
        )
    if category_id is not None:
        stmt = stmt.where(Task.category_id == category_id)
    if district:
        stmt = stmt.where(Task.district.ilike(f"%{district.strip()}%"))
    if status is not None:
        stmt = stmt.where(Task.status == status)
    if customer_id is not None:
        stmt = stmt.where(Task.customer_id == customer_id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    items_stmt = (
        stmt.options(
            joinedload(Task.category),
            joinedload(Task.customer).joinedload(User.profile),
            selectinload(Task.applications),
            selectinload(Task.photos),
        )
        .order_by(Task.created_at.desc(), Task.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(items_stmt).unique().all())

    return TaskListResponse(
        items=[_to_task_response(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def create_task(
    db: Session,
    current_user: User,
    payload: TaskCreateRequest,
) -> TaskResponse:
    category = db.scalar(select(Category).where(Category.id == payload.category_id))
    if category is None:
        raise NotFoundError("Категория не найдена", code="CATEGORY_NOT_FOUND")

    task = Task(
        customer_id=current_user.id,
        category_id=category.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        budget=payload.budget,
        district=payload.district.strip() if payload.district else None,
        scheduled_date=payload.scheduled_date,
        status=TaskStatus.OPEN,
    )
    photos = [prepare_photo(photo) for photo in payload.photos]
    db.add(task)
    db.flush()
    db.add_all([TaskPhoto(task_id=task.id, data=photo) for photo in photos])
    db.commit()
    return get_task(db, task.id)


def get_task(db: Session, task_id: int) -> TaskResponse:
    task = _load_task(db, task_id)
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")
    return _to_task_response(task)


def get_task_photo(db: Session, task_id: int, photo_id: int) -> bytes:
    data = db.scalar(
        select(TaskPhoto.data).where(TaskPhoto.id == photo_id, TaskPhoto.task_id == task_id)
    )
    if data is None:
        raise NotFoundError("Фото не найдено")
    return data


def update_task(
    db: Session,
    task_id: int,
    current_user: User,
    payload: TaskUpdateRequest,
) -> TaskResponse:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")

    if task.customer_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Редактировать задание может только его автор", code="FORBIDDEN")
    if task.status != TaskStatus.OPEN:
        raise ConflictError(
            "Редактировать можно только открытое задание",
            code="TASK_NOT_OPEN",
        )

    update_data = payload.model_dump(exclude_unset=True)
    if "category_id" in update_data and update_data["category_id"] is not None:
        cat = db.scalar(select(Category).where(Category.id == update_data["category_id"]))
        if cat is None:
            raise NotFoundError("Категория не найдена", code="CATEGORY_NOT_FOUND")

    for field, value in update_data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(task, field, value)

    db.add(task)
    db.commit()

    loaded = _load_task(db, task.id)
    assert loaded is not None
    return _to_task_response(loaded)


def delete_task(db: Session, task_id: int, current_user: User) -> None:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")

    if task.customer_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Удалять задание может только его автор", code="FORBIDDEN")
    if task.status != TaskStatus.OPEN:
        raise ConflictError(
            "Удалить можно только открытое задание",
            code="TASK_NOT_OPEN",
        )

    db.delete(task)
    db.commit()
