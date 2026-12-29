"""Read-only Phase 6 hardware-data gate; never collect, train or publish."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from backend.app.schemas.collection import V2TelemetryPacket
from backend.app.services.dataset_preparation import original_identifier, validate_row
from backend.app.services.ml_evaluation import (
    CV_FOLDS,
    RANDOM_STATE,
    TEST_FRACTION,
    EvaluationPlanner,
    independent_components,
)
from backend.app.services.ml_features import FEATURE_VERSION
from backend.app.services.ml_labels import LABEL_POLICY_VERSION, PRESSURE_CLASSES
from backend.app.services.ml_training import DATASET_VERSION, MLTrainingService


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def class_support(rows):
    """Count sessions and conservative connected groups, never frame counts."""
    components = independent_components(rows)
    return {
        label: {
            "approved_samples": sum(r["target_label"] == label for r in rows),
            "independently_labelled_sessions": len(
                {r["session_id"] for r in rows if r["target_label"] == label}
            ),
            "independent_groups": len(
                {
                    group
                    for row, group in zip(rows, components)
                    if row["target_label"] == label
                }
            ),
            "minimum_additional_independent_groups": max(
                0,
                CV_FOLDS
                + 1
                - len(
                    {
                        group
                        for row, group in zip(rows, components)
                        if row["target_label"] == label
                    }
                ),
            ),
        }
        for label in PRESSURE_CLASSES
    }


def validate_hardware_timing(rows):
    """Verify acquisition identity against original strict v2 packets."""
    seen_sequences = set()
    by_session = {}
    configurations = {}
    for row in rows:
        packet = V2TelemetryPacket.model_validate_json(row.get("packet_json", ""))
        if (
            row["source"] != "hardware"
            or packet.source != "hardware"
            or packet.deviceId != row["device_id"]
            or packet.timestamp is None
            or packet.timestampSource != "device_utc"
            or packet.system.faults
            or packet.system.deviceState not in ("monitoring", "elevated_risk")
            or packet.system.connectionStatus != "connected"
            or any(s.status == "fault" for s in packet.pressureSensors)
        ):
            raise ValueError(
                "Fault-free explicit hardware packet/acquisition identity required"
            )
        timestamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp != packet.timestamp:
            raise ValueError(
                "Dataset timestamp must match timezone-aware device acquisition time"
            )
        sequence = int(row["sequence_number"])
        if (
            str(sequence) != str(row["sequence_number"])
            or sequence != packet.sequenceNumber
        ):
            raise ValueError("Dataset sequence must match original packet")
        original = json.loads(row.get("original_csv_row_json", "{}"))
        if not isinstance(original, dict):
            raise TypeError("Preserved original collection row required")
        validate_row(original, original)
        if (
            original["usable"] != "True"
            or original["out_of_order"] != "False"
            or int(original["gap_before"]) != 0
            or original["quality_reason"]
            or original["quality_updated_at"]
            or json.loads(original["missing_sequence_ranges_json"]) != []
            or original["session_id"] != row["session_id"]
            or original_identifier(original["device_id"]) != row["device_id"]
            or original["sample_id"] != row["sample_id"]
            or json.loads(original["packet_json"]) != json.loads(row["packet_json"])
        ):
            raise ValueError(
                "Original collection quality/arrival/provenance evidence must be approved and match"
            )
        configuration = (
            row["device_id"],
            packet.bootId,
            original["sensor_configuration_json"],
        )
        if configurations.setdefault(row["session_id"], configuration) != configuration:
            raise ValueError(
                "A collection session must retain one device, boot and sensor configuration"
            )
        key = (row["session_id"], sequence)
        if key in seen_sequences:
            raise ValueError("Duplicate sequence within device/session")
        seen_sequences.add(key)
        by_session.setdefault(row["session_id"], []).append((sequence, timestamp))
        for index, sensor in enumerate(packet.pressureSensors, 1):
            if float(row[f"sensor_{index}"]) != sensor.normalized:
                raise ValueError(
                    "Normalized features must match original v2 sensor values"
                )
    for samples in by_session.values():
        ordered = sorted(samples)
        if any(right[1] <= left[1] for left, right in pairwise(ordered)):
            raise ValueError(
                "Acquisition times must increase with sequence within session"
            )


def audit_database(path):
    """URI read-only prevents creating/migrating even a missing database."""
    path = Path(path).resolve()
    result = {"path": str(path), "sha256": sha256(path)}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("PRAGMA query_only=ON")
        tables = {
            r[0]
            for r in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        result["collection_tables_present"] = {
            name: name in tables
            for name in ("collection_sessions", "collection_samples")
        }
        result["session_counts_by_source_condition"] = (
            [
                {"source": r[0], "condition": r[1], "sessions": r[2]}
                for r in connection.execute(
                    "SELECT source, condition, COUNT(*) FROM collection_sessions GROUP BY source, condition"
                )
            ]
            if "collection_sessions" in tables
            else []
        )
        result["stored_collection_samples"] = (
            connection.execute("SELECT COUNT(*) FROM collection_samples").fetchone()[0]
            if "collection_samples" in tables
            else 0
        )
    if sha256(path) != result["sha256"]:
        raise RuntimeError("Database changed during read-only audit")
    return result


def audit_data(data_dir):
    """Inventory all sources; only manifest-validated hardware can support the gate.

    Hardware declaration is not authentication or proof of physical operation.
    A successful software gate still requires human review of the bench evidence.
    No training entry point is enabled by this function.
    """
    data_dir = Path(data_dir).resolve()
    if not data_dir.is_dir():
        raise ValueError(
            "Data directory must exist; missing inventory cannot establish readiness"
        )
    datasets, hardware = [], []
    for path in sorted(data_dir.rglob("*.csv")):
        item = {"path": str(path), "sha256": sha256(path)}
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                columns = reader.fieldnames or []
                if not columns or len(set(columns)) != len(columns):
                    raise ValueError("Unique CSV headers required")
                original = list(reader)
            if any(
                None in row or any(v is None for v in row.values()) for row in original
            ):
                raise ValueError("Ragged CSV records cannot establish readiness")
            item.update(
                row_count=len(original),
                sources=dict(Counter(r.get("source", "unknown") for r in original)),
                session_count=len(
                    {r["session_id"] for r in original if r.get("session_id")}
                ),
            )
            if not original or any(r.get("source") != "hardware" for r in original):
                raise ValueError("Not an exclusively hardware pressure-risk dataset")
            manifest_path = path.with_suffix(".manifest.json")
            if not manifest_path.exists():
                raise ValueError("Dataset provenance manifest required")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise TypeError("Dataset manifest must be a JSON object")
            rows = MLTrainingService._read_dataset(path)
            input_hash = manifest.get("input_sha256", "")
            if (
                manifest.get("source") != "hardware"
                or not isinstance(input_hash, str)
                or len(input_hash) != 64
                or any(c not in "0123456789abcdef" for c in input_hash)
                or any(r["source_provenance"] != input_hash for r in rows)
            ):
                raise ValueError(
                    "Hardware candidates require preserved original export hash/source provenance"
                )
            validate_hardware_timing(rows)
            item.update(
                eligible_hardware_rows=len(rows), status="validated_hardware_candidate"
            )
            hardware.extend(rows)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            item.update(eligible_hardware_rows=0, status="excluded", reason=str(exc))
        manifest = path.with_suffix(".manifest.json")
        item["current_dataset_manifest_present"] = manifest.exists()
        if manifest.exists():
            item["manifest_sha256"] = sha256(manifest)
        if sha256(path) != item["sha256"]:
            raise RuntimeError("Dataset changed during read-only audit")
        datasets.append(item)

    # Validate combined IDs/provenance too: multiple exports cannot inflate support.
    errors = []
    if hardware:
        try:
            from backend.app.services.ml_evaluation import validate_rows

            validate_rows(hardware)
            validate_hardware_timing(hardware)
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(str(exc))
            hardware = []
    support = class_support(hardware)
    plan = None
    if not hardware:
        errors.append(
            "No quality-approved independently labelled hardware observations"
        )
    elif any(v["minimum_additional_independent_groups"] for v in support.values()):
        errors.append("Each class needs at least four independent groups")
    else:
        try:
            plan = EvaluationPlanner().reserve(hardware)
        except ValueError as exc:
            errors.append(str(exc))

    public = []
    for path in sorted(data_dir.rglob("*.jsonl")):
        item = {"path": str(path), "sha256": sha256(path), "eligible_hardware_rows": 0}
        try:
            records = [
                json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line
            ]
            if any(not isinstance(r, dict) for r in records):
                raise ValueError("JSONL records must be objects")
            item.update(
                row_count=len(records),
                sources=dict(Counter(r.get("source", "unknown") for r in records)),
                selected_for_ml_preparation_count=sum(
                    r.get("selected_for_ml_preparation") is True for r in records
                ),
                reason="JSONL/public derivations are not manifest-validated hardware feature datasets",
            )
        except (ValueError, TypeError, OSError) as exc:
            item.update(status="excluded", reason=str(exc))
        public.append(item)
    databases = [audit_database(path) for path in sorted(data_dir.rglob("*.db"))]
    from backend.app.services.ml_inference import inspect_artifact

    model_path = data_dir / "models" / "latest_model.joblib"
    model_status, _ = inspect_artifact(model_path)
    return {
        "report_version": "phase6.readiness.v1",
        "decision": "not_ready"
        if errors
        else "software_gate_passed_requires_bench_evidence_review",
        "phase6_final_training_status": "pending",
        "training_run": False,
        "final_test_evaluated": False,
        "serving_artifact_created": False,
        "feature_version": FEATURE_VERSION,
        "label_policy_version": LABEL_POLICY_VERSION,
        "dataset_version": DATASET_VERSION,
        "split_policy": {
            "seed": RANDOM_STATE,
            "cv_folds": CV_FOLDS,
            "test_group_fraction": TEST_FRACTION,
            "minimum_support_groups_per_class": CV_FOLDS + 1,
            "counts_are_necessary_not_sufficient": True,
        },
        "class_support": support,
        "reasons": errors,
        "eligible_hardware_sample_count": len(hardware),
        "eligible_device_ids": sorted({r["device_id"] for r in hardware}),
        "eligible_session_ids": sorted({r["session_id"] for r in hardware}),
        "eligible_timestamp_range": [
            min(r["timestamp"] for r in hardware),
            max(r["timestamp"] for r in hardware),
        ]
        if hardware
        else None,
        "prospective_plan_feasible": plan is not None,
        "split_frozen": False,
        "model_status": model_status,
        "historical_model_sha256": sha256(model_path) if model_path.exists() else None,
        "datasets": datasets,
        "public_derivations": public,
        "databases": databases,
        "provenance_manifests": [
            {"path": str(p), "sha256": sha256(p)}
            for p in sorted(data_dir.rglob("*manifest.json"))
        ],
        "physical_verification": "Hardware source declarations alone do not verify Pico W sensing, calibration or wireless operation",
    }
