from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_admin
from app.modules.reports import service
from app.modules.reports.models import Report, ReportStatus
from app.modules.reports.schemas import (
    ReportCreateRequest,
    ReportResponse,
    ReportUpdateRequest,
)
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Report:
    return service.create_report(db, current_user, payload)


@router.get("", response_model=list[ReportResponse])
def get_reports(
    status_filter: ReportStatus | None = Query(default=None, alias="status"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[Report]:
    return service.list_reports(db, status_filter=status_filter)


@router.patch("/{report_id}", response_model=ReportResponse)
def patch_report(
    report_id: int,
    payload: ReportUpdateRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Report:
    return service.update_report_status(db, report_id, payload)
