from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import Device, RiskHistory

router = APIRouter(tags=["Risk"])


@router.get("/devices/{device_id}/risk/latest")
def latest_device_risk(device_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    risk = db.scalar(select(RiskHistory).where(RiskHistory.device_id == device.id).order_by(desc(RiskHistory.timestamp)))
    if risk is None:
        return {"deviceId": device.device_uid, "riskLevel": "UNKNOWN", "overallRiskScore": 0.0}
    return {
        "deviceId": device.device_uid,
        "riskLevel": risk.risk_level,
        "overallRiskScore": risk.overall_risk_score,
        "pressureScore": risk.pressure_score,
        "pressureDurationScore": risk.pressure_duration_score,
        "temperatureScore": risk.temperature_score,
        "movementScore": risk.movement_score,
        "pressureTrendScore": risk.pressure_trend_score,
        "pressureDistributionScore": risk.pressure_distribution_score,
        "timestamp": risk.timestamp,
    }


@router.get("/patients/{patient_id}/risk/history")
def patient_risk_history(patient_id: str, limit: int = 200, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    records = db.scalars(select(RiskHistory).where(RiskHistory.patient_id == patient_id).order_by(desc(RiskHistory.timestamp)).limit(min(limit, 1000))).all()
    return [{"timestamp": record.timestamp, "riskLevel": record.risk_level, "overallRiskScore": record.overall_risk_score, "pressureScore": record.pressure_score, "temperatureScore": record.temperature_score} for record in records]


@router.get("/devices/{device_id}/risk/history")
def device_risk_history(device_id: str, limit: int = 200, db: Session = Depends(get_db)) -> list[dict[str, object]]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(Device, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    records = db.scalars(select(RiskHistory).where(RiskHistory.device_id == device.id).order_by(desc(RiskHistory.timestamp)).limit(min(limit, 1000))).all()
    return [{"timestamp": record.timestamp, "riskLevel": record.risk_level, "overallRiskScore": record.overall_risk_score, "pressureScore": record.pressure_score, "temperatureScore": record.temperature_score} for record in records]
