from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.modules.users.models import Profile, User
from app.modules.users.schemas import PublicUserProfileResponse, UserProfileUpdateRequest


def get_user_with_profile(db: Session, user_id: int) -> User:
    stmt = select(User).options(joinedload(User.profile)).where(User.id == user_id)
    user = db.scalar(stmt)
    if not user or not user.profile:
        raise NotFoundError("Пользователь не найден", code="USER_NOT_FOUND")
    return user


def update_user_profile(
    db: Session, user: User, payload: UserProfileUpdateRequest
) -> User:
    profile = user.profile
    if profile is None:
        profile = Profile(user_id=user.id)
        db.add(profile)
        db.flush()

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)

    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return user


def get_public_user_profile(db: Session, user_id: int) -> PublicUserProfileResponse:
    from app.modules.services.models import Service

    user = get_user_with_profile(db, user_id)
    if not user.is_active:
        raise NotFoundError("Пользователь не найден", code="USER_NOT_FOUND")

    services_stmt = (
        select(Service)
        .where(Service.provider_user_id == user.id)
        .order_by(Service.created_at.desc())
    )
    user_services = list(db.scalars(services_stmt).all())

    profile = user.profile
    return PublicUserProfileResponse(
        id=user.id,
        full_name=profile.full_name,
        bio=profile.bio,
        district=profile.district,
        skills=profile.skills or [],
        is_provider=profile.is_provider,
        is_available=profile.is_available,
        rating=profile.rating,
        reviews_count=profile.reviews_count,
        is_verified=user.is_verified,
        created_at=user.created_at,
        services=[
            {
                "id": svc.id,
                "category_id": svc.category_id,
                "title": svc.title,
                "description": svc.description,
                "price_min": svc.price_min,
                "price_max": svc.price_max,
                "duration_minutes": svc.duration_minutes,
                "district": svc.district,
                "is_available": svc.is_available,
                "created_at": svc.created_at,
            }
            for svc in user_services
        ],
    )
