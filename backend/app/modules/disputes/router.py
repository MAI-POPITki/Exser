from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.disputes import invitations, service
from app.modules.disputes.schemas import (
    CaseDetail,
    CaseSummary,
    EntryInput,
    InfoRequest,
    ModeratorActivationInput,
    ReviewInput,
)
from app.modules.media.photos import photo_response
from app.modules.users.models import User

router = APIRouter(prefix="/disputes", tags=["Disputes"])


@router.get("", response_model=list[CaseSummary])
def list_queue(
    resolved: bool = False,
    page: int = Query(default=1, ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CaseSummary]:
    return service.list_queue(db, user, resolved=resolved, page=page)


@router.post("/activate-moderator", status_code=204)
def activate_moderator(
    payload: ModeratorActivationInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    invitations.activate(db, user, payload.code.get_secret_value())
    return Response(status_code=204)


@router.get("/{order_id}", response_model=CaseDetail | None)
def get_dispute(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> CaseDetail | None:
    return service.get_dispute(db, order_id, user)


@router.post("/{order_id}", response_model=CaseDetail, status_code=201)
def open_dispute(
    order_id: int,
    payload: EntryInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaseDetail:
    return service.open_dispute(db, order_id, user, payload)


@router.post("/{order_id}/reply", response_model=CaseDetail)
def reply(
    order_id: int,
    payload: EntryInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaseDetail:
    return service.reply(db, order_id, user, payload)


@router.post("/{order_id}/request-info", response_model=CaseDetail)
def request_info(
    order_id: int,
    payload: InfoRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaseDetail:
    return service.request_info(db, order_id, user, payload.reason)


@router.post("/{order_id}/decision", response_model=CaseDetail)
def decide(
    order_id: int,
    payload: ReviewInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaseDetail:
    return service.decide(db, order_id, user, payload)


@router.get("/{order_id}/photos/{photo_id}", response_class=Response)
def get_photo(
    order_id: int,
    photo_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    return photo_response(service.get_photo(db, order_id, photo_id, user), private=True)
