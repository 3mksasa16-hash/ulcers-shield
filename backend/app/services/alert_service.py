from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.time import utcnow
from backend.app.models import Alert

ALERT_COOLDOWN_SECONDS = 300
SEVERITY_RANK = {
    "low": 1,
    "info": 1,
    "medium": 2,
    "warning": 2,
    "high": 3,
    "critical": 3,
    "emergency": 4,
}


class AlertService:
    def raise_alert(
        self,
        db: Session,
        *,
        device_id: str,
        patient_id: str | None,
        alert_type: str,
        severity: str,
        title: str,
        message: str,
        context: dict | None = None,
        risk_history_id: str | None = None,
    ) -> Alert | None:
        since = utcnow() - timedelta(seconds=ALERT_COOLDOWN_SECONDS)
        existing = db.scalar(
            select(Alert).where(
                Alert.device_id == device_id,
                Alert.type == alert_type,
                Alert.status == "active",
                Alert.created_at >= since,
            )
        )
        if existing:
            previous_level = (existing.context or {}).get("riskLevel", "")
            next_level = (context or {}).get("riskLevel", "")
            pressure_escalated = (
                alert_type == "pressure"
                and next_level == "EMERGENCY"
                and previous_level != "EMERGENCY"
            )
            if (
                SEVERITY_RANK.get(severity.lower(), 0)
                > SEVERITY_RANK.get(existing.severity.lower(), 0)
                or pressure_escalated
            ):
                existing.severity = severity
                existing.title = title
                existing.message = message
                existing.context = context
                existing.risk_history_id = risk_history_id
            return existing
        alert = Alert(
            device_id=device_id,
            patient_id=patient_id,
            risk_history_id=risk_history_id,
            type=alert_type,
            severity=severity,
            status="active",
            title=title,
            message=message,
            context=context,
            created_at=utcnow(),
        )
        db.add(alert)
        return alert

    def acknowledge(self, db: Session, alert: Alert, user_id: str | None) -> Alert:
        alert.status = "acknowledged"
        alert.acknowledged_at = utcnow()
        alert.acknowledged_by_user_id = user_id
        return alert

    def resolve(self, db: Session, alert: Alert, user_id: str | None) -> Alert:
        alert.status = "resolved"
        alert.resolved_at = utcnow()
        if user_id and not alert.acknowledged_by_user_id:
            alert.acknowledged_by_user_id = user_id
        return alert
