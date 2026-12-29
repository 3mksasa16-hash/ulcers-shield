from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import DATA_DIR
from backend.app.core.project import PROJECT_DESCRIPTION, OUTPUT_SEMANTICS
from backend.app.core.time import utcnow
from backend.app.models import Alert, Device, Report, RiskHistory, SensorReading
from backend.app.schemas import ReportRequest


class ReportService:
    def create_report(self, db: Session, request: ReportRequest, user_id: str | None = None) -> Report:
        summary = self._build_summary(db, request)
        reports_dir = DATA_DIR / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        report = Report(patient_id=request.patient_id, device_id=request.device_id, generated_by_user_id=user_id, report_type=request.report_type, status="complete", summary=summary, created_at=utcnow())
        db.add(report)
        db.flush()
        path = reports_dir / f"{report.id}.md"
        path.write_text(self._render_markdown(summary), encoding="utf-8")
        report.file_path = str(path)
        return report

    def _build_summary(self, db: Session, request: ReportRequest) -> dict:
        filters = []
        if request.device_id:
            device = db.scalar(select(Device).where(Device.device_uid == request.device_id)) or db.get(Device, request.device_id)
            if device:
                filters.append(SensorReading.device_id == device.id)
        if request.patient_id:
            filters.append(SensorReading.patient_id == request.patient_id)
        sensor_query = select(func.count(SensorReading.id), func.avg(SensorReading.filtered_value), func.max(SensorReading.filtered_value)).where(*filters)
        count, avg_pressure, max_pressure = db.execute(sensor_query).one()
        return {
            "generatedAt": utcnow().isoformat(),
            "patientId": request.patient_id,
            "deviceId": request.device_id,
            "sensorReadingCount": count or 0,
            "averagePressure": round(float(avg_pressure or 0.0), 3),
            "maxPressure": round(float(max_pressure or 0.0), 3),
            "riskRecords": db.scalar(select(func.count(RiskHistory.id))) or 0,
            "alerts": db.scalar(select(func.count(Alert.id)).where(Alert.type.notin_(["pump", "battery"]))) or 0,
            "projectDescription": PROJECT_DESCRIPTION,
            "prototypeNotice": OUTPUT_SEMANTICS,
            "pressureUnit": "normalized (0-1); physical calibration unverified",
        }

    def _render_markdown(self, summary: dict) -> str:
        lines = ["# Ulcers Shield Pressure-Risk Monitoring Report", "", summary["projectDescription"], "", summary["prototypeNotice"], ""]
        for key, value in summary.items():
            lines.append(f"- {key}: {value}")
        return "\n".join(lines) + "\n"
