from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.modules.reports.models import Report, ReportStatus
from app.modules.reports.schemas import ReportCreateRequest, ReportUpdateRequest
from app.modules.users.models import User


def create_report(
    db: Session,
    current_user: User,
    payload: ReportCreateRequest,
) -> Report:
    report = Report(
        reporter_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        status=ReportStatus.OPEN,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_reports(
    db: Session,
    status_filter: ReportStatus | None = None,
) -> list[Report]:
    stmt = select(Report).order_by(Report.created_at.desc(), Report.id.desc())
    if status_filter is not None:
        stmt = stmt.where(Report.status == status_filter)
    return list(db.scalars(stmt).all())


def update_report_status(
    db: Session,
    report_id: int,
    payload: ReportUpdateRequest,
) -> Report:
    report = db.scalar(select(Report).where(Report.id == report_id))
    if report is None:
        raise NotFoundError("Жалоба не найдена", code="REPORT_NOT_FOUND")
    report.status = payload.status
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
