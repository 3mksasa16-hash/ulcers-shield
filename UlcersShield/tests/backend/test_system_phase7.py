"""Phase 7 software checks only; telemetry fixtures are explicitly simulation."""

import os
from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from test_collection import client_db  # noqa: F401

from backend.app.core.config import Settings
from backend.app.core.time import utcnow
from backend.app.db.session import engine
from backend.app.models import Alert, Device, Log, SensorReading
from backend.app.services.alert_service import AlertService


def test_pytest_database_is_selected_before_backend_imports():
    assert engine.url.drivername == "sqlite"
    assert engine.url.database == ":memory:"


def test_software_benchmark_rejects_a_preimported_nonbenchmark_engine(tmp_path, monkeypatch):
    from scripts.test.measure_software_phase7 import measure

    for key in ("ULCS_DATABASE_URL", "ULCS_ENV", "ULCS_SEED_ADMIN"):
        monkeypatch.setenv(key, os.environ[key])
    with pytest.raises(RuntimeError, match="fresh process"):
        measure("2026-10-07", tmp_path / "evidence", samples=4)
    assert not (tmp_path / "evidence").exists()


def detection_packet(device="SIM-PHASE7", sequence=0, value=0.84):
    return {
        "schemaVersion": "1.0",
        "packetType": "telemetry",
        "deviceId": device,
        "timestamp": "2099-01-01T00:00:00Z",
        "sequenceNumber": sequence,
        "pressureSensors": [
            {
                "sensorId": f"P{i}",
                "zone": zone,
                "raw": 1000,
                "normalized": value,
                "status": "normal",
            }
            for i, zone in enumerate(
                ("upper_left", "upper_right", "lower_left", "lower_right"), 1
            )
        ],
        "temperature": {"available": True, "celsius": 25.0},
        "system": {"mode": "simulation", "deviceState": "monitoring", "faults": []},
    }


def test_detection_receipt_freshness_is_not_device_clock_or_heartbeat(client_db):  # noqa: F811
    client, factory = client_db
    packet = detection_packet()
    assert (
        client.post("/api/v1/devices/SIM-PHASE7/telemetry", json=packet).status_code
        == 200
    )
    first = client.get("/api/v1/devices/SIM-PHASE7/telemetry/latest").json()
    assert first["timestamp"].startswith("2099")
    assert first["freshnessKnown"] and first["receiptAgeSeconds"] < 5
    assert first["sequenceNumber"] == 0 and first["source"] == "simulation"
    assert first["risk"]["riskLevel"] == "HIGH"
    assert first["sessionId"] is None
    assert all(r["value"] == 0.84 for r in first["readings"])
    with factory() as db:
        receipt = db.scalar(select(Log).where(Log.message == "Telemetry ingested"))
        receipt.created_at = utcnow() - timedelta(seconds=70)
        device = db.scalar(
            select(Device).where(Device.device_uid == packet["deviceId"])
        )
        device.last_seen_at = (
            utcnow()
        )  # An active heartbeat is not an arriving pressure packet.
        db.commit()
    second = client.get("/api/v1/devices/SIM-PHASE7/telemetry/latest").json()
    assert second["receiptAgeSeconds"] >= 70
    assert second["receivedAt"] != first["receivedAt"]


def test_latest_packet_groups_four_readings_by_receipt_not_future_timestamp(client_db):  # noqa: F811
    client, _ = client_db
    first = detection_packet(value=0.2)
    assert (
        client.post("/api/v1/devices/SIM-PHASE7/telemetry", json=first).status_code
        == 200
    )
    second = detection_packet(sequence=1, value=0.84)
    second["timestamp"] = (
        "2026-01-01T00:00:00Z"  # Clock goes backward; receipt order remains explicit.
    )
    assert (
        client.post("/api/v1/devices/SIM-PHASE7/telemetry", json=second).status_code
        == 200
    )
    body = client.get("/api/v1/devices/SIM-PHASE7/telemetry/latest").json()
    assert body["sequenceNumber"] == 1
    assert len(body["readings"]) == 4 and all(
        r["value"] == 0.84 for r in body["readings"]
    )
    assert body["risk"]["riskLevel"] == "HIGH"


def test_historical_readings_without_packet_receipt_are_not_live(client_db):  # noqa: F811
    client, factory = client_db
    with factory() as db:
        device = Device(device_uid="SIM-HISTORICAL", is_simulated=True)
        db.add(device)
        db.flush()
        db.add(
            SensorReading(
                device_id=device.id,
                sensor_id="P1",
                zone="upper_left",
                raw_value=1000,
                filtered_value=0.2,
                source="simulation",
                timestamp=utcnow(),
            )
        )
        db.commit()
    body = client.get("/api/v1/devices/SIM-HISTORICAL/telemetry/latest").json()
    assert (
        not body["freshnessKnown"]
        and body["receivedAt"] is None
        and body["receiptAgeSeconds"] is None
    )
    assert "pressureMap" not in body


def test_high_pressure_alert_escalates_to_emergency_in_same_cooldown_record(client_db):  # noqa: F811
    client, _ = client_db
    assert (
        client.post(
            "/api/v1/devices/SIM-PHASE7/telemetry", json=detection_packet()
        ).status_code
        == 200
    )
    before = next(
        a for a in client.get("/api/v1/alerts").json() if a["type"] == "pressure"
    )
    assert before["context"]["riskLevel"] == "HIGH" and before["severity"] == "warning"
    assert (
        client.post(
            "/api/v1/devices/SIM-PHASE7/telemetry",
            json=detection_packet(sequence=1, value=0.96),
        ).status_code
        == 200
    )
    after = [a for a in client.get("/api/v1/alerts").json() if a["type"] == "pressure"]
    assert len(after) == 1 and after[0]["id"] == before["id"]
    assert (
        after[0]["severity"] == "critical"
        and after[0]["context"]["riskLevel"] == "EMERGENCY"
    )
    assert after[0]["context"]["source"] == "simulation"
    assert after[0]["created_at"] == before["created_at"]


def test_alert_service_handles_explicit_high_to_emergency_and_never_downgrades(
    client_db,  # noqa: F811
):
    _, factory = client_db
    with factory() as db:
        device = Device(device_uid="SIM-ALERT")
        db.add(device)
        db.flush()
        args = {
            "device_id": device.id,
            "patient_id": None,
            "alert_type": "pressure",
            "title": "Software alert",
            "message": "Simulation only",
        }
        service = AlertService()
        first = service.raise_alert(db, severity="high", **args)
        db.flush()
        second = service.raise_alert(db, severity="emergency", **args)
        assert second.id == first.id and second.severity == "emergency"
        assert service.raise_alert(db, severity="high", **args).severity == "emergency"
        assert len(list(db.scalars(select(Alert)))) == 1


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://user:secret@example.invalid",
        "https://example.invalid/path",
        "ftp://example.invalid",
    ],
)
def test_cors_requires_explicit_origins(origin):
    with pytest.raises(ValidationError):
        Settings(cors_origins=[origin])


def test_future_production_config_requires_private_secret_https_and_no_admin_seeding():
    valid = {
        "environment": "production",
        "jwt_secret": "0123456789abcdef0123456789abcdef",
        "cors_origins": ["https://dashboard.example.invalid"],
        "seed_admin": False,
    }
    assert Settings(**valid).cors_origins == ["https://dashboard.example.invalid"]
    for changes in (
        {"jwt_secret": "replace-with-password"},
        {"cors_origins": ["http://localhost:5173"]},
        {"seed_admin": True},
    ):
        with pytest.raises(ValidationError):
            Settings(**{**valid, **changes})
