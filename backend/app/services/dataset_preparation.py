"""Offline Phase 3 CSV quality screening; does not read/write SQLite or train ML."""

import csv
import hashlib
import json
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from backend.app.schemas.collection import SessionCreate, V2TelemetryPacket
from backend.app.schemas.datasets import PreparedSessionRecord

POLICY = "phase4.strict.v1"
COMMON = (
    "session_id",
    "device_id",
    "source",
    "condition",
    "session_started_at",
    "session_ended_at",
    "acquisition_hz",
    "telemetry_hz",
    "sensor_configuration_json",
    "session_notes",
    "boot_id",
    "missing_sequence_ranges_json",
    "schema_version",
)
REQUIRED = {
    *COMMON,
    "record_type",
    "sample_id",
    "timestamp",
    "timestamp_source",
    "acquired_at",
    "received_at",
    "sequence_number",
    "out_of_order",
    "gap_before",
    "usable",
    "quality_reason",
    "quality_updated_at",
    "temperature_celsius",
    "humidity_percent",
    "system_faults_json",
    "wifi_rssi",
    "packet_json",
    *(
        f"p{i}_{field}"
        for i in range(1, 5)
        for field in ("raw", "normalized", "status")
    ),
}


def utc_time(value):
    if (
        not isinstance(value, str)
        or not value.endswith(("Z", "z", "+00:00"))
        or "T" not in value
    ):
        raise ValueError("Expected an explicit UTC timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00").replace("z", "+00:00"))
    if parsed.utcoffset().total_seconds() != 0:
        raise ValueError("Timestamp must be UTC")
    return parsed


def csv_bool(value):
    if value not in ("True", "False"):
        raise ValueError("CSV flags must be True or False")
    return value == "True"


def nullable_number(value, kind=float):
    return None if value == "" else kind(value)


def original_identifier(value):
    # Phase 3 prefixes a spreadsheet-safe apostrophe for allowed '-' identifiers.
    # Keep the CSV cell verbatim in outputs; only compare the underlying identity.
    return value[1:] if value.startswith("'-") else value


def validate_row(row, metadata):
    packet = V2TelemetryPacket.model_validate_json(row["packet_json"])
    if any(row[key] != metadata[key] for key in COMMON):
        raise ValueError("Sample metadata differs from the session metadata row")
    config = json.loads(metadata["sensor_configuration_json"])
    if (
        packet.source != row["source"]
        or packet.deviceId != original_identifier(row["device_id"])
        or packet.bootId != original_identifier(row["boot_id"])
        or packet.adc.model_dump() != config["adc"]
    ):
        raise ValueError("Packet/session provenance mismatch")
    if (
        str(packet.sequenceNumber) != row["sequence_number"]
        or row["timestamp_source"] != packet.timestampSource
    ):
        raise ValueError("Packet sequence/timestamp provenance mismatch")
    acquired = utc_time(row["acquired_at"]) if row["acquired_at"] else None
    received = utc_time(row["received_at"])
    timestamp = utc_time(row["timestamp"])
    if acquired != packet.timestamp or timestamp != (acquired or received):
        raise ValueError("Packet/sample timestamps disagree")
    start, end = utc_time(row["session_started_at"]), utc_time(row["session_ended_at"])
    if not start <= received <= end or (
        acquired is not None and not start <= acquired <= end
    ):
        raise ValueError("Timestamp outside the collection session")
    for index, sensor in enumerate(packet.pressureSensors, 1):
        if (
            nullable_number(row[f"p{index}_raw"], int),
            nullable_number(row[f"p{index}_normalized"]),
            row[f"p{index}_status"],
        ) != (sensor.raw, sensor.normalized, sensor.status):
            raise ValueError("CSV sensor columns differ from validated packet")
    env = packet.temperature
    if (
        nullable_number(row["temperature_celsius"]),
        nullable_number(row["humidity_percent"]),
    ) != (
        env.celsius if env and env.available else None,
        env.humidityPercent if env and env.available else None,
    ):
        raise ValueError("CSV environment differs from validated packet")
    if (
        json.loads(row["system_faults_json"]) != packet.system.faults
        or nullable_number(row["wifi_rssi"], int) != packet.system.wifiRssi
    ):
        raise ValueError("CSV system fields differ from validated packet")
    csv_bool(row["usable"])
    csv_bool(row["out_of_order"])
    if int(row["gap_before"]) < 0:
        raise ValueError("Negative arrival gap")
    if row["quality_updated_at"]:
        utc_time(row["quality_updated_at"])
    return packet


def screen_session_csv(input_path):
    path = Path(input_path)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if len(set(columns)) != len(columns) or not REQUIRED.issubset(columns):
            raise ValueError(
                "Input must contain the complete Phase 3 export schema with unique headers"
            )
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Ragged CSV rows are not accepted")
    metadata_rows = [r for r in rows if r["record_type"] == "session_metadata"]
    if len(metadata_rows) != 1 or any(
        r["record_type"] not in ("sample", "session_metadata") for r in rows
    ):
        raise ValueError(
            "Exactly one session metadata row and sample rows are required"
        )
    metadata = metadata_rows[0]
    if metadata["schema_version"] != "2.0" or not metadata["session_id"]:
        raise ValueError("V2 session identity is required")
    SessionCreate.model_validate(
        {
            "device_id": original_identifier(metadata["device_id"]),
            "condition": metadata["condition"],
            "source": metadata["source"],
            "sampling_rate": {
                "acquisition_hz": float(metadata["acquisition_hz"]),
                "telemetry_hz": float(metadata["telemetry_hz"]),
            },
            "sensor_configuration": json.loads(metadata["sensor_configuration_json"]),
            "notes": "",
        }
    )
    if utc_time(metadata["session_started_at"]) > utc_time(
        metadata["session_ended_at"]
    ):
        raise ValueError("Session end precedes start")
    gaps = json.loads(metadata["missing_sequence_ranges_json"])
    if not isinstance(gaps, list) or any(
        not isinstance(pair, list)
        or len(pair) != 2
        or any(type(v) is not int or v < 0 for v in pair)
        or pair[0] > pair[1]
        for pair in gaps
    ):
        raise ValueError("Invalid recorded missing-sequence ranges")
    samples = [r for r in rows if r["record_type"] == "sample"]
    sequences = Counter(r["sequence_number"] for r in samples)
    identities = Counter(r["sample_id"] for r in samples)
    observed = sorted(
        {int(r["sequence_number"]) for r in samples if r["sequence_number"].isdigit()}
    )
    observed_gaps = any(right > left + 1 for left, right in pairwise(observed))
    results = []
    previous_acquired = None
    for row in sorted(
        samples,
        key=lambda r: (
            int(r["sequence_number"]) if r["sequence_number"].isdigit() else -1
        ),
    ):
        reasons = []
        try:
            packet = validate_row(row, metadata)
            if not row["sample_id"]:
                raise ValueError("Sample ID missing")
            if not csv_bool(row["usable"]):
                reasons.append("marked_unusable")
            if row["quality_reason"] or row["quality_updated_at"]:
                reasons.append("quality_annotation_present")
            if csv_bool(row["out_of_order"]):
                reasons.append("out_of_order_arrival")
            if int(row["gap_before"]) > 0:
                reasons.append("gap_at_arrival")
            if packet.system.faults:
                reasons.append("system_faults_present")
            if packet.system.deviceState in ("booting", "fault", "offline"):
                reasons.append("device_not_monitoring")
            if packet.system.connectionStatus != "connected":
                reasons.append("connection_degraded")
            if any(s.status == "fault" for s in packet.pressureSensors):
                reasons.append("sensor_fault_or_unavailable")
            if packet.timestamp is None:
                reasons.append("acquisition_time_unavailable")
            elif (
                previous_acquired is not None and packet.timestamp <= previous_acquired
            ):
                reasons.append("non_increasing_acquisition_time")
            if packet.timestamp is not None:
                previous_acquired = packet.timestamp
        except (ValueError, TypeError, KeyError) as exc:
            reasons.append("invalid_schema_or_provenance: " + str(exc))
        if sequences[row["sequence_number"]] > 1 or identities[row["sample_id"]] > 1:
            reasons.append("duplicate_sequence_or_sample_id")
        if gaps or observed_gaps:
            reasons.append("session_has_missing_packets")
        result = PreparedSessionRecord(
            dataset_source="simulation"
            if metadata["source"] == "simulation"
            else "own_hardware_declared",
            quality_policy=POLICY,
            selected_for_ml_preparation=not reasons,
            exclusion_reasons=reasons,
            original_csv_row=row,
        )
        results.append(result)
    return columns, metadata, results


def prepare_session_dataset(input_path, output_directory):
    columns, metadata, records = screen_session_csv(input_path)
    output = Path(output_directory)
    extra = [
        "dataset_source",
        "quality_policy",
        "selected_for_ml_preparation",
        "exclusion_reasons_json",
    ]
    if set(columns).intersection(extra):
        raise ValueError(
            "Preparation fields already exist; supply the original Phase 3 export"
        )
    output.mkdir(parents=True, exist_ok=False)  # Never overwrite an earlier dataset.
    for filename, selected in (("candidates.csv", True), ("excluded.csv", False)):
        with (output / filename).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=[*columns, *extra])
            writer.writeheader()
            for record in records:
                if record.selected_for_ml_preparation == selected:
                    writer.writerow(
                        {
                            **record.original_csv_row,
                            "dataset_source": record.dataset_source,
                            "quality_policy": POLICY,
                            "selected_for_ml_preparation": selected,
                            "exclusion_reasons_json": json.dumps(
                                record.exclusion_reasons
                            ),
                        }
                    )
    manifest = {
        "schema_version": "phase4.session_preparation.v1",
        "purpose": "quality_screened_candidates_not_training_ready",
        "quality_policy": POLICY,
        "input_path": str(Path(input_path).resolve()),
        "input_sha256": hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),
        "session_metadata_original": metadata,
        "sample_count": len(records),
        "candidate_count": sum(r.selected_for_ml_preparation for r in records),
        "excluded_count": sum(not r.selected_for_ml_preparation for r in records),
        "output_sha256": {
            n: hashlib.sha256((output / n).read_bytes()).hexdigest()
            for n in ("candidates.csv", "excluded.csv")
        },
        "feature_extraction_run": False,
        "labels_created": False,
        "split_assigned": False,
        "training_run": False,
        "warning": "Flags are conservatively excluded. Retain original CSV; no windows or physical validity are inferred.",
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
