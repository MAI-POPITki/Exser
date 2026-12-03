from typing import Literal

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.modules.companies.models import Company
from app.modules.marketplace.models import Favorite
from app.modules.services.models import Service
from app.modules.users.models import Profile, User

router = APIRouter(prefix="/favorites", tags=["Favorites"])
FavoriteKind = Literal["service", "provider", "company"]
targets = {"service": Service, "provider": User, "company": Company}


class FavoriteItem(BaseModel):
    kind: FavoriteKind
    target_id: int
    title: str


@router.get("", response_model=list[FavoriteItem])
def get_favorites(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[FavoriteItem]:
    rows = db.execute(
        select(Favorite, Service.title, Profile.full_name, Company.name)
        .outerjoin(Service, Service.id == Favorite.service_id)
        .outerjoin(Profile, Profile.user_id == Favorite.provider_id)
        .outerjoin(Company, Company.id == Favorite.company_id)
        .where(Favorite.user_id == user.id)
        .order_by(Favorite.id.desc())
    )
    items = []
    for favorite, service, provider, company in rows:
        if favorite.service_id is not None:
            items.append(FavoriteItem(kind="service", target_id=favorite.service_id, title=service))
        elif favorite.provider_id is not None:
            items.append(
                FavoriteItem(
                    kind="provider",
                    target_id=favorite.provider_id,
                    title=provider or "Пользователь",
                )
            )
        else:
            items.append(FavoriteItem(kind="company", target_id=favorite.company_id, title=company))
    return items


@router.put("/{kind}/{target_id}", status_code=204)
def save_favorite(
    kind: FavoriteKind,
    target_id: int = Path(ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    target_model = targets[kind]
    if (
        db.scalar(
            select(target_model.id)
            .where(target_model.id == target_id)
            .with_for_update(
                read=True,
                key_share=True,
            )
        )
        is None
    ):
        raise NotFoundError("Объект не найден")
    db.execute(
        insert(Favorite)
        .values(user_id=user.id, **{f"{kind}_id": target_id})
        .on_conflict_do_nothing(constraint=f"uq_favorites_{kind}")
    )
    db.commit()
    return Response(status_code=204)


@router.delete("/{kind}/{target_id}", status_code=204)
def remove_favorite(
    kind: FavoriteKind,
    target_id: int = Path(ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    db.execute(
        delete(Favorite).where(
            Favorite.user_id == user.id, getattr(Favorite, f"{kind}_id") == target_id
        )
    )
    db.commit()
    return Response(status_code=204)
