from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import Alert, User
from backend.app.schemas import AlertRead
from backend.app.security import require_min_role
from backend.app.services.alert_service import AlertService
from backend.app.services.log_service import write_log

router = APIRouter(prefix="/alerts", tags=["Alerts"])
service = AlertService()


@router.get("", response_model=list[AlertRead])
def list_alerts(status: str | None = None, db: Session = Depends(get_db)) -> list[Alert]:
    query = select(Alert).where(Alert.type.notin_(["pump", "battery"])).order_by(desc(Alert.created_at)).limit(500)
    if status:
        query = query.where(Alert.status == status)
    return list(db.scalars(query).all())


@router.post("/{alert_id}/acknowledge", response_model=AlertRead)
def acknowledge(alert_id: str, db: Session = Depends(get_db), user: User = Depends(require_min_role("caregiver"))) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None or alert.type in {"pump", "battery"}:
        raise HTTPException(status_code=404, detail="Alert not found")
    service.acknowledge(db, alert, user.id)
    write_log(db, source="backend", level="INFO", message="Alert acknowledged", context={"alertId": alert_id}, user_id=user.id)
    db.commit()
    db.refresh(alert)
    return alert


@router.post("/{alert_id}/resolve", response_model=AlertRead)
def resolve(alert_id: str, db: Session = Depends(get_db), user: User = Depends(require_min_role("caregiver"))) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None or alert.type in {"pump", "battery"}:
        raise HTTPException(status_code=404, detail="Alert not found")
    service.resolve(db, alert, user.id)
    write_log(db, source="backend", level="INFO", message="Alert resolved", context={"alertId": alert_id}, user_id=user.id)
    db.commit()
    db.refresh(alert)
    return alert
