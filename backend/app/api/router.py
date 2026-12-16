from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppException
from app.modules.ai.router import router as ai_router
from app.modules.applications.router import router as applications_router
from app.modules.auth.router import router as auth_router
from app.modules.categories.router import router as categories_router
from app.modules.chat.router import router as chat_router
from app.modules.companies.router import router as companies_router
from app.modules.disputes.router import router as disputes_router
from app.modules.marketplace import deals, smartday, team, together
from app.modules.marketplace.availability import router as availability_router
from app.modules.marketplace.favorites import router as favorites_router
from app.modules.orders.router import router as orders_router
from app.modules.reports.router import router as reports_router
from app.modules.reviews.router import router as reviews_router
from app.modules.services.router import router as services_router
from app.modules.tasks.router import router as tasks_router
from app.modules.users.router import router as users_router

api_router = APIRouter()


@api_router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise AppException(
            detail="База данных недоступна",
            code="DATABASE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return {"status": "ok", "db": "ok"}


api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(companies_router)
api_router.include_router(categories_router)
api_router.include_router(services_router)
api_router.include_router(tasks_router)
api_router.include_router(applications_router)
api_router.include_router(orders_router)
api_router.include_router(reviews_router)
api_router.include_router(reports_router)
api_router.include_router(ai_router)
api_router.include_router(chat_router)

api_router.include_router(availability_router)
api_router.include_router(favorites_router)

api_router.include_router(disputes_router)

api_router.include_router(smartday.router)
api_router.include_router(team.router)
api_router.include_router(together.router)

api_router.include_router(deals.router)
