"""Session CSV/API regression with explicit simulation fixtures and temporary DBs."""

import csv
import json

import numpy as np
import pytest
from fastapi import HTTPException
from test_collection import client_db  # noqa: F401
from test_dataset_preparation_phase4 import fixture_rows, write_csv

from backend.app.api.v1.endpoints.ml import (
    build_simulation_dataset,
    latest_ml_prediction,
    ml_status,
    train_model,
)
from backend.app.models import Device, MLPrediction
from backend.app.schemas.collection import V2TelemetryPacket
from backend.app.services.ml_features import FeatureExtractor
from backend.app.services.ml_inference import MLInferenceService
from backend.app.services.ml_training import MLDatasetBuilder, MLTrainingService


def test_session_features_match_live_v2_and_keep_original_provenance(tmp_path):
    originals = fixture_rows()
    source = write_csv(tmp_path / "full.csv", originals)
    before = source.read_bytes()
    output = MLDatasetBuilder().build_session_dataset(source, tmp_path / "features.csv")
    rows = list(csv.DictReader(output.open()))
    assert len(rows) == 3 and source.read_bytes() == before
    live = MLInferenceService(tmp_path / "missing.joblib")
    for row, original in zip(rows, originals[1:]):
        packet = V2TelemetryPacket.model_validate_json(original["packet_json"])
        result = live.predict(packet, "simulation", session_id=original["session_id"])
        assert np.allclose(
            FeatureExtractor().vector(row),
            FeatureExtractor().vector(result.features),
            equal_nan=True,
        )
        assert (
            row["target_label"] == "" and row["label_source"] == "unlabelled_collection"
        )
        assert json.loads(row["original_csv_row_json"]) == original
    with pytest.raises(ValueError, match="independently labelled"):
        MLTrainingService._read_dataset(output)


def test_exclusion_gap_resets_offline_temporal_state(tmp_path):
    originals = fixture_rows()
    originals[2].update(usable="False", quality_reason="software placement fault")
    source = write_csv(tmp_path / "full.csv", originals)
    output = MLDatasetBuilder().build_session_dataset(source, tmp_path / "features.csv")
    rows = list(csv.DictReader(output.open()))
    assert len(rows) == 2
    assert rows[1]["temporal_reset_reason"] == "sequence_gap"
    assert (
        rows[1]["pressure_duration"] == "0.0" and rows[1]["pressure_change_rate"] == ""
    )


def test_v2_unavailable_connection_is_not_approved_by_live_adapter(tmp_path):
    original = fixture_rows()[1]
    value = json.loads(original["packet_json"])
    value["system"]["connectionStatus"] = "retrying"
    packet = V2TelemetryPacket.model_validate(value)
    result = MLInferenceService(tmp_path / "missing.joblib").predict(
        packet, "simulation", session_id="software-run"
    )
    assert result.features is None
    assert "invalid_or_flagged_sample" in result.message


def test_ml_status_reports_historical_incompatibility_and_no_default_writes():
    state = ml_status()
    assert state["status"] == "incompatible" and state["retrainingRequired"]
    assert state["currentFeatureVersion"] != state["artifactFeatureVersion"]
    assert "historical" in state["evaluationNotice"].lower()
    for endpoint in (build_simulation_dataset, train_model):
        with pytest.raises(HTTPException) as caught:
            endpoint(None)
        assert caught.value.status_code == 409


def test_historical_prediction_stays_stored_but_is_not_served_as_current(client_db):  # noqa: F811
    _, factory = client_db
    with factory() as db:
        device = Device(device_uid="SIM-historical-test", is_simulated=True)
        db.add(device)
        db.flush()
        old = MLPrediction(
            device_id=device.id,
            feature_version="features.v2.temporal",
            status="available",
            predicted_risk_level="EMERGENCY",
            confidence=0.9,
            source="simulation",
        )
        db.add(old)
        db.commit()
        response = latest_ml_prediction(device.device_uid, db)
        assert (
            response["status"] == "unavailable" and response["historicalRecord"] is True
        )
        assert response["riskLevel"] is None and response["confidence"] is None
        db.refresh(old)
        assert old.predicted_risk_level == "EMERGENCY" and old.confidence == 0.9
