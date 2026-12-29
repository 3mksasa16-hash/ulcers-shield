"""Host transport/acquisition checks; all numeric pressure fixtures are simulation."""

import json
import math
import sys
from types import SimpleNamespace
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from backend.app.schemas.collection import V2TelemetryPacket
from firmware.pico_w.acquisition import (
    ADS1115PressureAcquisition,
    SingleSensorPressureAcquisition,
    EnvironmentAcquisition,
    PressureAcquisition,
    UnavailablePressureAcquisition,
)
from firmware.pico_w.telemetry import CollectionSender, build_packet
from firmware.pico_w.transport import HTTPTransport
from firmware.pico_w.latency import elapsed_ms, ticks_us
from firmware.pico_w.edge_features import CausalFeatureBuffer
from firmware.pico_w.edge_model import TRAIN_ONLY_THRESHOLDS, predict_detail
from firmware.pico_w.transport import parse_server_url
from firmware.pico_w.main import LocalAlerts, _hardware, resolve_alert_class


def unavailable_packet():
    return build_packet(
        "unavailable-pico-test",
        "host-test-boot",
        0,
        UnavailablePressureAcquisition(),
        0,
        EnvironmentAcquisition(),
    )


def test_default_and_exception_acquisition_are_explicit_null_faults():
    for acquisition in (UnavailablePressureAcquisition(), PressureAcquisition()):
        packet = build_packet(
            "unavailable-pico-test", "host-test-boot", 0, acquisition, 0
        )
        V2TelemetryPacket.model_validate(packet)
        assert packet["adc"]["model"] == "unconfigured"
        assert all(
            s["raw"] is None and s["normalized"] is None and s["status"] == "fault"
            for s in packet["pressureSensors"]
        )
        assert (
            packet["source"] == "hardware" and "adc_fault" in packet["system"]["faults"]
        )


def test_transport_posts_valid_fault_packet_and_reads_real_http_response():
    received = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received["path"] = self.path
            received["packet"] = json.loads(
                self.rfile.read(int(self.headers["Content-Length"]))
            )
            body = b'{"status":"accepted"}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        transport = HTTPTransport(
            "backend-test.invalid",
            server.server_port,
            "unavailable-pico-test",
            "session-test",
        )
        transport.host = (
            "127.0.0.1"  # Explicit local host test, not deployable board configuration.
        )
        packet = unavailable_packet()
        status, response = transport.post(packet)
        assert status == 200 and json.loads(response)["status"] == "accepted"
        V2TelemetryPacket.model_validate(received["packet"])
        assert received["path"].endswith("/telemetry?session_id=session-test")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.mark.parametrize(
    "response,expected", [(409, "accepted"), (422, "blocked"), (500, "retrying")]
)
def test_retry_policy_keeps_identity_and_payload(response, expected):
    captured = []

    class Transport:
        def post(self, value):
            captured.append(deepcopy(value))
            if len(captured) == 1:
                raise OSError("test connection loss")
            return (
                response,
                "Duplicate sequenceNumber within session"
                if response == 409
                else "test",
            )

    sender = CollectionSender(Transport())
    sender.queue(unavailable_packet())
    assert sender.step() == "retrying"
    assert sender.step() == expected
    assert captured[0] == captured[1]


def test_bounded_retry_drops_packet_without_fabricated_replacement():
    class Transport:
        def post(self, _):
            raise OSError("offline test")

    sender = CollectionSender(Transport(), max_attempts=2)
    sender.queue(unavailable_packet())
    assert sender.step() == "retrying" and sender.step() == "dropped"
    assert sender.pending is None and sender.dropped_packets == 1


def test_gp26_single_sensor_bench_packet_matches_strict_v2_contract():
    class FakeADC0:
        def read_u16(self):
            return 2048 << 4

    acquisition = SingleSensorPressureAcquisition(FakeADC0(), 0, 4095)
    frame = acquisition.read()
    assert frame["adc"] == {
        "model": "RP2040", "resolutionBits": 12, "encoding": "unsigned",
        "rawMin": 0, "rawMax": 4095,
    }
    assert len({row["raw"] for row in frame["sensors"]}) == 1
    assert len({row["normalized"] for row in frame["sensors"]}) == 1
    features = CausalFeatureBuffer(
        TRAIN_ONLY_THRESHOLDS["asymmetry_median"],
        TRAIN_ONLY_THRESHOLDS["concentration_median"],
    ).update(frame["model_values"])
    packet = build_packet(
        "single-sensor-bench", "host-test-boot", 0, acquisition, 0,
        environment=EnvironmentAcquisition(), frame=frame,
        ai_prediction=predict_detail(features), connection_status="offline",
    )
    parsed = V2TelemetryPacket.model_validate(packet)
    assert parsed.adc.model == "RP2040"
    assert parsed.system.connectionStatus == "offline"
    assert "communication_degraded" in parsed.system.faults
    assert len(parsed.pressureSensors) == 4


def test_ads1115_four_channel_packet_matches_strict_v2_contract():
    class FakeADS1115:
        def read(self, channel):
            return 500 + channel * 500

    acquisition = ADS1115PressureAcquisition(
        FakeADS1115(), (0, 1, 2, 3), (0, 0, 0, 0), (2500, 2500, 2500, 2500)
    )
    frame = acquisition.read()
    features = CausalFeatureBuffer(
        TRAIN_ONLY_THRESHOLDS["asymmetry_median"],
        TRAIN_ONLY_THRESHOLDS["concentration_median"],
    ).update(frame["model_values"])
    packet = build_packet(
        "ads1115-contract-test", "host-test-boot", 0, acquisition, 0,
        environment=EnvironmentAcquisition(), frame=frame,
        ai_prediction=predict_detail(features), connection_status="connected",
    )
    parsed = V2TelemetryPacket.model_validate(packet)
    assert parsed.adc.model == "ADS1115"
    assert [sensor.sensorId for sensor in parsed.pressureSensors] == ["P1", "P2", "P3", "P4"]
    assert parsed.onDeviceAi is not None


def test_ads1115_disabled_channel_is_zero_and_below_baseline_is_clamped():
    class FakeADS1115:
        def __init__(self):
            self.read_channels = []

        def read(self, channel):
            self.read_channels.append(channel)
            return -16

    adc = FakeADS1115()
    acquisition = ADS1115PressureAcquisition(
        adc, (0, 1, 2, 3), (50, 50, 0, 50), (19500, 25000, 17000, 9800),
        disabled_channels=(2,),
    )
    frame = acquisition.read()
    assert adc.read_channels == [0, 1, 3]
    assert frame["sensors"][2] == {
        "sensorId": "P3", "zone": "lower_left", "raw": 0,
        "normalized": 0.0, "status": "normal",
    }
    assert frame["model_values"] == [0.0, 0.0, 0.0, 0.0]
    assert all(sensor["normalized"] == 0.0 for sensor in frame["sensors"])


def test_hardware_uses_safe_ads_i2c_defaults_when_config_omits_them(monkeypatch):
    class FakePin:
        OUT = "out"

        def __init__(self, number, mode=None):
            self.number = number
            self.mode = mode

        def value(self, _value=None):
            return None

    class FakeI2C:
        def __init__(self, bus_id, *, sda, scl, freq):
            self.arguments = (bus_id, sda.number, scl.number, freq)

    class FakeADC:
        def __init__(self, _pin):
            pass

    monkeypatch.setitem(
        sys.modules, "machine",
        SimpleNamespace(Pin=FakePin, I2C=FakeI2C, ADC=FakeADC),
    )
    config = SimpleNamespace(
        ALERT_LED_PIN=16,
        ALERT_BUZZER_PIN=17,
        USE_ADS1115=True,
        HIGH_PRESSURE_THRESHOLD=0.8,
        ADS1115_RAW_BASELINE=(0.0, 0.0, 0.0, 0.0),
        ADS1115_RAW_MAX=(1000.0, 1000.0, 1000.0, 1000.0),
        DHT11_PIN=None,
    )

    acquisition, _, _ = _hardware(config)
    assert acquisition.adc.i2c.arguments == (0, 4, 5, 400000)
    assert acquisition.adc.address == 0x48
    assert acquisition.channels == (0, 1, 2, 3)
    assert acquisition.disabled_channels == ()


def test_negative_rest_values_do_not_explode_causal_features():
    feature_buffer = CausalFeatureBuffer(
        TRAIN_ONLY_THRESHOLDS["asymmetry_median"],
        TRAIN_ONLY_THRESHOLDS["concentration_median"],
    )
    vector = feature_buffer.update([-0.0025, -0.0020, 0.0, -0.0051])
    observed = [value for value in vector if not math.isnan(value)]
    assert all(math.isfinite(value) and abs(value) < 100.0 for value in observed)
    assert feature_buffer.shares[0][0] == 0.0
    assert abs(feature_buffer.cop_x[0]) < 1.0
    assert abs(feature_buffer.cop_y[0]) < 1.0


def test_single_high_pressure_sensor_immediately_drives_local_alerts():
    class FakePin:
        def __init__(self):
            self.state = 0

        def value(self, new_value=None):
            if new_value is not None:
                self.state = new_value
            return self.state

    led, buzzer = FakePin(), FakePin()
    alerts = LocalAlerts(led, buzzer)
    sensor_rows = [{"status": "normal"}, {"status": "high"},
                   {"status": "normal"}, {"status": "normal"}]
    selected = resolve_alert_class({"risk_class": "LOW"}, None, sensor_rows)
    assert selected == "HIGH"
    alerts.drive(selected)
    assert led.state == buzzer.state == 1

    assert resolve_alert_class({"risk_class": "EMERGENCY"}, None,
                               sensor_rows) == "EMERGENCY"
    released = resolve_alert_class({"risk_class": "MEDIUM"}, None,
                                   [{"status": "normal"}] * 4)
    alerts.drive(released)
    assert released == "MEDIUM"
    assert led.state == buzzer.state == 0


def test_server_url_parser_requires_a_reachable_http_origin():
    assert parse_server_url("http://192.168.1.20:8000") == ("192.168.1.20", 8000)
    with pytest.raises(ValueError):
        parse_server_url("http://localhost:8000")


def test_latency_timer_has_a_working_cpython_fallback():
    started = ticks_us()
    elapsed = elapsed_ms(started)
    assert elapsed >= 0
