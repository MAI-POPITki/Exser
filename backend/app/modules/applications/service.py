from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.modules.applications.models import Application, ApplicationStatus
from app.modules.applications.schemas import (
    AcceptApplicationResponse,
    ApplicantSummary,
    ApplicationCreateRequest,
    ApplicationResponse,
)
from app.modules.companies.models import Company
from app.modules.orders.models import Order, OrderStatus
from app.modules.orders.service import load_order, to_order_response
from app.modules.tasks.models import Task, TaskStatus
from app.modules.users.models import User, UserRole


def _to_application_response(app_obj: Application) -> ApplicationResponse:
    if app_obj.company is not None:
        applicant = ApplicantSummary(
            type="company",
            id=app_obj.company.id,
            name=app_obj.company.name,
            district=app_obj.company.district,
            rating=app_obj.company.rating,
            reviews_count=app_obj.company.reviews_count,
            is_verified=app_obj.company.is_verified,
        )
    elif app_obj.applicant_user is not None and app_obj.applicant_user.profile is not None:
        profile = app_obj.applicant_user.profile
        applicant = ApplicantSummary(
            type="user",
            id=app_obj.applicant_user.id,
            name=profile.full_name,
            district=profile.district,
            rating=profile.rating,
            reviews_count=profile.reviews_count,
            is_verified=app_obj.applicant_user.is_verified,
        )
    else:
        applicant = ApplicantSummary(
            type="user",
            id=0,
            name="Исполнитель",
            district=None,
            rating=0.0,
            reviews_count=0,
            is_verified=False,
        )

    return ApplicationResponse(
        id=app_obj.id,
        task_id=app_obj.task_id,
        applicant_user_id=app_obj.applicant_user_id,
        company_id=app_obj.company_id,
        applicant=applicant,
        proposed_price=app_obj.proposed_price,
        message=app_obj.message,
        status=app_obj.status,
        created_at=app_obj.created_at,
    )


def _load_application(db: Session, application_id: int) -> Application | None:
    stmt = (
        select(Application)
        .options(
            joinedload(Application.applicant_user).joinedload(User.profile),
            joinedload(Application.company),
            joinedload(Application.task),
        )
        .where(Application.id == application_id)
    )
    return db.scalar(stmt)


def create_application(
    db: Session,
    task_id: int,
    current_user: User,
    payload: ApplicationCreateRequest,
) -> ApplicationResponse:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")
    if task.status != TaskStatus.OPEN:
        raise ConflictError("Откликаться можно только на открытое задание", code="TASK_NOT_OPEN")
    if task.customer_id == current_user.id:
        raise BadRequestError(
            "Нельзя откликаться на собственное задание",
            code="CANNOT_APPLY_OWN_TASK",
        )

    applicant_user_id: int | None = None
    company_id: int | None = None

    if payload.company_id is not None:
        company = db.scalar(select(Company).where(Company.id == payload.company_id))
        if company is None:
            raise NotFoundError("Компания не найдена", code="COMPANY_NOT_FOUND")
        if company.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenError(
                "Откликаться от имени компании может только её владелец",
                code="FORBIDDEN",
            )
        company_id = company.id
        existing = db.scalar(
            select(Application).where(
                Application.task_id == task.id,
                Application.company_id == company.id,
            )
        )
    else:
        applicant_user_id = current_user.id
        existing = db.scalar(
            select(Application).where(
                Application.task_id == task.id,
                Application.applicant_user_id == current_user.id,
            )
        )

    if existing is not None:
        raise ConflictError(
            "Вы уже оставили отклик на это задание",
            code="APPLICATION_ALREADY_EXISTS",
        )

    application = Application(
        task_id=task.id,
        applicant_user_id=applicant_user_id,
        company_id=company_id,
        proposed_price=payload.proposed_price,
        message=payload.message.strip(),
        status=ApplicationStatus.PENDING,
    )
    db.add(application)
    db.commit()

    loaded = _load_application(db, application.id)
    assert loaded is not None
    return _to_application_response(loaded)


def list_task_applications(
    db: Session,
    task_id: int,
    current_user: User,
) -> list[ApplicationResponse]:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")

    stmt = (
        select(Application)
        .options(
            joinedload(Application.applicant_user).joinedload(User.profile),
            joinedload(Application.company),
        )
        .where(Application.task_id == task.id)
        .order_by(Application.created_at.desc(), Application.id.desc())
    )

    if task.customer_id != current_user.id and current_user.role != UserRole.ADMIN:
        owned_company_ids = list(
            db.scalars(select(Company.id).where(Company.owner_id == current_user.id)).all()
        )
        if owned_company_ids:
            stmt = stmt.where(
                (Application.applicant_user_id == current_user.id)
                | (Application.company_id.in_(owned_company_ids))
            )
        else:
            stmt = stmt.where(Application.applicant_user_id == current_user.id)

    apps = list(db.scalars(stmt).unique().all())
    return [_to_application_response(a) for a in apps]


def accept_application(
    db: Session,
    application_id: int,
    current_user: User,
) -> AcceptApplicationResponse:
    application = _load_application(db, application_id)
    if application is None:
        raise NotFoundError("Отклик не найден", code="APPLICATION_NOT_FOUND")

    # Lock the task row to guarantee atomic acceptance
    task = db.scalar(
        select(Task)
        .where(Task.id == application.task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Задание не найдено", code="TASK_NOT_FOUND")

    if task.customer_id != current_user.id:
        raise ForbiddenError(
            "Принять отклик может только автор задания",
            code="FORBIDDEN",
        )

    db.refresh(application, ["status"])
    if task.status != TaskStatus.OPEN or application.status != ApplicationStatus.PENDING:
        raise ConflictError(
            "Задание уже не открыто или отклик не находится в статусе PENDING",
            code="CANNOT_ACCEPT_APPLICATION",
        )

    # 1. Accept selected application, reject all other applications for this task
    application.status = ApplicationStatus.ACCEPTED
    db.add(application)

    db.execute(
        update(Application)
        .where(
            Application.task_id == task.id,
            Application.id != application.id,
        )
        .values(status=ApplicationStatus.REJECTED)
    )

    # 2. Mark task as ASSIGNED
    task.status = TaskStatus.ASSIGNED
    db.add(task)

    # 3. Create CONFIRMED order in the same transaction
    order = Order(
        customer_id=task.customer_id,
        provider_user_id=application.applicant_user_id,
        company_id=application.company_id,
        service_id=None,
        task_id=task.id,
        title=task.title,
        description=task.description,
        price=application.proposed_price,
        scheduled_at=task.scheduled_date,
        status=OrderStatus.CONFIRMED,
    )
    db.add(order)
    db.commit()

    loaded_app = _load_application(db, application.id)
    loaded_order = load_order(db, order.id)
    assert loaded_app is not None and loaded_order is not None

    return AcceptApplicationResponse(
        application=_to_application_response(loaded_app),
        order=to_order_response(loaded_order),
    )
