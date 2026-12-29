from fastapi.testclient import TestClient

import bridge.main as bridge_main
# Historical record: tests cover the bridge's legacy transport routes.
from bridge.main import app


def test_bridge_health() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "ulcers-shield-bridge"


def test_bridge_rejects_wrong_packet_type() -> None:
    response = TestClient(app).post("/esp32/heartbeat", json={"packetType": "telemetry", "deviceId": "dev-1"})
    assert response.status_code == 422


def test_bridge_has_no_command_transport() -> None:
    response = TestClient(app).get("/esp32/commands")
    assert response.status_code == 404


def test_bridge_forwards_telemetry_contract(monkeypatch) -> None:
    captured = {}

    async def fake_forward(method, path, *, payload=None, params=None):
        captured.update(method=method, path=path, payload=payload, params=params)
        from fastapi.responses import JSONResponse

        return JSONResponse({"status": "accepted"})

    monkeypatch.setattr(bridge_main, "_forward", fake_forward)
    payload = {"packetType": "telemetry", "deviceId": "pico2w-01", "system": {}}
    response = TestClient(app).post("/esp32/telemetry", json=payload)

    assert response.status_code == 200
    assert captured["method"] == "POST"
    assert captured["path"] == "/devices/pico2w-01/telemetry"
    assert captured["payload"] == payload


def test_bridge_rejects_removed_battery_telemetry() -> None:
    payload = {"packetType": "telemetry", "deviceId": "pico2w-01", "battery": {"percentage": 50}}
    response = TestClient(app).post("/esp32/telemetry", json=payload)
    assert response.status_code == 422


def test_bridge_rejects_removed_pump_telemetry() -> None:
    payload = {"packetType": "telemetry", "deviceId": "pico2w-01", "pump": {"state": "off"}}
    response = TestClient(app).post("/esp32/telemetry", json=payload)
    assert response.status_code == 422
