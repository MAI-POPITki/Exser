import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.modules.categories.models import Category
from app.modules.categories.schemas import CategoryResponse
from app.modules.companies.models import Company
from app.modules.logistics.grouper import haversine_km
from app.modules.services import repository
from app.modules.services.models import Service
from app.modules.services.schemas import (
    ProviderType,
    ServiceCreateRequest,
    ServiceListResponse,
    ServiceProviderSummary,
    ServiceResponse,
    ServiceSortBy,
    ServiceUpdateRequest,
)
from app.modules.services.search import reindex
from app.modules.users.models import User, UserRole


def _to_service_response(svc: Service) -> ServiceResponse:
    if svc.company is not None:
        provider = ServiceProviderSummary(
            type="company",
            id=svc.company.id,
            name=svc.company.name,
            district=svc.company.district,
            rating=svc.company.rating,
            reviews_count=svc.company.reviews_count,
            is_verified=svc.company.is_verified,
        )
    elif svc.provider_user is not None and svc.provider_user.profile is not None:
        profile = svc.provider_user.profile
        provider = ServiceProviderSummary(
            type="user",
            id=svc.provider_user.id,
            name=profile.full_name,
            district=profile.district,
            rating=profile.rating,
            reviews_count=profile.reviews_count,
            is_verified=svc.provider_user.is_verified,
        )
    else:
        raise BadRequestError("У услуги отсутствует корректный владелец", code="INVALID_OWNER")

    return ServiceResponse(
        id=svc.id,
        category_id=svc.category_id,
        category=CategoryResponse.model_validate(svc.category),
        provider_user_id=svc.provider_user_id,
        company_id=svc.company_id,
        provider=provider,
        title=svc.title,
        description=svc.description,
        price_min=svc.price_min,
        price_max=svc.price_max,
        duration_minutes=svc.duration_minutes,
        district=svc.district,
        latitude=svc.latitude,
        longitude=svc.longitude,
        is_available=svc.is_available,
        created_at=svc.created_at,
        updated_at=svc.updated_at,
    )


def _ensure_service_owner_or_admin(svc: Service, current_user: User) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if svc.provider_user_id is not None and svc.provider_user_id == current_user.id:
        return
    if svc.company is not None and svc.company.owner_id == current_user.id:
        return
    raise ForbiddenError("Управлять услугой может только её владелец", code="FORBIDDEN")


def list_services(
    db: Session,
    *,
    q: str | None = None,
    category_id: int | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    provider_type: ProviderType | None = None,
    district: str | None = None,
    is_available: bool | None = None,
    provider_user_id: int | None = None,
    company_id: int | None = None,
    sort_by: ServiceSortBy = "newest",
    near: tuple[float, float, float] | None = None,
    page: int = 1,
    page_size: int = 20,
) -> ServiceListResponse:
    items, total = repository.search_services(
        db,
        q=q,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        provider_type=provider_type,
        district=district,
        is_available=is_available,
        provider_user_id=provider_user_id,
        company_id=company_id,
        sort_by=sort_by,
        near=near,
        page=page,
        page_size=page_size,
    )
    pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    responses = [_to_service_response(item) for item in items]
    if near is not None:
        for response in responses:
            if response.latitude is not None and response.longitude is not None:
                response.distance_km = round(
                    haversine_km(near[0], near[1], response.latitude, response.longitude), 1
                )
    return ServiceListResponse(
        items=responses,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def create_service(
    db: Session,
    current_user: User,
    payload: ServiceCreateRequest,
) -> ServiceResponse:
    category = db.scalar(select(Category).where(Category.id == payload.category_id))
    if category is None:
        raise NotFoundError("Категория не найдена", code="CATEGORY_NOT_FOUND")

    provider_user_id: int | None = None
    company_id: int | None = None

    if payload.company_id is not None:
        company = db.scalar(select(Company).where(Company.id == payload.company_id))
        if company is None:
            raise NotFoundError("Компания не найдена", code="COMPANY_NOT_FOUND")
        if company.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise ForbiddenError(
                "Создавать услугу от имени компании может только её владелец",
                code="FORBIDDEN",
            )
        company_id = company.id
    else:
        provider_user_id = current_user.id

    svc = Service(
        category_id=category.id,
        provider_user_id=provider_user_id,
        company_id=company_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        price_min=payload.price_min,
        price_max=payload.price_max,
        duration_minutes=payload.duration_minutes,
        district=payload.district.strip() if payload.district else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        is_available=payload.is_available,
    )

    db.add(svc)
    reindex(db, svc)
    db.commit()

    loaded = repository.get_service_with_relations(db, svc.id)
    assert loaded is not None
    return _to_service_response(loaded)


def get_service(db: Session, service_id: int) -> ServiceResponse:
    svc = repository.get_service_with_relations(db, service_id)
    if svc is None:
        raise NotFoundError("Услуга не найдена", code="SERVICE_NOT_FOUND")
    return _to_service_response(svc)


def update_service(
    db: Session,
    service_id: int,
    current_user: User,
    payload: ServiceUpdateRequest,
) -> ServiceResponse:
    svc = repository.get_service_with_relations(db, service_id)
    if svc is None:
        raise NotFoundError("Услуга не найдена", code="SERVICE_NOT_FOUND")

    _ensure_service_owner_or_admin(svc, current_user)

    update_data = payload.model_dump(exclude_unset=True)
    if "category_id" in update_data and update_data["category_id"] is not None:
        category = db.scalar(select(Category).where(Category.id == update_data["category_id"]))
        if category is None:
            raise NotFoundError("Категория не найдена", code="CATEGORY_NOT_FOUND")

    new_price_min = update_data.get("price_min", svc.price_min)
    new_price_max = update_data.get("price_max", svc.price_max)
    if new_price_max is not None and new_price_max < new_price_min:
        raise BadRequestError(
            "price_max не может быть меньше price_min",
            code="INVALID_PRICE_RANGE",
        )

    for field, value in update_data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(svc, field, value)


    db.add(svc)
    reindex(db, svc)
    db.commit()

    loaded = repository.get_service_with_relations(db, svc.id)
    assert loaded is not None
    return _to_service_response(loaded)


def delete_service(db: Session, service_id: int, current_user: User) -> None:
    svc = repository.get_service_with_relations(db, service_id)
    if svc is None:
        raise NotFoundError("Услуга не найдена", code="SERVICE_NOT_FOUND")

    _ensure_service_owner_or_admin(svc, current_user)
    db.delete(svc)
    db.commit()
