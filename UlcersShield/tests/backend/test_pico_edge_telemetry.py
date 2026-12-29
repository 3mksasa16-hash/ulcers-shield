"""API display path for a persisted Pico edge prediction (in-memory fixture only)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1.router import api_router
from backend.app.core.time import utcnow
from backend.app.core.validation import install_validation_handler
from backend.app.db.session import Base, get_db
from backend.app.models import CollectionSample, CollectionSession, Device


def test_latest_collection_telemetry_exposes_edge_ai_prediction():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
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
    now = utcnow()
    device_id = "pico-edge-contract-test"
    sensors = [
        {"sensorId": name, "zone": zone, "raw": 12000 + i * 500,
         "normalized": 0.3 + i * 0.1, "status": "normal"}
        for i, (name, zone) in enumerate((
            ("P1", "upper_left"), ("P2", "upper_right"),
            ("P3", "lower_left"), ("P4", "lower_right"),
        ))
    ]
    prediction = {
        "modelVersion": "groningen-rf-test-v1",
        "featureVersion": "features.v3.1.edge-immobility",
        "riskClass": "HIGH",
        "confidence": 0.6,
        "probabilities": {"LOW": 0.1, "MEDIUM": 0.2, "HIGH": 0.6, "EMERGENCY": 0.1},
    }
    packet = {
        "deviceId": device_id,
        "source": "hardware",
        "pressureSensors": sensors,
        "onDeviceAi": prediction,
        "system": {"faults": [], "deviceState": "elevated_risk"},
        "temperature": {"available": True, "celsius": 26.5, "humidityPercent": 45.0},
    }
    with factory() as db:
        db.add(Device(device_uid=device_id, hardware_board="Raspberry Pi Pico 2 W"))
        session = CollectionSession(
            session_id="pico-edge-session-test", device_id=device_id,
            started_at=now, condition="normal", sampling_rate={},
            sensor_configuration={}, source="hardware", notes="Test fixture",
            boot_id="pico-edge-boot", highest_sequence=3,
        )
        sample = CollectionSample(
            sample_id="pico-edge-sample-test", session_id=session.session_id,
            sequence_number=3, timestamp=now, acquired_at=None,
            received_at=now, timestamp_source="backend_receipt", source="hardware",
            out_of_order=False, gap_before=0,
            p1_raw=12000, p2_raw=12500, p3_raw=13000, p4_raw=13500,
            p1_normalized=0.3, p2_normalized=0.4, p3_normalized=0.5,
            p4_normalized=0.6, temperature_celsius=26.5, humidity_percent=45.0,
            is_usable=True, quality_reason="", packet=packet,
        )
        db.add_all([session, sample])
        db.commit()

    with TestClient(app) as client:
        latest = client.get(f"/api/v1/devices/{device_id}/telemetry/latest")
        assert latest.status_code == 200, latest.text
        body = latest.json()
        assert body["onDeviceAi"] == prediction
        assert body["risk"] is None
        assert body["deviceSource"] == "raspberry_pi_pico_2w"
        assert body["hardwareBoard"] == "Raspberry Pi Pico 2 W"
        assert body["sessionId"] == "pico-edge-session-test"
        assert body["readings"][0]["value"] == 0.3
        assert body["temperatureCelsius"] == 26.5
        assert body["humidityPercent"] == 45.0
        device_list = client.get("/api/v1/devices")
        assert device_list.status_code == 200
        assert any(item["deviceUid"] == device_id for item in device_list.json())
    engine.dispose()
