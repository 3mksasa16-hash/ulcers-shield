"""Versioned dataset preparation; Phase 5 cannot train/publish a serving artifact."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from backend.app.core.config import DATA_DIR
from backend.app.schemas import SimulationRequest
from backend.app.schemas.collection import V2TelemetryPacket
from backend.app.services.dataset_preparation import screen_session_csv
from backend.app.services.ml_features import (
    FEATURE_VERSION,
    FeatureExtractor,
    TelemetryFeatureSample,
    TemporalFeatureStream,
)
from backend.app.services.ml_labels import (
    LABEL_POLICY_VERSION,
    SYNTHETIC_SCENARIOS,
    intended_pressure_label,
)
from backend.app.services.simulation_service import SimulationService

DATASET_PATH = (
    DATA_DIR / "ml" / "simulation_dataset.csv"
)  # Historical path: never rebuilt automatically.
EVALUATION_PATH = (
    DATA_DIR / "models" / "latest_evaluation.json"
)  # Read-only historical report.
DATASET_VERSION = "pressure.dataset.v5.causal-protocol"
LABEL_PROVENANCE_VERSION = LABEL_POLICY_VERSION
RANDOM_STATE = 42


class Phase5TrainingBlocked(RuntimeError):
    pass


def sample_from_packet(
    packet, source, session_id, *, sample_id=None, quality_approved=True
):
    v2 = isinstance(packet, V2TelemetryPacket)
    packet_source = packet.source if v2 else packet.system.mode.lower()
    quality_approved = (
        quality_approved is True
        and packet_source == source
        and packet.system.deviceState.lower() in ("monitoring", "elevated_risk")
        and (not v2 or packet.system.connectionStatus == "connected")
    )
    return TelemetryFeatureSample(
        timestamp=packet.timestamp,
        sensors=packet.pressureSensors if v2 else packet.sensors(),
        temperature=packet.temperature if v2 else packet.environment_packet(),
        device_id=packet.deviceId,
        session_id=session_id,
        source=source,
        sequence_number=packet.sequenceNumber,
        sample_id=sample_id
        or json.dumps(
            [source, packet.deviceId, session_id, packet.sequenceNumber],
            separators=(",", ":"),
        ),
        quality_approved=quality_approved,
        faults=tuple(packet.system.faults),
    )


class MLDatasetBuilder:
    def __init__(self):
        self.extractor = FeatureExtractor()
        self.simulation = SimulationService()

    def build_simulation_dataset(
        self, output_path=None, samples_per_scenario=30, scenario_instances=6
    ):
        if output_path is None:
            raise Phase5TrainingBlocked(
                "Choose a new explicit dataset path; historical datasets are never overwritten"
            )
        output_path = Path(output_path)
        if output_path.exists() or output_path.with_suffix(".manifest.json").exists():
            raise FileExistsError("Dataset or manifest already exists")
        if scenario_instances < 1 or not 1 <= samples_per_scenario <= 500:
            raise ValueError(
                "Positive independent simulation runs and 1..500 observations required"
            )
        rows = []
        for scenario_index, definition in enumerate(SYNTHETIC_SCENARIOS):
            for instance in range(scenario_instances):
                seed = RANDOM_STATE + scenario_index * 1000 + instance
                device_id = "SIM-ML-PHASE5"
                session_id = f"protocol-{definition.name}-seed-{seed}"
                stream = TemporalFeatureStream()
                request = SimulationRequest(
                    device_id=device_id,
                    samples=samples_per_scenario,
                    scenario=definition.name,
                )
                packets = self.simulation.generate_packets(
                    request,
                    seed=seed,
                    start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
                )
                for index, packet in enumerate(packets):
                    sample = sample_from_packet(packet, "simulation", session_id)
                    features, disposition = stream.push(sample)
                    faults = list(packet.system.faults)
                    if (
                        any(sensor.status == "fault" for sensor in packet.sensors())
                        and "sensor_fault" not in faults
                    ):
                        faults.append("sensor_fault")
                    label = intended_pressure_label(
                        definition.name, index, request.samples, faults=faults
                    )
                    approved = features is not None and label is not None and not faults
                    rows.append(
                        {
                            **(features or {}),
                            "dataset_version": DATASET_VERSION,
                            "feature_version": FEATURE_VERSION,
                            "label_policy_version": LABEL_POLICY_VERSION,
                            "device_id": device_id,
                            "session_id": session_id,
                            "source": "simulation",
                            "sample_id": sample.sample_id,
                            "sequence_number": index,
                            "timestamp": packet.timestamp.isoformat(),
                            "scenario": definition.name,
                            "planned_sample_index": index,
                            "planned_sample_count": request.samples,
                            "source_provenance": f"controlled-simulation-seed:{seed}",
                            "label_source": "controlled_simulation_protocol",
                            "annotation_protocol_id": LABEL_POLICY_VERSION,
                            "target_label": label,
                            "quality_approved": approved,
                            "faults_json": json.dumps(faults),
                            "quality_flags_json": json.dumps(
                                []
                                if approved
                                else [disposition, "fault_or_unlabelled_protocol"]
                            ),
                            "window_sample_ids_json": json.dumps(
                                features["window_sample_ids"]
                                if features
                                else [sample.sample_id]
                            ),
                            "participant_id": "",
                            "participant_namespace": "",
                            "packet_json": packet.model_dump_json(),
                        }
                    )
        return self._write_new_dataset(
            output_path,
            rows,
            {
                "source": "simulation",
                "seed": RANDOM_STATE,
                "label_policy_version": LABEL_POLICY_VERSION,
                "feature_version": FEATURE_VERSION,
                "timestamp_semantics": "Explicit synthetic 10-second protocol schedule, not physical acquisitions",
                "independence_limit": "Separately seeded simulation runs share templates; not independent physical experiments",
            },
        )

    def build_session_dataset(self, input_csv, output_path):
        output_path = Path(output_path)
        if output_path.exists() or output_path.with_suffix(".manifest.json").exists():
            raise FileExistsError("Dataset or manifest already exists")
        _, metadata, records = screen_session_csv(input_csv)
        stream = TemporalFeatureStream()
        rows = []
        for record in records:
            original = record.original_csv_row
            if not record.selected_for_ml_preparation:
                continue  # Original exclusions remain in Phase 4/original export; next sequence gap resets state.
            packet = V2TelemetryPacket.model_validate_json(original["packet_json"])
            sample = sample_from_packet(
                packet,
                metadata["source"],
                metadata["session_id"],
                sample_id=original["sample_id"],
            )
            features, _disposition = stream.push(sample)
            if features is None:
                continue
            rows.append(
                {
                    **features,
                    "dataset_version": DATASET_VERSION,
                    "label_policy_version": LABEL_POLICY_VERSION,
                    "source_provenance": hashlib.sha256(
                        Path(input_csv).read_bytes()
                    ).hexdigest(),
                    "label_source": "unlabelled_collection",
                    "annotation_protocol_id": "",
                    "target_label": None,
                    "quality_approved": True,
                    "faults_json": "[]",
                    "quality_flags_json": "[]",
                    "window_sample_ids_json": json.dumps(features["window_sample_ids"]),
                    "participant_id": "",
                    "participant_namespace": "",
                    "original_csv_row_json": json.dumps(original),
                    "packet_json": original["packet_json"],
                }
            )
        return self._write_new_dataset(
            output_path,
            rows,
            {
                "source": metadata["source"],
                "input_sha256": hashlib.sha256(
                    Path(input_csv).read_bytes()
                ).hexdigest(),
                "session_metadata_original": metadata,
                "feature_version": FEATURE_VERSION,
                "label_policy_version": LABEL_POLICY_VERSION,
                "training_eligible": False,
                "warning": "No pressure label inferred from condition, detector, posture or current features",
            },
        )

    def _write_new_dataset(self, path, rows, metadata):
        path.parent.mkdir(parents=True, exist_ok=True)
        extra = [
            "dataset_version",
            "feature_version",
            "label_policy_version",
            "timestamp",
            "device_id",
            "session_id",
            "source",
            "sample_id",
            "sequence_number",
            "scenario",
            "planned_sample_index",
            "planned_sample_count",
            "source_provenance",
            "label_source",
            "annotation_protocol_id",
            "target_label",
            "quality_approved",
            "faults_json",
            "quality_flags_json",
            "window_sample_ids_json",
            "participant_id",
            "participant_namespace",
            "temporal_reset_reason",
            "packet_json",
            "original_csv_row_json",
        ]
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[*extra, *self.extractor.feature_names],
                extrasaction="ignore",
            )
            writer.writeheader()
            writer.writerows(rows)
        manifest = {
            **metadata,
            "dataset_version": DATASET_VERSION,
            "output_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "row_count": len(rows),
            "labelled_quality_approved_count": sum(
                bool(r["quality_approved"] and r.get("target_label")) for r in rows
            ),
            "features": self.extractor.feature_names,
            "training_run": False,
            "final_test_evaluated": False,
            "serving_artifact_created": False,
        }
        with path.with_suffix(".manifest.json").open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, indent=2)
        return path


class MLTrainingService:
    def train(self, *args, **kwargs):
        raise Phase5TrainingBlocked(
            "Phase 6 final training is pending eligible independently labelled real hardware data; no training/publishing/final test evaluation is enabled"
        )

    def prepare_evaluation(self, dataset_path):
        from backend.app.services.ml_evaluation import EvaluationPlanner

        rows = self._read_dataset(Path(dataset_path))
        return rows, EvaluationPlanner().reserve(rows)

    def select_candidates(self, training_rows, plan, *, factories=None):
        from backend.app.services.ml_evaluation import select_candidates

        return select_candidates(training_rows, plan, factories=factories)

    @staticmethod
    def _read_dataset(dataset_path):
        from backend.app.services.ml_evaluation import validate_rows

        with Path(dataset_path).open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        manifest_path = Path(dataset_path).with_suffix(".manifest.json")
        if not manifest_path.exists():
            raise ValueError("Dataset provenance manifest required")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            manifest.get("dataset_version") != DATASET_VERSION
            or manifest.get("feature_version") != FEATURE_VERSION
            or manifest.get("label_policy_version") != LABEL_POLICY_VERSION
            or manifest.get("output_sha256")
            != hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest()
        ):
            raise ValueError("Dataset manifest version/hash mismatch")
        if not rows or any(r.get("dataset_version") != DATASET_VERSION for r in rows):
            raise ValueError(
                "Historical or unknown dataset version; never automatically rebuilt or relabelled"
            )
        selected = []
        for row in rows:
            if row.get("source") not in ("simulation", "hardware"):
                raise ValueError(
                    "Public pressure-mat/posture data are excluded from the pressure task"
                )
            if row.get("quality_approved") != "True":
                continue
            if not row.get("target_label"):
                continue
            validate_rows([row])
            selected.append(row)
        if not selected:
            raise ValueError(
                "No quality-approved independently labelled observations; evaluation is not feasible"
            )
        return selected
