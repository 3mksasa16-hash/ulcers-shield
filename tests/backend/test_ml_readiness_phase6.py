"""Read-only readiness checks; identity fixtures are never physical measurements."""

import csv
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.app.api.v1.endpoints.ml import ml_status, train_model
from backend.app.schemas import SimulationRequest
from backend.app.services import ml_readiness
from backend.app.services.ml_features import FEATURE_VERSION
from backend.app.services.ml_inference import MLInferenceService
from backend.app.services.ml_labels import LABEL_POLICY_VERSION, PRESSURE_CLASSES
from backend.app.services.ml_readiness import audit_data, audit_database, class_support
from backend.app.services.ml_training import (
    DATASET_VERSION,
    MLTrainingService,
    Phase5TrainingBlocked,
)
from backend.app.services.simulation_service import SimulationService
from scripts.data.check_training_readiness import write_readiness

IDENTITY_SOURCE_HASH = "a" * 64


def identity_row(index=0, label="LOW", session=None):
    """Only software identities; no sensor values or physical claim."""
    return {
        "source": "hardware",
        "source_provenance": IDENTITY_SOURCE_HASH,
        "sample_id": f"IDENTITY-ONLY-{index}",
        "device_id": "IDENTITY-ONLY-DEVICE",
        "session_id": session or f"IDENTITY-ONLY-SESSION-{index}",
        "target_label": label,
        "window_sample_ids_json": json.dumps([f"IDENTITY-ONLY-{index}"]),
        "participant_id": "",
        "participant_namespace": "",
    }


def write_csv(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_identity_manifest(path, **changes):
    manifest = {
        "dataset_version": DATASET_VERSION,
        "feature_version": FEATURE_VERSION,
        "label_policy_version": LABEL_POLICY_VERSION,
        "output_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": "hardware",
        "input_sha256": IDENTITY_SOURCE_HASH,
        **changes,
    }
    path.with_suffix(".manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_empty_data_reports_zero_hardware_and_four_group_deficit_per_class(tmp_path):
    report = audit_data(tmp_path)
    assert report["decision"] == "not_ready"
    assert report["phase6_final_training_status"] == "pending"
    assert report["eligible_hardware_sample_count"] == 0
    assert report["eligible_device_ids"] == report["eligible_session_ids"] == []
    assert report["eligible_timestamp_range"] is None
    assert not report["training_run"] and not report["final_test_evaluated"]
    assert not report["serving_artifact_created"] and not report["split_frozen"]
    assert not report["prospective_plan_feasible"]
    assert report["split_policy"] == {
        "seed": 42,
        "cv_folds": 3,
        "test_group_fraction": 0.25,
        "minimum_support_groups_per_class": 4,
        "counts_are_necessary_not_sufficient": True,
    }
    for label in PRESSURE_CLASSES:
        assert report["class_support"][label] == {
            "approved_samples": 0,
            "independently_labelled_sessions": 0,
            "independent_groups": 0,
            "minimum_additional_independent_groups": 4,
        }


@pytest.mark.parametrize("source", ["simulation", "public_pressure_mat", "unknown"])
def test_nonhardware_pressure_labels_never_increase_readiness(tmp_path, source):
    rows = [{"source": source, "session_id": "SOFTWARE-ONLY", "target_label": label}
            for label in PRESSURE_CLASSES]
    write_csv(tmp_path / "excluded.csv", rows)
    report = audit_data(tmp_path)
    assert report["datasets"][0]["sources"] == {source: 4}
    assert report["datasets"][0]["eligible_hardware_rows"] == 0
    assert report["eligible_hardware_sample_count"] == 0
    assert all(v["independent_groups"] == 0 for v in report["class_support"].values())


def test_excluded_public_posture_frames_stay_public_and_unselected(tmp_path):
    records = [{
        "source": "public_pressure_mat", "participant_id": "PUBLIC-SOFTWARE-ID",
        "posture_label": "Supine", "selected_for_ml_preparation": False,
        "quality_flags": ["orientation_unresolved", "units_unresolved"],
    } for _ in range(82)]
    path = tmp_path / "public-identity-only.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    before = path.read_bytes()
    report = audit_data(tmp_path)
    assert report["public_derivations"][0]["row_count"] == 82
    assert report["public_derivations"][0]["selected_for_ml_preparation_count"] == 0
    assert report["public_derivations"][0]["sources"] == {"public_pressure_mat": 82}
    assert report["eligible_hardware_sample_count"] == 0 and path.read_bytes() == before


@pytest.mark.parametrize("link", ["session", "participant", "window"])
def test_class_support_conservatively_joins_related_identity_groups(link):
    rows = [identity_row(0), identity_row(1)]
    if link == "session":
        rows[1]["session_id"] = rows[0]["session_id"]
    elif link == "participant":
        for row in rows:
            row.update(participant_id="IDENTITY-PERSON", participant_namespace="software-cohort")
    else:
        rows[1]["window_sample_ids_json"] = json.dumps([
            rows[1]["sample_id"], rows[0]["sample_id"],
        ])
    result = class_support(rows)["LOW"]
    assert result["approved_samples"] == 2
    assert result["independently_labelled_sessions"] == (1 if link == "session" else 2)
    assert result["independent_groups"] == 1
    assert result["minimum_additional_independent_groups"] == 3


def test_mixed_condition_group_support_is_not_summed_as_distinct_sessions():
    rows = [identity_row(i, label, session="ONE-IDENTITY-PROTOCOL")
            for i, label in enumerate(PRESSURE_CLASSES)]
    report = class_support(rows)
    assert all(r["independent_groups"] == 1 for r in report.values())
    assert all(r["minimum_additional_independent_groups"] == 3 for r in report.values())
    assert len({r["session_id"] for r in rows}) == 1


@pytest.mark.parametrize("manifest_change", [
    {"output_sha256": "wrong"}, {"feature_version": "historical"},
    {"label_policy_version": "RiskEngine-history"}, {"dataset_version": "old"},
])
def test_manifest_hash_or_version_failure_prevents_hardware_support(tmp_path, manifest_change):
    row = {**identity_row(), "dataset_version": DATASET_VERSION}
    path = write_csv(tmp_path / "identity-only.csv", [row])
    write_identity_manifest(path, **manifest_change)
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert report["datasets"][0]["status"] == "excluded"
    assert "manifest version/hash mismatch" in report["datasets"][0]["reason"]


def test_hardware_declaration_without_manifest_is_not_evidence(tmp_path):
    write_csv(tmp_path / "declaration-only.csv", [identity_row()])
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert not report["datasets"][0]["current_dataset_manifest_present"]
    assert "provenance manifest required" in report["datasets"][0]["reason"]


def test_reviewed_hardware_metadata_without_original_packet_is_not_evidence(tmp_path, monkeypatch):
    row = identity_row()
    path = write_csv(tmp_path / "identity-only.csv", [row])
    write_identity_manifest(path)
    monkeypatch.setattr(MLTrainingService, "_read_dataset", staticmethod(lambda _: [row]))
    calls = []
    original_parser = ml_readiness.V2TelemetryPacket.model_validate_json

    def parser(value):
        calls.append(value)
        return original_parser(value)

    monkeypatch.setattr(ml_readiness.V2TelemetryPacket, "model_validate_json", parser)
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert report["datasets"][0]["status"] == "excluded"
    assert "Invalid JSON" in report["datasets"][0]["reason"]
    assert calls == [""]


@pytest.mark.parametrize("case", ["naive_time", "different_time", "missing_time", "sequence", "device", "fault", "source"])
def test_invalid_hardware_acquisition_identity_never_supports_readiness(tmp_path, monkeypatch, case):
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    row = {**identity_row(), "timestamp": timestamp.isoformat(), "sequence_number": "0"}
    # Parser stub supplies identities only. No pressure values are invented or exported.
    packet = SimpleNamespace(
        source="hardware", deviceId=row["device_id"], timestamp=timestamp,
        timestampSource="device_utc", sequenceNumber=0, pressureSensors=[],
        system=SimpleNamespace(faults=[], deviceState="monitoring", connectionStatus="connected"),
    )
    if case == "naive_time":
        row["timestamp"] = "2026-01-01T00:00:00"
    elif case == "different_time":
        row["timestamp"] = "2026-01-01T00:00:01+00:00"
    elif case == "missing_time":
        packet.timestamp = None
    elif case == "sequence":
        packet.sequenceNumber = 1
    elif case == "device":
        packet.deviceId = "OTHER-IDENTITY"
    elif case == "fault":
        packet.system.faults = ["sensor_fault"]
    else:
        packet.source = "simulation"
    path = write_csv(tmp_path / "identity-only.csv", [row])
    write_identity_manifest(path)
    monkeypatch.setattr(MLTrainingService, "_read_dataset", staticmethod(lambda _: [row]))
    calls = []

    def parser(value):
        calls.append(value)
        return packet

    monkeypatch.setattr(ml_readiness.V2TelemetryPacket, "model_validate_json", parser)
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert report["datasets"][0]["status"] == "excluded"
    expected = (
        "Dataset timestamp must match timezone-aware device acquisition time"
        if case in ("naive_time", "different_time") else
        "Dataset sequence must match original packet" if case == "sequence" else
        "Fault-free explicit hardware packet/acquisition identity required"
    )
    assert report["datasets"][0]["reason"] == expected
    assert calls == [""]


def test_missing_data_directory_cannot_establish_readiness_or_be_created(tmp_path):
    missing = tmp_path / "missing-data"
    with pytest.raises(ValueError, match="Data directory must exist"):
        audit_data(missing)
    assert not missing.exists()


@pytest.mark.parametrize("manifest_content,reason", [
    ("[", "Expecting value"), ("[]", "Dataset manifest must be a JSON object"),
    ("null", "Dataset manifest must be a JSON object"),
])
def test_malformed_or_nonobject_manifest_fails_closed(tmp_path, manifest_content, reason):
    path = write_csv(tmp_path / "identity-only.csv", [identity_row()])
    path.with_suffix(".manifest.json").write_text(manifest_content, encoding="utf-8")
    report = audit_data(tmp_path)
    assert report["decision"] == "not_ready"
    assert report["eligible_hardware_sample_count"] == 0
    assert report["datasets"][0]["status"] == "excluded"
    assert reason in report["datasets"][0]["reason"]


@pytest.mark.parametrize("csv_content", [
    "source,session_id\nhardware\n", "source,session_id\nhardware,IDENTITY-ONLY,extra\n",
])
def test_ragged_csv_records_fail_closed(tmp_path, csv_content):
    (tmp_path / "ragged.csv").write_text(csv_content, encoding="utf-8")
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert report["datasets"][0]["reason"] == "Ragged CSV records cannot establish readiness"


@pytest.mark.parametrize("jsonl_content,reason", [
    ("{", "Expecting property name"), ("[]\n", "JSONL records must be objects"),
    ("null\n", "JSONL records must be objects"),
])
def test_malformed_public_jsonl_is_recorded_as_excluded(tmp_path, jsonl_content, reason):
    (tmp_path / "malformed.jsonl").write_text(jsonl_content, encoding="utf-8")
    report = audit_data(tmp_path)
    assert report["decision"] == "not_ready"
    assert report["eligible_hardware_sample_count"] == 0
    assert report["public_derivations"][0]["eligible_hardware_rows"] == 0
    assert report["public_derivations"][0]["status"] == "excluded"
    assert reason in report["public_derivations"][0]["reason"]


def test_combined_candidate_timing_is_rechecked_and_duplicate_blocks_support(tmp_path, monkeypatch):
    rows = [identity_row(0), identity_row(1)]
    path = write_csv(tmp_path / "abstract-identities.csv", rows)
    write_identity_manifest(path)
    monkeypatch.setattr(MLTrainingService, "_read_dataset", staticmethod(lambda _: rows))
    # Abstract spies test orchestration, without constructing any pressure measurements.
    from backend.app.services import ml_evaluation

    monkeypatch.setattr(ml_evaluation, "validate_rows", lambda _: None)
    calls = []

    def timing(records):
        calls.append([r["sample_id"] for r in records])
        if len(calls) == 2:
            raise ValueError("Duplicate sequence within device/session")

    monkeypatch.setattr(ml_readiness, "validate_hardware_timing", timing)
    report = audit_data(tmp_path)
    assert calls == [[r["sample_id"] for r in rows]] * 2
    assert report["decision"] == "not_ready" and report["eligible_hardware_sample_count"] == 0
    assert "Duplicate sequence within device/session" in report["reasons"]
    assert all(v["independent_groups"] == 0 for v in report["class_support"].values())


def test_sufficient_abstract_class_counts_do_not_override_fixed_plan_failure(tmp_path, monkeypatch):
    from backend.app.services import ml_evaluation

    rows = [identity_row(i * 4 + j, label) for i, label in enumerate(PRESSURE_CLASSES)
            for j in range(4)]
    for row in rows:
        row["timestamp"] = "2026-01-01T00:00:00+00:00"
    path = write_csv(tmp_path / "abstract-identities.csv", rows)
    write_identity_manifest(path)
    monkeypatch.setattr(MLTrainingService, "_read_dataset", staticmethod(lambda _: rows))
    monkeypatch.setattr(ml_readiness, "validate_hardware_timing", lambda _: None)
    monkeypatch.setattr(ml_evaluation, "validate_rows", lambda _: None)
    calls = []

    def fixed_plan(self, records):
        calls.append(records)
        raise ml_evaluation.EvaluationNotFeasible("Fixed holdout lacks fair class coverage")

    monkeypatch.setattr(ml_readiness.EvaluationPlanner, "reserve", fixed_plan)
    report = audit_data(tmp_path)
    assert len(calls) == 1
    assert report["decision"] == "not_ready" and not report["prospective_plan_feasible"]
    assert report["phase6_final_training_status"] == "pending" and not report["split_frozen"]
    assert all(v["independent_groups"] == 4 for v in report["class_support"].values())
    assert all(v["minimum_additional_independent_groups"] == 0 for v in report["class_support"].values())
    assert report["reasons"] == ["Fixed holdout lacks fair class coverage"]


def test_readonly_database_inventory_preserves_existing_rows_and_bytes(tmp_path):
    path = tmp_path / "existing.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE collection_sessions (source TEXT, condition TEXT)")
        connection.execute("CREATE TABLE collection_samples (note TEXT)")
        connection.executemany("INSERT INTO collection_sessions VALUES (?, ?)", [
            ("simulation", "normal"), ("simulation", "normal"), ("simulation", "recovery"),
        ])
        connection.execute("INSERT INTO collection_samples VALUES ('retain original quality note')")
    before = path.read_bytes()
    result = audit_database(path)
    assert result["stored_collection_samples"] == 1
    assert sum(r["sessions"] for r in result["session_counts_by_source_condition"]) == 3
    report = audit_data(tmp_path)
    assert report["eligible_hardware_sample_count"] == 0
    assert path.read_bytes() == before
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT note FROM collection_samples").fetchone() == (
            "retain original quality note",
        )


def test_missing_database_is_not_created_by_audit(tmp_path):
    path = tmp_path / "must-not-be-created.db"
    with pytest.raises(FileNotFoundError):
        audit_database(path)
    assert not path.exists()


def test_audit_and_new_report_are_deterministic_and_never_train_or_select(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Readiness must not invoke training or model selection")
    monkeypatch.setattr(MLTrainingService, "train", forbidden)
    monkeypatch.setattr(MLTrainingService, "select_candidates", forbidden)
    monkeypatch.setattr(ml_readiness.EvaluationPlanner, "reserve", forbidden)
    data_dir = tmp_path / "existing-data"
    data_dir.mkdir()
    source = write_csv(data_dir / "simulation.csv", [{"source": "simulation", "target_label": "LOW"}])
    before = source.read_bytes()
    a, b = audit_data(data_dir), audit_data(data_dir)
    assert a == b
    output = tmp_path / "new-readiness.json"
    assert write_readiness(data_dir, output) == a
    assert json.loads(output.read_text(encoding="utf-8")) == a
    with pytest.raises(FileExistsError):
        write_readiness(data_dir, output)
    assert source.read_bytes() == before
    assert list(data_dir.iterdir()) == [source]
    assert not list(tmp_path.rglob("*.joblib"))


def test_pending_training_and_historical_inference_fail_closed(tmp_path):
    status = ml_status()
    assert status["status"] == "incompatible" and status["retrainingRequired"]
    assert "pending" in status["artifactStatus"].lower()
    assert "pending eligible" in status["evaluationNotice"].lower()
    with pytest.raises(HTTPException) as error:
        train_model(None)
    assert error.value.status_code == 409
    assert "pending eligible" in error.value.detail.lower()
    with pytest.raises(Phase5TrainingBlocked, match="pending eligible"):
        MLTrainingService().train(output_path=tmp_path / "not-created.joblib")
    packet = SimulationService().generate_packets(SimulationRequest(samples=1), seed=42)[0]
    prediction = MLInferenceService().predict(packet, "simulation", session_id="SOFTWARE-FALLBACK")
    assert prediction.status == "unavailable"
    assert prediction.predicted_risk_level is prediction.confidence is None
    assert "pending eligible" in prediction.message.lower()
    assert not (tmp_path / "not-created.joblib").exists()
