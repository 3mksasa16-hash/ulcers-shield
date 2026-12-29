from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.project import AI_NOTICE, OUTPUT_SEMANTICS
from backend.app.db.session import get_db
from backend.app.models import Device, MLPrediction, User
from backend.app.security import require_min_role
from backend.app.services.ml_inference import LATEST_MODEL, inspect_artifact
from backend.app.services.ml_training import DATASET_PATH, EVALUATION_PATH

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.get("/status")
def ml_status() -> dict[str, object]:
    evaluation = (
        json.loads(EVALUATION_PATH.read_text(encoding="utf-8"))
        if EVALUATION_PATH.exists()
        else None
    )
    compatibility, _ = inspect_artifact()
    return {
        **compatibility,
        "modelPath": str(LATEST_MODEL),
        "datasetPath": str(DATASET_PATH),
        "evaluation": evaluation,
        "safetyNote": f"{AI_NOTICE} {OUTPUT_SEMANTICS}",
        "artifactStatus": "historical artifact; Phase 6 final training pending",
        "evaluationNotice": "Preserved historical report only, under old features/labels; no current evaluation or accuracy claim. Phase 6 final training is pending eligible independently labelled real hardware data.",
    }


@router.get("/devices/{device_id}/latest")
def latest_ml_prediction(
    device_id: str, db: Annotated[Session, Depends(get_db)]
) -> dict[str, object]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(
        Device, device_id
    )
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    prediction = db.scalar(
        select(MLPrediction)
        .where(MLPrediction.device_id == device.id)
        .order_by(desc(MLPrediction.timestamp))
    )
    if prediction is None:
        return {
            "deviceId": device.device_uid,
            "status": "unavailable",
            "message": "No AI advisory pressure-risk classification recorded",
        }
    if (
        prediction.source == "hardware"
        and prediction.model_name == "Pico 2 W Edge Random Forest"
    ):
        features = prediction.features or {}
        return {
            "deviceId": device.device_uid,
            "status": prediction.status,
            "riskLevel": prediction.predicted_risk_level,
            "confidence": prediction.confidence,
            "probability": prediction.probability,
            "probabilities": features.get("probabilities"),
            "modelName": prediction.model_name,
            "modelVersion": prediction.model_version,
            "featureVersion": prediction.feature_version,
            "timestamp": prediction.timestamp,
            "source": "hardware",
            "message": prediction.message,
            "historicalRecord": False,
        }
    compatibility, _ = inspect_artifact()
    compatible_prediction = (
        prediction.feature_version == compatibility["currentFeatureVersion"]
        and compatibility["status"] == "available"
        and prediction.model_version == compatibility.get("modelVersion")
    )
    return {
        "deviceId": device.device_uid,
        "status": prediction.status if compatible_prediction else "unavailable",
        "riskLevel": prediction.predicted_risk_level if compatible_prediction else None,
        "confidence": prediction.confidence if compatible_prediction else None,
        "probability": prediction.probability if compatible_prediction else None,
        "modelName": prediction.model_name,
        "modelVersion": prediction.model_version,
        "featureVersion": prediction.feature_version,
        "timestamp": prediction.timestamp,
        "message": (
            AI_NOTICE if prediction.status == "available" else prediction.message
        )
        if compatible_prediction
        else compatibility["message"],
        "historicalRecord": prediction.feature_version
        != compatibility["currentFeatureVersion"],
    }


@router.post("/dataset/simulation")
def build_simulation_dataset(
    _: Annotated[User, Depends(require_min_role("administrator"))],
) -> dict[str, object]:
    raise HTTPException(
        status_code=409,
        detail="Phase 5 preserves historical datasets. Use the offline builder with a new explicit path; no default dataset replacement.",
    )


@router.post("/train")
def train_model(
    _: Annotated[User, Depends(require_min_role("administrator"))],
) -> dict[str, object]:
    raise HTTPException(
        status_code=409,
        detail="Phase 6 final training is pending eligible independently labelled real hardware data; no training/publishing/final test evaluation is enabled.",
    )
