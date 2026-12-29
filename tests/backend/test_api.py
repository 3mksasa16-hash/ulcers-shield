import os

# Historical record: legacy device IDs are opaque test identities, not Pico W hardware claims.
os.environ["ULCS_DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ULCS_SEED_ADMIN"] = "true"
os.environ["ULCS_ADMIN_PASSWORD"] = "test-password-only"
os.environ["ULCS_JWT_SECRET"] = "test-secret-only"

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_health_endpoint():
    client = TestClient(create_app())
    with client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_pico_default_registration_and_device_listing():
    client = TestClient(create_app())
    with client:
        initial = client.get("/api/v1/devices")
        assert initial.status_code == 200
        assert initial.json() == [{
            "id": "pico2w-01",
            "deviceUid": "pico2w-01",
            "connectionStatus": "unknown",
            "lastSeenAt": None,
            "isSimulation": False,
            "hardwareBoard": "Raspberry Pi Pico 2 W",
            "source": "raspberry_pi_pico_2w",
        }]

        registered = client.post("/api/v1/devices/register", json={})
        assert registered.status_code == 200
        assert registered.json() == {
            "deviceId": "pico2w-01",
            "status": "registered",
            "hardwareBoard": "Raspberry Pi Pico 2 W",
            "source": "raspberry_pi_pico_2w",
        }
        devices = client.get("/api/v1/devices").json()
        assert [item["deviceUid"] for item in devices] == ["pico2w-01"]
        assert devices[0]["source"] == "raspberry_pi_pico_2w"


def test_login_and_simulation_flow():
    client = TestClient(create_app())
    with client:
        login = client.post("/api/v1/auth/login", json={"email": "admin@ulcersshield.local", "password": "test-password-only"})
        assert login.status_code == 200
        token = login.json()["access_token"]
        simulation = client.post("/api/v1/simulation/telemetry", json={"device_id": "pico2w-01", "samples": 2, "high_pressure": True})
        assert simulation.status_code == 200
        devices = client.get("/api/v1/devices", headers={"Authorization": f"Bearer {token}"})
        assert devices.status_code == 200
        latest = client.get("/api/v1/devices/pico2w-01/telemetry/latest", headers={"Authorization": f"Bearer {token}"})
        assert latest.status_code == 200
        assert "pressureMap" not in latest.json()
        assert len(latest.json()["readings"]) == 4
        assert "battery" not in latest.json()
        assert latest.json()["deviceSource"] == "simulation"
        risk = client.get("/api/v1/devices/pico2w-01/risk/latest", headers={"Authorization": f"Bearer {token}"})
        assert risk.status_code == 200
        assert risk.json()["riskLevel"] in {"LOW", "MEDIUM", "HIGH", "EMERGENCY"}


def test_latest_telemetry_returns_only_four_physical_readings():
    client = TestClient(create_app())
    with client:
        login = client.post("/api/v1/auth/login", json={"email": "admin@ulcersshield.local", "password": "test-password-only"})
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        simulation = client.post("/api/v1/simulation/telemetry", json={"device_id": "pico2w-01", "samples": 2})
        assert simulation.status_code == 200

        response = client.get("/api/v1/devices/pico2w-01/telemetry/latest", headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert len(body["readings"]) == 4
        assert {reading["sensorId"] for reading in body["readings"]} == {"P1", "P2", "P3", "P4"}
        assert "pressureMap" not in body


def test_simulation_persists_latest_ml_prediction():
    client = TestClient(create_app())
    with client:
        login = client.post("/api/v1/auth/login", json={"email": "admin@ulcersshield.local", "password": "test-password-only"})
        assert login.status_code == 200
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        simulation = client.post("/api/v1/simulation/telemetry", json={"device_id": "pico2w-01", "samples": 3, "high_pressure": True}, headers=headers)
        assert simulation.status_code == 200
        latest_result = simulation.json()["latest"]["mlPrediction"]
        assert latest_result["status"] in {"available", "unavailable", "error"}

        latest_ml = client.get("/api/v1/ml/devices/pico2w-01/latest", headers=headers)
        assert latest_ml.status_code == 200
        latest_body = latest_ml.json()
        assert latest_body["status"] in {"available", "unavailable", "error"}
        if latest_body["status"] == "available":
            assert latest_body["modelVersion"]
            assert latest_body["riskLevel"] in {"LOW", "MEDIUM", "HIGH", "EMERGENCY"}


def test_expanded_simulation_scenarios_ingest():
    client = TestClient(create_app())
    scenarios = [
        "normal",
        "elevated_pressure",
        "high_pressure",
        "prolonged_high_pressure",
        "increasing_pressure",
        "pressure_recovery",
        "high_temperature",
        "sensor_fault",
        "communication_failure",
        "emergency",
    ]
    with client:
        for scenario in scenarios:
            response = client.post("/api/v1/simulation/telemetry", json={"device_id": f"SIM-{scenario}", "samples": 2, "scenario": scenario})
            assert response.status_code == 200
            body = response.json()
            assert body["mode"] == "SIMULATION"
            assert body["samples"] == 2
            assert "pressureMap" not in body["latest"]
            assert body["latest"]["mlPrediction"]["status"] in {"available", "unavailable", "error"}

        retired = client.post("/api/v1/simulation/telemetry", json={"device_id": "SIM-retired", "scenario": "low_battery"})
        assert retired.status_code == 422


def test_detection_only_telemetry_alerts_and_retired_routes():
    client = TestClient(create_app())
    zones = ["upper_left", "upper_right", "lower_left", "lower_right"]
    with client:
        device_id = None
        for level, value in [("HIGH", 0.83), ("EMERGENCY", 0.94)]:
            packet = {
                "deviceId": "pico2w-detection-test",
                "pressureSensors": [
                    {"sensorId": f"P{i + 1}", "zone": zone, "raw": int(value * 4095), "filtered": value}
                    for i, zone in enumerate(zones)
                ],
                "risk": {"pressureScore": value, "overallRiskScore": value, "riskLevel": level},
                "system": {"deviceState": "monitoring", "faults": []},
            }
            response = client.post("/api/v1/devices/pico2w-detection-test/telemetry", json=packet)
            assert response.status_code == 200
            assert response.json()["riskLevel"] == level
            device_id = client.get("/api/v1/devices/pico2w-detection-test").json()["id"]
            if level == "HIGH":
                high_alerts = [item for item in client.get("/api/v1/alerts").json() if item["type"] == "pressure" and item["device_id"] == device_id]
                assert len(high_alerts) == 1
                assert high_alerts[0]["severity"] == "warning"

        latest = client.get("/api/v1/devices/pico2w-detection-test/telemetry/latest")
        assert latest.status_code == 200
        assert len(latest.json()["readings"]) == 4
        history = client.get("/api/v1/devices/pico2w-detection-test/risk/history")
        assert history.status_code == 200
        assert {item["riskLevel"] for item in history.json()} == {"HIGH", "EMERGENCY"}
        alerts = client.get("/api/v1/alerts")
        assert alerts.status_code == 200
        pressure_alerts = [item for item in alerts.json() if item["type"] == "pressure" and item["device_id"] == device_id]
        assert len(pressure_alerts) == 1
        assert pressure_alerts[0]["severity"] == "critical"
        assert pressure_alerts[0]["title"] == "Emergency pressure risk"

        for path in [
            "/api/v1/devices/pico2w-detection-test/pump/status",
            "/api/v1/devices/pico2w-detection-test/pump/history",
            "/api/v1/devices/pico2w-detection-test/commands/pending",
        ]:
            assert client.get(path).status_code == 404
        assert client.post("/api/v1/devices/pico2w-detection-test/commands", json={"commandType": "pump_start"}).status_code == 404
        assert client.post("/api/v1/devices/pico2w-detection-test/commands/old/result", json={}).status_code == 404

        packet["pump"] = {"state": "off"}
        assert client.post("/api/v1/devices/pico2w-detection-test/telemetry", json=packet).status_code == 422
        del packet["pump"]
        packet["battery"] = {"percentage": 50}
        assert client.post("/api/v1/devices/pico2w-detection-test/telemetry", json=packet).status_code == 422
