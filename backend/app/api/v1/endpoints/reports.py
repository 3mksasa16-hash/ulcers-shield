from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import User
from backend.app.schemas import ReportRequest
from backend.app.security import require_min_role
from backend.app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])
service = ReportService()


@router.post("")
def create_report(payload: ReportRequest, db: Session = Depends(get_db), user: User = Depends(require_min_role("caregiver"))) -> dict[str, object]:
    report = service.create_report(db, payload, user.id)
    db.commit()
    return {"id": report.id, "status": report.status, "summary": report.summary, "filePath": report.file_path}


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    from sqlalchemy import desc, select
    from backend.app.models import Report
    reports = db.scalars(select(Report).order_by(desc(Report.created_at)).limit(100)).all()
    return [{"id": report.id, "reportType": report.report_type, "status": report.status, "createdAt": report.created_at, "filePath": report.file_path} for report in reports]
