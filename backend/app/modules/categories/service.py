from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.categories.models import Category


def list_categories(db: Session) -> list[Category]:
    stmt = select(Category).order_by(Category.id.asc())
    return list(db.scalars(stmt).all())
