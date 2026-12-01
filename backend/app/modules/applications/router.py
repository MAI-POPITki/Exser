from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.applications import service
from app.modules.applications.schemas import (
    AcceptApplicationResponse,
    ApplicationCreateRequest,
    ApplicationResponse,
)
from app.modules.users.models import User

router = APIRouter(tags=["Applications"])


@router.post(
    "/tasks/{task_id}/applications",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task_application(
    task_id: int,
    payload: ApplicationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    return service.create_application(db, task_id, current_user, payload)


@router.get(
    "/tasks/{task_id}/applications",
    response_model=list[ApplicationResponse],
)
def get_task_applications(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApplicationResponse]:
    return service.list_task_applications(db, task_id, current_user)


@router.post(
    "/applications/{application_id}/accept",
    response_model=AcceptApplicationResponse,
)
def accept_application(
    application_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AcceptApplicationResponse:
    return service.accept_application(db, application_id, current_user)
