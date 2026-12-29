from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.core.time import utcnow
from backend.app.models import Log


def write_log(db: Session, *, source: str, level: str, message: str, context: dict | None = None, device_id: str | None = None, patient_id: str | None = None, user_id: str | None = None) -> Log:
    entry = Log(source=source, level=level, message=message, context=context, device_id=device_id, patient_id=patient_id, user_id=user_id, created_at=utcnow())
    db.add(entry)
    return entry
