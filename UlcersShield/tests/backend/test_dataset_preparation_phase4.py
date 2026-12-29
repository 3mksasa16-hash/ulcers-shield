"""All numeric telemetry fixtures here are explicitly simulation, never hardware."""

import csv
import hashlib
import io
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError
from test_collection import (  # noqa: F401 (shared temporary-DB fixture)
    client_db,
    packet,
    start,
)

from backend.app.schemas.datasets import PreparedSessionRecord, PublicRegionRecord
from backend.app.services.dataset_preparation import (
    REQUIRED,
    prepare_session_dataset,
    screen_session_csv,
)

ROOT = Path(__file__).resolve().parents[2]


def test_documented_json_schemas_match_record_contracts():
    from jsonschema import Draft202012Validator

    for name, model in (
        ("phase4_session_preparation", PreparedSessionRecord),
        ("phase4_public_regions", PublicRegionRecord),
    ):
        schema = json.loads(
            (ROOT / "docs/contracts" / (name + ".schema.json")).read_text()
        )
        Draft202012Validator.check_schema(schema)
        assert schema == model.model_json_schema()


def update_packet(row, change):
    value = json.loads(row["packet_json"])
    change(value)
    row["packet_json"] = json.dumps(value)
    row["source"] = value["source"]
    row["timestamp_source"] = value["timestampSource"]
    row["acquired_at"] = value["timestamp"] or ""
    row["timestamp"] = value["timestamp"] or row["received_at"]
    row["sequence_number"] = str(value["sequenceNumber"])
    row["system_faults_json"] = json.dumps(value["system"]["faults"])
    for index, sensor in enumerate(value["pressureSensors"], 1):
        row[f"p{index}_raw"] = "" if sensor["raw"] is None else str(sensor["raw"])
        row[f"p{index}_normalized"] = (
            "" if sensor["normalized"] is None else str(sensor["normalized"])
        )
        row[f"p{index}_status"] = sensor["status"]


def fixture_rows():
    value = json.loads(
        (ROOT / "docs/contracts/pico_w_telemetry.example.json").read_text()
    )
    config = {
        "adc": value["adc"],
        "sensors": [
            {"sensorId": s["sensorId"], "zone": s["zone"]}
            for s in value["pressureSensors"]
        ],
        "normalization_id": "simulation-fixture-only",
        "normalization_description": "Invented software pairs, not physical calibration",
    }
    metadata = dict.fromkeys(sorted(REQUIRED), "")
    metadata.update(
        record_type="session_metadata",
        session_id="simulation-session-fixture",
        device_id=value["deviceId"],
        source="simulation",
        condition="normal",
        session_started_at="2026-10-06T12:00:00Z",
        session_ended_at="2026-10-06T12:05:00Z",
        acquisition_hz="2.0",
        telemetry_hz="0.2",
        sensor_configuration_json=json.dumps(config),
        session_notes="Software only, comma\nand newline",
        boot_id=value["bootId"],
        missing_sequence_ranges_json="[]",
        schema_version="2.0",
    )
    rows = [metadata]
    for sequence in range(3):
        row = {
            **metadata,
            "record_type": "sample",
            "sample_id": f"simulation-sample-{sequence}",
            "received_at": f"2026-10-06T12:00:{sequence + 10:02d}Z",
            "out_of_order": "False",
            "gap_before": "0",
            "usable": "True",
            "packet_json": json.dumps(value),
        }

        def change(v, sequence=sequence):
            v.update(
                sequenceNumber=sequence,
                timestamp=f"2026-10-06T12:00:{sequence + 5:02d}Z",
                timestampSource="device_utc",
            )
            v["system"]["faults"] = []

        update_packet(row, change)
        rows.append(row)
    return rows


def write_csv(path, rows, columns=None):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_candidates_preserve_all_columns_and_original_bytes(tmp_path):
    rows = fixture_rows()
    rows[2].update(
        usable="False",
        quality_reason="placement error",
        quality_updated_at="2026-10-06T12:04:00Z",
    )
    source = write_csv(tmp_path / "simulation.csv", rows)
    original = source.read_bytes()
    manifest = prepare_session_dataset(source, tmp_path / "prepared")
    assert manifest["candidate_count"] == 2 and manifest["excluded_count"] == 1
    assert manifest["input_sha256"] == hashlib.sha256(original).hexdigest()
    assert source.read_bytes() == original
    with (tmp_path / "prepared/candidates.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        candidates = list(csv.DictReader(stream))
    with (tmp_path / "prepared/excluded.csv").open(
        newline="", encoding="utf-8"
    ) as stream:
        excluded = list(csv.DictReader(stream))
    assert all(candidates[0][key] == rows[1][key] for key in rows[1])
    assert excluded[0]["quality_reason"] == "placement error"
    assert candidates[0]["dataset_source"] == "simulation"
    assert manifest["session_metadata_original"] == rows[0]
    assert not any(
        manifest[key]
        for key in (
            "feature_extraction_run",
            "labels_created",
            "split_assigned",
            "training_run",
        )
    )
    with pytest.raises(FileExistsError):
        prepare_session_dataset(source, tmp_path / "prepared")


@pytest.mark.parametrize(
    "key,value,reason",
    [
        ("usable", "False", "marked_unusable"),
        ("quality_reason", "previously flagged", "quality_annotation_present"),
        ("quality_updated_at", "2026-10-06T12:04:00Z", "quality_annotation_present"),
        ("out_of_order", "True", "out_of_order_arrival"),
        ("gap_before", "1", "gap_at_arrival"),
        ("sequence_number", "+0", "invalid_schema_or_provenance"),
        ("p1_raw", "99999", "invalid_schema_or_provenance"),
        ("device_id", "tampered-device", "invalid_schema_or_provenance"),
        ("source", "hardware", "invalid_schema_or_provenance"),
        ("sample_id", "", "invalid_schema_or_provenance"),
        ("out_of_order", "maybe", "invalid_schema_or_provenance"),
        ("gap_before", "-1", "invalid_schema_or_provenance"),
    ],
)
def test_flagged_or_invalid_rows_are_quarantined(tmp_path, key, value, reason):
    rows = fixture_rows()
    rows[1][key] = value
    _, _, records = screen_session_csv(write_csv(tmp_path / "fixture.csv", rows))
    target = next(
        record
        for record in records
        if record.original_csv_row["received_at"] == rows[1]["received_at"]
    )
    assert not target.selected_for_ml_preparation
    assert any(reason in r for r in target.exclusion_reasons)


@pytest.mark.parametrize(
    "case",
    [
        "clock",
        "fault",
        "device",
        "connection",
        "time_reversed",
        "outside",
        "raw_range",
        "incomplete",
    ],
)
def test_packet_schema_and_temporal_quality(tmp_path, case):
    rows = fixture_rows()

    def change(v):
        if case == "clock":
            v.update(timestamp=None, timestampSource="backend_receipt")
            v["system"]["faults"] = ["clock_unsynced"]
        elif case == "fault":
            v["pressureSensors"][0].update(raw=None, normalized=None, status="fault")
            v["system"].update(deviceState="fault", faults=["sensor_fault"])
        elif case == "device":
            v["system"]["deviceState"] = "booting"
        elif case == "connection":
            v["system"]["connectionStatus"] = "retrying"
        elif case == "time_reversed":
            v["timestamp"] = "2026-10-06T12:00:05Z"
        elif case == "outside":
            v["timestamp"] = "2026-10-06T11:59:59Z"
        elif case == "raw_range":
            v["pressureSensors"][0]["raw"] = 40000
        elif case == "incomplete":
            v["pressureSensors"].pop()

    update_packet(rows[2], change)
    _, _, records = screen_session_csv(write_csv(tmp_path / "fixture.csv", rows))
    assert not records[1].selected_for_ml_preparation
    if case == "clock":
        assert "acquisition_time_unavailable" in records[1].exclusion_reasons
    if case == "fault":
        assert "sensor_fault_or_unavailable" in records[1].exclusion_reasons
    if case == "time_reversed":
        assert "non_increasing_acquisition_time" in records[1].exclusion_reasons


def test_duplicates_and_missing_packets_remain_recoverable(tmp_path):
    rows = fixture_rows()
    rows.append(deepcopy(rows[2]))
    _, _, records = screen_session_csv(write_csv(tmp_path / "duplicates.csv", rows))
    assert (
        sum("duplicate_sequence_or_sample_id" in r.exclusion_reasons for r in records)
        == 2
    )
    rows = fixture_rows()
    rows.pop(2)
    _, _, records = screen_session_csv(write_csv(tmp_path / "missing.csv", rows))
    assert all("session_has_missing_packets" in r.exclusion_reasons for r in records)
    rows = fixture_rows()
    for row in rows:
        row["missing_sequence_ranges_json"] = "[[4,5]]"
    _, _, records = screen_session_csv(write_csv(tmp_path / "recorded-gaps.csv", rows))
    assert all(not r.selected_for_ml_preparation for r in records)


def test_dataset_schema_rejects_mixed_provenance_and_selection():
    row = fixture_rows()[1]
    base = {
        "dataset_source": "simulation",
        "quality_policy": "phase4.strict.v1",
        "selected_for_ml_preparation": True,
        "exclusion_reasons": [],
        "original_csv_row": row,
    }
    PreparedSessionRecord.model_validate(base)
    for changes in (
        {"dataset_source": "own_hardware_declared"},
        {"exclusion_reasons": ["fault"]},
        {"selected_for_ml_preparation": False},
    ):
        with pytest.raises(ValidationError):
            PreparedSessionRecord.model_validate({**base, **changes})


def test_incomplete_export_refused(tmp_path):
    source = tmp_path / "bad.csv"
    source.write_text("record_type,source\nsample,simulation\n")
    with pytest.raises(ValueError, match="complete Phase 3"):
        screen_session_csv(source)
    rows = fixture_rows()[1:]
    with pytest.raises(ValueError, match="metadata row"):
        screen_session_csv(write_csv(source, rows))


def test_formula_safe_identifiers_preserve_original_cells(tmp_path):
    rows = fixture_rows()
    for row in rows:
        row["device_id"] = "'-SIM-only"
        row["boot_id"] = "'-software-boot"
        if row["record_type"] == "sample":
            update_packet(
                row, lambda p: p.update(deviceId="-SIM-only", bootId="-software-boot")
            )
    _, metadata, records = screen_session_csv(write_csv(tmp_path / "safe.csv", rows))
    assert all(r.selected_for_ml_preparation for r in records)
    assert metadata["device_id"] == "'-SIM-only"
    assert records[0].original_csv_row["boot_id"] == "'-software-boot"


def test_empty_session_preserves_metadata_without_invented_samples(tmp_path):
    rows = fixture_rows()[:1]
    manifest = prepare_session_dataset(
        write_csv(tmp_path / "empty.csv", rows), tmp_path / "empty-prepared"
    )
    assert (
        manifest["sample_count"] == 0
        and manifest["candidate_count"] == 0
        and manifest["excluded_count"] == 0
    )
    assert manifest["session_metadata_original"] == rows[0]


def test_real_phase3_api_export_is_screened_using_only_simulation(client_db, tmp_path):  # noqa: F811
    client, _ = client_db
    identifier = start(client)
    value = packet()
    value.update(
        timestamp=datetime.now(timezone.utc).isoformat(), timestampSource="device_utc"
    )
    value["system"]["faults"] = []
    response = client.post(f"/api/v1/sessions/{identifier}/samples", json=value)
    assert response.status_code == 200, response.text
    assert client.post(f"/api/v1/sessions/{identifier}/stop").status_code == 200
    exported = client.get(f"/api/v1/sessions/{identifier}/export.csv").text
    assert len(list(csv.DictReader(io.StringIO(exported)))) == 2
    source = tmp_path / "simulation-api.csv"
    source.write_text(exported, encoding="utf-8")
    manifest = prepare_session_dataset(source, tmp_path / "prepared-api")
    assert manifest["candidate_count"] == 1 and manifest["excluded_count"] == 0
