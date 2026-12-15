from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.companies.models import Company
from app.modules.orders.models import OrderStatus
from app.modules.orders.service import is_order_provider, load_order
from app.modules.reviews.models import Review
from app.modules.reviews.schemas import ReviewCreateRequest, ReviewResponse
from app.modules.users.models import Profile, User


def _to_review_response(review: Review) -> ReviewResponse:
    author_name = (
        review.author.profile.full_name
        if review.author is not None and review.author.profile is not None
        else "Пользователь"
    )
    return ReviewResponse(
        id=review.id,
        order_id=review.order_id,
        author_id=review.author_id,
        author_name=author_name,
        target_user_id=review.target_user_id,
        target_company_id=review.target_company_id,
        rating=review.rating,
        comment=review.comment,
        created_at=review.created_at,
    )


def recalculate_target_rating(
    db: Session,
    *,
    target_user_id: int | None = None,
    target_company_id: int | None = None,
) -> None:
    if target_user_id is not None:
        avg_val, count_val = db.execute(
            select(func.avg(Review.rating), func.count(Review.id)).where(
                Review.target_user_id == target_user_id
            )
        ).one()
        profile = db.scalar(select(Profile).where(Profile.user_id == target_user_id))
        if profile is not None:
            profile.rating = round(float(avg_val), 2) if avg_val is not None else 0.0
            profile.reviews_count = int(count_val or 0)
            db.add(profile)
    elif target_company_id is not None:
        avg_val, count_val = db.execute(
            select(func.avg(Review.rating), func.count(Review.id)).where(
                Review.target_company_id == target_company_id
            )
        ).one()
        company = db.scalar(select(Company).where(Company.id == target_company_id))
        if company is not None:
            company.rating = round(float(avg_val), 2) if avg_val is not None else 0.0
            company.reviews_count = int(count_val or 0)
            db.add(company)


def create_review(
    db: Session,
    current_user: User,
    payload: ReviewCreateRequest,
) -> ReviewResponse:
    order = load_order(db, payload.order_id, lock=True)
    if order is None:
        raise NotFoundError("Заказ не найден", code="ORDER_NOT_FOUND")
    if order.status != OrderStatus.COMPLETED:
        raise ConflictError(
            "Оставить отзыв можно только по завершённому заказу",
            code="ORDER_NOT_COMPLETED",
        )

    is_customer = order.customer_id == current_user.id
    is_provider = is_order_provider(order, current_user)
    if not is_customer and not is_provider:
        raise ForbiddenError(
            "Оставить отзыв может только участник заказа",
            code="FORBIDDEN",
        )

    existing = db.scalar(
        select(Review).where(
            Review.order_id == order.id,
            Review.author_id == current_user.id,
        )
    )
    if existing is not None:
        raise ConflictError(
            "Вы уже оставили отзыв по этому заказу",
            code="REVIEW_ALREADY_EXISTS",
        )

    target_user_id: int | None = None
    target_company_id: int | None = None
    if is_customer:
        target_user_id = order.provider_user_id
        target_company_id = order.company_id
    else:
        target_user_id = order.customer_id

    if target_user_id is not None:
        db.scalar(select(Profile.id).where(Profile.user_id == target_user_id).with_for_update())
    else:
        db.scalar(select(Company.id).where(Company.id == target_company_id).with_for_update())
    review = Review(
        order_id=order.id,
        author_id=current_user.id,
        target_user_id=target_user_id,
        target_company_id=target_company_id,
        rating=payload.rating,
        comment=payload.comment.strip() if payload.comment else None,
    )
    db.add(review)
    db.flush()

    recalculate_target_rating(
        db,
        target_user_id=target_user_id,
        target_company_id=target_company_id,
    )
    db.commit()

    loaded = db.scalar(
        select(Review)
        .options(joinedload(Review.author).joinedload(User.profile))
        .where(Review.id == review.id)
    )
    assert loaded is not None
    return _to_review_response(loaded)


def list_reviews(
    db: Session,
    *,
    target_user_id: int | None = None,
    target_company_id: int | None = None,
    order_id: int | None = None,
) -> list[ReviewResponse]:
    stmt = (
        select(Review)
        .options(joinedload(Review.author).joinedload(User.profile))
        .order_by(Review.created_at.desc(), Review.id.desc())
    )
    if target_user_id is not None:
        stmt = stmt.where(Review.target_user_id == target_user_id)
    if target_company_id is not None:
        stmt = stmt.where(Review.target_company_id == target_company_id)
    if order_id is not None:
        stmt = stmt.where(Review.order_id == order_id)

    reviews = list(db.scalars(stmt).unique().all())
    return [_to_review_response(r) for r in reviews]
