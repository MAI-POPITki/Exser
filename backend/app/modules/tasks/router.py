from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.media.photos import photo_response
from app.modules.tasks import service
from app.modules.tasks.models import TaskStatus
from app.modules.tasks.schemas import (
    TaskCreateRequest,
    TaskListResponse,
    TaskResponse,
    TaskUpdateRequest,
)
from app.modules.users.models import User

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.get("", response_model=TaskListResponse)
def get_tasks(
    q: str | None = Query(default=None, max_length=120),
    category_id: int | None = Query(default=None, ge=1),
    district: str | None = Query(default=None, max_length=120),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    customer_id: int | None = Query(default=None, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> TaskListResponse:
    return service.list_tasks(
        db,
        q=q,
        category_id=category_id,
        district=district,
        status=status_filter,
        customer_id=customer_id,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return service.create_task(db, current_user, payload)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
) -> TaskResponse:
    return service.get_task(db, task_id)


@router.get("/{task_id}/photos/{photo_id}", response_class=Response)
def get_task_photo(task_id: int, photo_id: int, db: Session = Depends(get_db)) -> Response:
    return photo_response(service.get_task_photo(db, task_id, photo_id))


@router.patch("/{task_id}", response_model=TaskResponse)
def patch_task(
    task_id: int,
    payload: TaskUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return service.update_task(db, task_id, current_user, payload)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_task(db, task_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
