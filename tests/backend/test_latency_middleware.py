from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_process_time_header_and_telemetry_server_log(capsys):
    app = create_app()
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert float(health.headers["X-Process-Time-Ms"]) >= 0

        rejected = client.post("/api/v1/devices/latency-test/telemetry", json={})
        assert rejected.status_code == 422
        assert float(rejected.headers["X-Process-Time-Ms"]) >= 0

    output = capsys.readouterr().out
    assert "[SERVER LATENCY] POST /api/v1/devices/latency-test/telemetry -> " in output
    assert " ms" in output
