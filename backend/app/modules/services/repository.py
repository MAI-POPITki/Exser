from sqlalchemy import case, func, literal_column, or_, select
from sqlalchemy.orm import Session, joinedload

from app.modules.categories.models import Category
from app.modules.companies.models import Company
from app.modules.services.models import Service
from app.modules.services.schemas import ProviderType, ServiceSortBy
from app.modules.services.search import concepts, nearest
from app.modules.users.models import Profile, User


def search_services(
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
) -> tuple[list[Service], int]:
    effective_rating = func.coalesce(Profile.rating, Company.rating, 0.0)

    base_stmt = (
        select(Service)
        .join(Category, Service.category_id == Category.id)
        .outerjoin(Profile, Service.provider_user_id == Profile.user_id)
        .outerjoin(Company, Service.company_id == Company.id)
    )

    relevance = None
    if q and q.strip():
        scores = nearest(db, q)
        language = literal_column("'russian'::regconfig")
        words = func.to_tsvector(
            language, func.concat_ws(" ", Service.title, Service.description, Category.name)
        )
        full = words.op("@@")(func.plainto_tsquery(language, q))
        pattern = f"%{q.strip()}%"
        synonyms = or_(False, *(Service.title.ilike(f"%{term}%") for term in concepts(q)))
        relevance = case((Service.title.ilike(pattern), 5), (full, 4), (synonyms, 3), else_=1)
        if scores:
            relevance = relevance + case(scores, value=Service.id, else_=0)
        base_stmt = base_stmt.where(
            or_(
                full,
                Service.id.in_(scores.keys()),
                synonyms,
                Service.title.ilike(pattern),
                Service.description.ilike(pattern),
                Service.district.ilike(pattern),
                Category.name.ilike(pattern),
            )
        )
    if category_id is not None:
        base_stmt = base_stmt.where(Service.category_id == category_id)
    if min_price is not None:
        base_stmt = base_stmt.where(Service.price_min >= min_price)
    if max_price is not None:
        base_stmt = base_stmt.where(Service.price_min <= max_price)
    if min_rating is not None:
        base_stmt = base_stmt.where(effective_rating >= min_rating)
    if provider_type == "user":
        base_stmt = base_stmt.where(Service.provider_user_id.is_not(None))
    elif provider_type == "company":
        base_stmt = base_stmt.where(Service.company_id.is_not(None))
    if district:
        base_stmt = base_stmt.where(Service.district.ilike(f"%{district.strip()}%"))
    if is_available is not None:
        base_stmt = base_stmt.where(Service.is_available.is_(is_available))
    if provider_user_id is not None:
        base_stmt = base_stmt.where(Service.provider_user_id == provider_user_id)
    if company_id is not None:
        base_stmt = base_stmt.where(Service.company_id == company_id)

    distance = None
    if near is not None:
        latitude, longitude, radius = near
        cosine = func.sin(func.radians(latitude)) * func.sin(
            func.radians(Service.latitude)
        ) + func.cos(func.radians(latitude)) * func.cos(func.radians(Service.latitude)) * func.cos(
            func.radians(Service.longitude - longitude)
        )
        distance = 6371 * func.acos(func.greatest(-1.0, func.least(1.0, cosine)))
        base_stmt = base_stmt.where(
            Service.latitude.is_not(None), Service.longitude.is_not(None), distance <= radius
        )

    total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0

    if sort_by == "price_asc":
        order_clauses = (Service.price_min.asc(), Service.id.desc())
    elif sort_by == "price_desc":
        order_clauses = (Service.price_min.desc(), Service.id.desc())
    elif sort_by == "rating_desc":
        order_clauses = (effective_rating.desc(), Service.created_at.desc(), Service.id.desc())
    else:
        order_clauses = (Service.created_at.desc(), Service.id.desc())

    if distance is not None and sort_by == "newest":
        order_clauses = (distance.asc(), Service.id.desc())

    if relevance is not None and sort_by == "newest" and distance is None:
        order_clauses = (relevance.desc(), *order_clauses)
    items_stmt = (
        base_stmt.options(
            joinedload(Service.category),
            joinedload(Service.provider_user).joinedload(User.profile),
            joinedload(Service.company),
        )
        .order_by(*order_clauses)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.scalars(items_stmt).unique().all())
    return items, total


def get_service_with_relations(db: Session, service_id: int) -> Service | None:
    stmt = (
        select(Service)
        .options(
            joinedload(Service.category),
            joinedload(Service.provider_user).joinedload(User.profile),
            joinedload(Service.company),
        )
        .where(Service.id == service_id)
    )
    return db.scalar(stmt)
