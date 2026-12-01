import math

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ForbiddenError, NotFoundError
from app.modules.companies.models import Company
from app.modules.companies.schemas import (
    CompanyCreateRequest,
    CompanyListResponse,
    CompanyResponse,
    CompanyUpdateRequest,
)
from app.modules.users.models import User, UserRole


def list_companies(
    db: Session,
    q: str | None = None,
    district: str | None = None,
    owner_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> CompanyListResponse:
    stmt = select(Company)

    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Company.name.ilike(pattern),
                Company.description.ilike(pattern),
            )
        )
    if district:
        stmt = stmt.where(Company.district.ilike(f"%{district.strip()}%"))
    if owner_id is not None:
        stmt = stmt.where(Company.owner_id == owner_id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    items_stmt = (
        stmt.order_by(Company.rating.desc(), Company.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(items_stmt).all())

    return CompanyListResponse(
        items=[CompanyResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def create_company(
    db: Session,
    current_user: User,
    payload: CompanyCreateRequest,
) -> Company:
    company = Company(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        district=payload.district.strip() if payload.district else None,
        inn_or_requisites=payload.inn_or_requisites.strip() if payload.inn_or_requisites else None,
    )
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


def get_company_detail(db: Session, company_id: int) -> Company:
    stmt = (
        select(Company)
        .options(selectinload(Company.services))
        .where(Company.id == company_id)
    )
    company = db.scalar(stmt)
    if company is None:
        raise NotFoundError("Компания не найдена", code="COMPANY_NOT_FOUND")
    return company


def update_company(
    db: Session,
    company_id: int,
    current_user: User,
    payload: CompanyUpdateRequest,
) -> Company:
    company = db.scalar(select(Company).where(Company.id == company_id))
    if company is None:
        raise NotFoundError("Компания не найдена", code="COMPANY_NOT_FOUND")

    if company.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Редактировать компанию может только её владелец", code="FORBIDDEN")

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(company, field, value)

    db.add(company)
    db.commit()
    db.refresh(company)
    return company
