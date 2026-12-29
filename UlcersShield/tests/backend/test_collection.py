"""Software-only collection checks; all numeric fixture readings are simulation."""

import csv
import io
import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from backend.app.api.v1.router import api_router
from backend.app.core.validation import install_validation_handler
from backend.app.db.session import Base, get_db
from backend.app.models import (
    Alert,
    CollectionSample,
    Device,
    MLPrediction,
    RiskHistory,
    SensorReading,
)

ROOT = Path(__file__).resolve().parents[2]


def packet(sequence=0):
    value = json.loads(
        (ROOT / "docs/contracts/pico_w_telemetry.example.json").read_text()
    )
    value["sequenceNumber"] = sequence
    return value


def session_payload(value=None):
    value = value or packet()
    return {
        "device_id": value["deviceId"],
        "condition": "normal",
        "source": value["source"],
        "sampling_rate": {"acquisition_hz": 2.0, "telemetry_hz": 0.2},
        "sensor_configuration": {
            "adc": value["adc"],
            "sensors": [
                {"sensorId": s["sensorId"], "zone": s["zone"]}
                for s in value["pressureSensors"]
            ],
            "normalization_id": "simulation-fixture-only",
            "normalization_description": "Invented software pairs, not physical calibration",
        },
        "notes": "Software test only; no hardware measurements",
    }


def unavailable_hardware():
    # Test provenance of an unavailable device, with no generated measurements.
    from firmware.pico_w.acquisition import UnavailablePressureAcquisition
    from firmware.pico_w.telemetry import build_packet

    return build_packet(
        "unavailable-pico-test",
        "boot-unavailable",
        0,
        UnavailablePressureAcquisition(),
        0,
    )


@pytest.fixture
def client_db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'collection.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine)

    def dependency():
        with factory() as db:
            yield db

    app = FastAPI()
    install_validation_handler(app)
    app.include_router(api_router)
    app.dependency_overrides[get_db] = dependency
    with TestClient(app) as client:
        yield client, factory
    engine.dispose()


def start(client, value=None):
    response = client.post("/api/v1/sessions", json=session_payload(value))
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def test_session_csv_roundtrip_and_quality(client_db):
    client, factory = client_db
    identifier = start(client)
    value = packet()
    value["temperature"] = {"available": True, "celsius": 26.5, "humidityPercent": 45.0}
    accepted = client.post(
        f"/api/v1/devices/{value['deviceId']}/telemetry?session_id={identifier}",
        json=value,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["detectionStatus"] == "not_run_collection_only"
    sample_id = accepted.json()["sample_id"]
    assert client.get(f"/api/v1/sessions/{identifier}/export.csv").status_code == 409
    assert (
        client.post(
            f"/api/v1/sessions/{identifier}/notes",
            json={"notes": "Fixture note, with comma\nand newline"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/sessions/{identifier}/samples/{sample_id}/quality",
            json={"usable": False, "reason": "fixture load placement error"},
        ).status_code
        == 200
    )
    stopped = client.post(f"/api/v1/sessions/{identifier}/stop").json()
    assert (
        stopped["ended_at"].endswith("Z")
        and stopped["sample_count"] == 1
        and stopped["usable_count"] == 0
    )
    assert (
        client.post(
            f"/api/v1/sessions/{identifier}/samples", json=packet(1)
        ).status_code
        == 409
    )
    response = client.get(f"/api/v1/sessions/{identifier}/export.csv")
    assert "simulation-session-" in response.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert [row["record_type"] for row in rows] == ["session_metadata", "sample"]
    row = rows[1]
    assert (
        row["source"] == "simulation"
        and row["p1_raw"] == "12000"
        and row["p1_normalized"] == "0.4"
    )
    assert row["humidity_percent"] == "45.0" and row["temperature_celsius"] == "26.5"
    assert row["timestamp_source"] == "backend_receipt" and row["acquired_at"] == ""
    assert (
        row["usable"] == "False"
        and row["quality_reason"] == "fixture load placement error"
    )
    assert "comma\nand newline" in row["session_notes"]
    assert json.loads(row["packet_json"])["source"] == "simulation"
    filtered = list(
        csv.DictReader(
            io.StringIO(
                client.get(
                    f"/api/v1/sessions/{identifier}/export.csv?usable_only=true"
                ).text
            )
        )
    )
    assert len(filtered) == 1 and filtered[0]["record_type"] == "session_metadata"
    with factory() as db:
        assert len(db.scalars(select(CollectionSample)).all()) == 1
        assert not db.scalars(select(SensorReading)).all()
        assert not db.scalars(select(RiskHistory)).all()


def test_v2_hardware_packet_updates_v1_dashboard_records(client_db):
    client, factory = client_db
    value = packet()
    value["deviceId"] = "pico2w-live-mirror-test"
    value["source"] = "hardware"
    value["system"]["mode"] = "hardware"
    value["system"]["deviceState"] = "elevated_risk"
    value["pressureSensors"][3]["normalized"] = 0.95
    value["temperature"] = {
        "available": True,
        "celsius": 32.0,
        "humidityPercent": 46.0,
    }
    value["onDeviceAi"] = {
        "modelVersion": "groningen-rf-25-d7-edge-v1",
        "featureVersion": "features.v3.1.edge-immobility",
        "riskClass": "HIGH",
        "confidence": 0.7,
        "probabilities": {
            "LOW": 0.05,
            "MEDIUM": 0.15,
            "HIGH": 0.7,
            "EMERGENCY": 0.1,
        },
    }
    identifier = start(client, value)
    response = client.post(
        f"/api/v1/devices/{value['deviceId']}/telemetry?session_id={identifier}",
        json=value,
    )
    assert response.status_code == 200, response.text
    assert response.json()["dashboardMirror"] == "updated"

    snapshot = client.get(
        f"/api/v1/devices/{value['deviceId']}/telemetry/latest"
    )
    assert snapshot.status_code == 200
    body = snapshot.json()
    assert body["temperatureCelsius"] == 32.0
    assert body["humidityPercent"] == 46.0
    assert body["onDeviceAi"] == value["onDeviceAi"]
    assert body["risk"] is not None
    assert body["risk"]["riskLevel"] == "EMERGENCY"

    risk = client.get(f"/api/v1/devices/{value['deviceId']}/risk/latest")
    assert risk.status_code == 200
    assert risk.json()["riskLevel"] == body["risk"]["riskLevel"]
    samples = client.get(f"/api/v1/sessions/{identifier}/samples")
    assert samples.status_code == 200 and len(samples.json()) == 1
    history = client.get(
        f"/api/v1/devices/{value['deviceId']}/telemetry?limit=10"
    )
    assert history.status_code == 200
    assert len(history.json()) == 4
    assert [row["value"] for row in reversed(history.json())] == [
        sensor["normalized"] for sensor in value["pressureSensors"]
    ]
    ai_latest = client.get(
        f"/api/v1/ml/devices/{value['deviceId']}/latest"
    )
    assert ai_latest.status_code == 200
    assert ai_latest.json()["source"] == "hardware"
    assert ai_latest.json()["riskLevel"] == "HIGH"
    assert ai_latest.json()["confidence"] == 0.7
    assert ai_latest.json()["probabilities"] == value["onDeviceAi"]["probabilities"]

    with factory() as db:
        device = db.scalar(
            select(Device).where(Device.device_uid == value["deviceId"])
        )
        assert device is not None and device.hardware_board == "Raspberry Pi Pico 2 W"
        readings = db.scalars(
            select(SensorReading).where(SensorReading.device_id == device.id)
        ).all()
        assert len(readings) == 4
        prediction = db.scalar(
            select(MLPrediction).where(MLPrediction.device_id == device.id)
        )
        assert prediction is not None
        assert prediction.predicted_risk_level == "HIGH"
        assert prediction.confidence == 0.7
        assert prediction.features["probabilities"] == value["onDeviceAi"]["probabilities"]
        alerts = db.scalars(
            select(Alert).where(Alert.device_id == device.id)
        ).all()
        assert any(alert.type == "pressure" and alert.severity == "critical"
                   for alert in alerts)


def test_v2_mirror_handles_missing_optional_environment_and_ai(client_db):
    client, _ = client_db
    value = packet()
    value["deviceId"] = "pico2w-missing-optional-test"
    value["source"] = "hardware"
    value["system"]["mode"] = "hardware"
    value["system"]["deviceState"] = "monitoring"
    value["temperature"] = {"available": False}
    value.pop("onDeviceAi", None)
    identifier = start(client, value)

    accepted = client.post(
        f"/api/v1/devices/{value['deviceId']}/telemetry?session_id={identifier}",
        json=value,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["dashboardMirror"] == "updated"
    latest = client.get(
        f"/api/v1/devices/{value['deviceId']}/telemetry/latest"
    ).json()
    assert latest["temperatureCelsius"] is None
    assert latest["humidityPercent"] is None
    assert latest["onDeviceAi"] is None
    assert len(latest["readings"]) == 4
    assert client.get(f"/api/v1/ml/devices/{value['deviceId']}/latest").json()[
        "status"
    ] == "unavailable"


def test_v2_collection_acceptance_survives_dashboard_mirror_failure(
    client_db, monkeypatch
):
    import importlib

    telemetry_endpoint = importlib.import_module(
        "backend.app.api.v1.endpoints.telemetry"
    )
    client, _ = client_db
    value = packet()
    value["deviceId"] = "pico2w-mirror-failure-test"
    value["source"] = "hardware"
    value["system"]["mode"] = "hardware"
    identifier = start(client, value)

    def fail_mirror(*_args, **_kwargs):
        raise RuntimeError("test-only mirror failure")

    monkeypatch.setattr(telemetry_endpoint, "_mirror_hardware_packet", fail_mirror)
    accepted = client.post(
        f"/api/v1/devices/{value['deviceId']}/telemetry?session_id={identifier}",
        json=value,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"
    assert accepted.json()["dashboardMirror"] == "failed"
    assert len(client.get(f"/api/v1/sessions/{identifier}/samples").json()) == 1


def test_duplicate_out_of_order_gap_and_boot_policy(client_db):
    client, _ = client_db
    identifier = start(client)
    path = f"/api/v1/sessions/{identifier}/samples"
    assert client.post(path, json=packet(10)).status_code == 200
    gap = client.post(path, json=packet(13)).json()
    assert gap["gap_before"] == 2 and gap["out_of_order"] is False
    duplicate = client.post(path, json=packet(13))
    assert duplicate.status_code == 409 and "Duplicate" in duplicate.text
    detail = client.get(f"/api/v1/sessions/{identifier}").json()
    assert detail["missing_sequence_ranges"] == [[11, 12]]
    late = client.post(path, json=packet(11)).json()
    assert late["out_of_order"] is True and late["gap_before"] == 0
    assert client.get(f"/api/v1/sessions/{identifier}").json()[
        "missing_sequence_ranges"
    ] == [[12, 12]]
    assert client.post(path, json=packet(12)).status_code == 200
    detail = client.get(f"/api/v1/sessions/{identifier}").json()
    assert detail["missing_packet_count"] == 0 and detail["out_of_order_count"] == 2
    reboot = packet(14)
    reboot["bootId"] = "different-boot"
    assert client.post(path, json=reboot).status_code == 409
    assert len(client.get(path).json()) == 4
    assert [
        s["sequence_number"]
        for s in client.get(path + "?after_sequence=11&limit=1").json()
    ] == [12]
    assert client.post("/api/v1/sessions", json=session_payload()).status_code == 409
    first_stop = client.post(f"/api/v1/sessions/{identifier}/stop").json()
    assert (
        client.post(f"/api/v1/sessions/{identifier}/stop").json()["ended_at"]
        == first_stop["ended_at"]
    )
    new_id = start(client)
    assert (
        new_id != identifier
        and client.post(
            f"/api/v1/sessions/{new_id}/samples", json=packet(10)
        ).status_code
        == 200
    )


def test_hardware_sessions_only_accept_explicit_provenance_and_fault_nulls(client_db):
    client, _ = client_db
    value = unavailable_hardware()
    identifier = start(client, value)
    path = f"/api/v1/sessions/{identifier}/samples"
    wrong_source = deepcopy(value)
    wrong_source["source"] = wrong_source["system"]["mode"] = "simulation"
    assert client.post(path, json=wrong_source).status_code == 422
    missing_source = deepcopy(value)
    del missing_source["source"]
    assert client.post(path, json=missing_source).status_code == 422
    accepted = client.post(path, json=value)
    assert accepted.status_code == 200 and accepted.json()["usable"] is False
    quality = f"{path}/{accepted.json()['sample_id']}/quality"
    assert (
        client.patch(
            quality, json={"usable": True, "reason": "cannot invent missing readings"}
        ).status_code
        == 422
    )
    client.post(f"/api/v1/sessions/{identifier}/stop")
    exported = client.get(f"/api/v1/sessions/{identifier}/export.csv")
    rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert (
        rows[1]["source"] == "hardware"
        and rows[1]["p1_raw"] == rows[1]["p1_normalized"] == ""
    )
    assert (
        rows[1]["p4_status"] == "fault"
        and "hardware-session-" in exported.headers["content-disposition"]
    )
    assert client.get("/api/v1/sessions?source=simulation").json() == []
    assert len(client.get("/api/v1/sessions?source=hardware").json()) == 1


@pytest.mark.parametrize(
    "mutation",
    [
        lambda p: p["pressureSensors"].pop(),
        lambda p: p["pressureSensors"].append(deepcopy(p["pressureSensors"][0])),
        lambda p: p["pressureSensors"][0].update(sensorId="P2"),
        lambda p: p["pressureSensors"][0].update(zone="lower_right"),
        lambda p: p["pressureSensors"][0].update(unexpected=True),
        lambda p: p["pressureSensors"][0].update(raw=32768),
        lambda p: p["pressureSensors"][0].update(raw=-32769),
        lambda p: p["pressureSensors"][0].update(raw=True),
        lambda p: p["pressureSensors"][0].update(raw="12000"),
        lambda p: p["pressureSensors"][0].update(normalized=1.01),
        lambda p: p["pressureSensors"][0].update(normalized=None),
        lambda p: p["pressureSensors"][0].update(normalized="0.4"),
        lambda p: p["pressureSensors"][0].update(status="fault"),
        lambda p: p["adc"].update(rawMax=4095),
        lambda p: p["adc"].update(
            resolutionBits=12, encoding="unsigned", rawMin=0, rawMax=4095
        ),
        lambda p: p["adc"].update(model="unknown-ADC"),
        lambda p: p.update(
            timestamp="2026-10-06T12:00:00", timestampSource="device_utc"
        ),
        lambda p: p.update(
            timestamp="2026-10-06T12:00:00+02:00", timestampSource="device_utc"
        ),
        lambda p: p.update(timestamp=12345, timestampSource="device_utc"),
        lambda p: p.update(timestamp="invalidZ", timestampSource="device_utc"),
        lambda p: p.update(timestampSource="device_utc"),
        lambda p: p.update(sequenceNumber=-1),
        lambda p: p.update(sequenceNumber=1.5),
        lambda p: p.update(sequenceNumber=True),
        lambda p: p.update(sequenceNumber=2**63),
        lambda p: p.pop("sequenceNumber"),
        lambda p: p.pop("source"),
        lambda p: p["system"].update(mode="hardware"),
        lambda p: p["system"].update(faults=[]),
        lambda p: p.update(temperature={"available": True, "humidityPercent": 101}),
        lambda p: p.update(temperature={"available": True, "celsius": 126}),
        lambda p: p.update(temperature={"available": False, "celsius": 25}),
        lambda p: p["system"].update(wifiRssi=10),
        lambda p: p.update(pump={}),
    ],
)
def test_v2_boundary_rejects_malformed_packets_with_errors(client_db, mutation):
    client, _ = client_db
    identifier = start(client)
    value = packet()
    mutation(value)
    result = client.post(
        f"/api/v1/devices/{value['deviceId']}/telemetry?session_id={identifier}",
        json=value,
    )
    assert result.status_code == 422, result.text
    assert result.json()["detail"]
    assert client.get(f"/api/v1/sessions/{identifier}").json()["sample_count"] == 0


def test_utc_timestamp_native_signed_code_and_session_binding(client_db):
    client, _ = client_db
    identifier = start(client)
    value = packet()
    value.update(timestamp="2026-10-06T12:00:00Z", timestampSource="device_utc")
    value["system"]["faults"] = []
    value["pressureSensors"][0][
        "raw"
    ] = -12  # Simulation verifies signed code persistence, not calibration.
    assert (
        client.post(
            f"/api/v1/devices/{value['deviceId']}/telemetry", json=value
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/devices/other-device/telemetry?session_id={identifier}",
            json=value,
        ).status_code
        == 400
    )
    wrong = deepcopy(value)
    wrong["deviceId"] = "other-device"
    assert (
        client.post(f"/api/v1/sessions/{identifier}/samples", json=wrong).status_code
        == 422
    )
    accepted = client.post(f"/api/v1/sessions/{identifier}/samples", json=value)
    assert (
        accepted.status_code == 200
        and accepted.json()["timestamp"] == "2026-10-06T12:00:00Z"
    )
    client.post(f"/api/v1/sessions/{identifier}/stop")
    rows = list(
        csv.DictReader(
            io.StringIO(client.get(f"/api/v1/sessions/{identifier}/export.csv").text)
        )
    )
    assert rows[1]["p1_raw"] == "-12" and rows[1]["timestamp_source"] == "device_utc"


def test_empty_session_export_missing_ids_and_formula_safe_notes(client_db):
    client, _ = client_db
    payload = session_payload()
    payload["notes"] = "=unsafe_formula()"
    identifier = client.post("/api/v1/sessions", json=payload).json()["session_id"]
    assert client.get("/api/v1/sessions/missing").status_code == 404
    assert (
        client.patch(
            f"/api/v1/sessions/{identifier}/samples/missing/quality",
            json={"usable": False, "reason": "test"},
        ).status_code
        == 404
    )
    client.post(f"/api/v1/sessions/{identifier}/stop")
    rows = list(
        csv.DictReader(
            io.StringIO(client.get(f"/api/v1/sessions/{identifier}/export.csv").text)
        )
    )
    assert len(rows) == 1 and rows[0]["session_notes"].startswith("'=")


def test_export_refuses_corrupt_source(client_db):
    client, factory = client_db
    identifier = start(client)
    assert (
        client.post(f"/api/v1/sessions/{identifier}/samples", json=packet()).status_code
        == 200
    )
    client.post(f"/api/v1/sessions/{identifier}/stop")
    with factory() as db:
        db.execute(
            text("UPDATE collection_samples SET source='hardware' WHERE session_id=:s"),
            {"s": identifier},
        )
        db.commit()
    assert client.get(f"/api/v1/sessions/{identifier}/export.csv").status_code == 409


def test_existing_v1_detection_still_works_and_cannot_collect(client_db):
    client, factory = client_db
    value = json.loads(
        (ROOT / "tests/fixtures/simulated_high_pressure.json").read_text(
            encoding="utf-8-sig"
        )
    )
    path = f"/api/v1/devices/{value['deviceId']}/telemetry"
    response = client.post(path, json=value)
    assert response.status_code == 200 and response.json()["riskLevel"] in {
        "HIGH",
        "EMERGENCY",
    }
    latest = client.get(path + "/latest").json()
    assert len(latest["readings"]) == 4 and "pressureMap" not in latest
    identifier = start(client)
    assert (
        client.post(path + f"?session_id={identifier}", json=value).status_code == 422
    )
    with factory() as db:
        assert len(db.scalars(select(SensorReading)).all()) == 4
        assert len(db.scalars(select(RiskHistory)).all()) == 1
        assert not db.scalars(select(CollectionSample)).all()


def test_concurrent_retries_insert_only_one_sample(client_db):
    from concurrent.futures import ThreadPoolExecutor

    client, _ = client_db
    identifier = start(client)
    path = f"/api/v1/sessions/{identifier}/samples"
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: client.post(path, json=packet(0)), range(2))
        )
    assert sorted(response.status_code for response in responses) == [200, 409]
    detail = client.get(f"/api/v1/sessions/{identifier}").json()
    assert detail["sample_count"] == 1 and detail["highest_sequence"] == 0


@pytest.mark.parametrize(
    "column,value", [("p1_raw", "50000"), ("sequence_number", "8"), ("packet", "'{}'")]
)
def test_export_refuses_corrupt_packet_or_columns(client_db, column, value):
    client, factory = client_db
    identifier = start(client)
    assert (
        client.post(f"/api/v1/sessions/{identifier}/samples", json=packet()).status_code
        == 200
    )
    client.post(f"/api/v1/sessions/{identifier}/stop")
    with factory() as db:
        # Column/value are fixed test parameters, never user-supplied SQL.
        db.execute(text(f"UPDATE collection_samples SET {column}={value}"))
        db.commit()
    assert client.get(f"/api/v1/sessions/{identifier}/export.csv").status_code == 409


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_non_finite_malformed_json_returns_clear_422_not_server_error(client_db, value):
    client, _ = client_db
    identifier = start(client)
    data = packet()
    data["pressureSensors"][0]["normalized"] = value
    response = client.post(
        f"/api/v1/devices/{data['deviceId']}/telemetry?session_id={identifier}",
        content=json.dumps(data),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422 and "finite" in response.text
    assert client.get(f"/api/v1/sessions/{identifier}").json()["sample_count"] == 0
