from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.core.config import DATA_DIR
from backend.app.services.ml_features import (
    FEATURE_VERSION,
    FeatureExtractor,
    TemporalFeatureStream,
)
from backend.app.services.ml_labels import LABEL_POLICY_VERSION, PRESSURE_CLASSES
from backend.app.services.ml_training import sample_from_packet

MODEL_DIR = DATA_DIR / "models"
LATEST_MODEL = MODEL_DIR / "latest_model.joblib"


@dataclass(frozen=True)
class MLPredictionResult:
    status: str
    predicted_risk_level: str | None = None
    probability: float | None = None
    confidence: float | None = None
    model_name: str | None = None
    model_version: str | None = None
    feature_version: str = FEATURE_VERSION
    features: dict[str, Any] | None = None
    message: str | None = None


def inspect_artifact(model_path=LATEST_MODEL):
    path = Path(model_path)
    state = {
        "status": "unavailable",
        "currentFeatureVersion": FEATURE_VERSION,
        "currentLabelPolicyVersion": LABEL_POLICY_VERSION,
        "retrainingRequired": True,
        "message": "No compatible Phase 6 serving artifact is available",
    }
    if not path.exists():
        return state, None
    try:
        import joblib

        artifact = joblib.load(path)
        metadata = artifact.get("metadata", {})
        old_feature = artifact.get("feature_version")
        old_label = artifact.get(
            "label_policy_version", metadata.get("label_provenance_version")
        )
        state.update(
            artifactFeatureVersion=old_feature,
            artifactLabelPolicyVersion=old_label,
            modelVersion=artifact.get("model_version"),
            modelName=artifact.get("model_name"),
        )
        if (
            old_feature != FEATURE_VERSION
            or artifact.get("features") != FeatureExtractor.feature_names
            or old_label != LABEL_POLICY_VERSION
        ):
            return {
                **state,
                "status": "incompatible",
                "message": "Historical model feature/label policy is incompatible; Phase 6 final training is pending eligible real hardware data",
            }, None
        if (
            artifact.get("serving_approved") is not True
            or not artifact.get("allowed_sources")
            or not set(artifact["allowed_sources"]).issubset({"simulation", "hardware"})
        ):
            return {
                **state,
                "status": "unapproved",
                "message": "A version-matching fixture/candidate is not approved for serving",
            }, None
        if not hasattr(artifact.get("model"), "predict"):
            raise ValueError("Artifact has no prediction pipeline")
        if set(getattr(artifact["model"], "classes_", ())) != set(PRESSURE_CLASSES):
            return {
                **state,
                "status": "incompatible",
                "message": "Serving model must use exactly the four versioned pressure classes; posture/incomplete class models are incompatible",
            }, None
        return {
            **state,
            "status": "available",
            "retrainingRequired": False,
            "message": "Compatible approved artifact",
        }, artifact
    except Exception as exc:  # noqa: BLE001 - inference boundary must fail safely for artifact/runtime failures
        return {
            **state,
            "status": "error",
            "message": f"Artifact inspection failed safely: {exc}",
        }, None


class MLInferenceService:
    def __init__(self, model_path=LATEST_MODEL):
        self.model_path = Path(model_path)
        self.stream = TemporalFeatureStream()
        self.extractor = self.stream.extractor

    def predict(self, packet, source, *, session_id=None):
        # V1 has no session identity. Do not guess one from sequence zero/reboots.
        # V2 collection remains collection-only; an approved caller must supply its session.
        features = None
        disposition = "explicit_session_required"
        if session_id:
            sample = sample_from_packet(packet, source, session_id)
            features, disposition = self.stream.push(sample)
        # Unscoped/invalid observations cannot be classified by any artifact.
        # Do not deserialize a model (and lazily import its ML stack) just to
        # return the existing unavailable result. Valid session features still
        # go through all version, approval and source compatibility checks.
        if features is None:
            return MLPredictionResult(
                status="unavailable",
                message=f"Causal features unavailable: {disposition}",
            )
        state, artifact = inspect_artifact(self.model_path)
        if artifact is None:
            return MLPredictionResult(
                status="unavailable",
                features=features,
                model_name=state.get("modelName"),
                model_version=state.get("modelVersion"),
                message=state["message"] + f"; sample disposition: {disposition}",
            )
        if source not in artifact["allowed_sources"]:
            return MLPredictionResult(
                status="unavailable",
                features=features,
                message="Artifact is not approved for this data source",
            )
        try:
            model = artifact["model"]
            vector = [self.extractor.vector(features)]
            prediction = str(model.predict(vector)[0])
            probability = None
            if hasattr(model, "predict_proba"):
                labels = list(model.classes_)
                probability = float(
                    model.predict_proba(vector)[0][labels.index(prediction)]
                )
            return MLPredictionResult(
                "available",
                prediction,
                probability,
                probability,
                state.get("modelName"),
                state.get("modelVersion"),
                features=features,
                message="Prototype pressure condition only; not a diagnosis or verified medical outcome",
            )
        except Exception as exc:  # noqa: BLE001 - preserve telemetry when an estimator fails
            return MLPredictionResult(
                "error", features=features, message=f"ML inference failed safely: {exc}"
            )

    def clear_history(self, device_id=None):
        self.stream.clear(device_id)
