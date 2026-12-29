"""Schema and runtime validation for v2 collection; no physical readings."""

from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError
import pytest

from backend.app.schemas import TelemetryPacket
from backend.app.schemas.collection import V2TelemetryPacket

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((ROOT / "docs/contracts/pico_w_telemetry.schema.json").read_text())
EXAMPLE = json.loads((ROOT / "docs/contracts/pico_w_telemetry.example.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def test_planned_contract_example_preserves_native_counts_and_normalized_values():
    Draft202012Validator.check_schema(SCHEMA)
    VALIDATOR.validate(EXAMPLE)
    V2TelemetryPacket.model_validate(EXAMPLE)
    assert all(sensor["raw"] > 4095 for sensor in EXAMPLE["pressureSensors"])
    assert all(0 <= sensor["normalized"] <= 1 for sensor in EXAMPLE["pressureSensors"])
    # Native raw counts must not be silently squeezed into the implemented v1 contract.
    with pytest.raises(ValidationError):
        TelemetryPacket.model_validate(EXAMPLE)


@pytest.mark.parametrize("field", ["pump", "battery", "actuator", "inflation", "command"])
def test_planned_contract_rejects_retired_fields(field):
    packet = deepcopy(EXAMPLE)
    packet[field] = {}
    assert not VALIDATOR.is_valid(packet)
    packet = deepcopy(EXAMPLE)
    packet["system"][field] = {}
    assert not VALIDATOR.is_valid(packet)


def test_planned_contract_requires_four_physical_sensor_pairs():
    packet = deepcopy(EXAMPLE)
    packet["pressureSensors"].pop()
    assert not VALIDATOR.is_valid(packet)
    packet = deepcopy(EXAMPLE)
    packet["pressureSensors"][0]["zone"] = "lower_right"
    assert not VALIDATOR.is_valid(packet)
    packet = deepcopy(EXAMPLE)
    packet["pressureSensors"][0]["unexpected"] = True
    assert not VALIDATOR.is_valid(packet)


@pytest.mark.parametrize("value", [-0.01, 1.01, None])
def test_planned_contract_rejects_invalid_valid_sensor_normalization(value):
    packet = deepcopy(EXAMPLE)
    packet["pressureSensors"][0]["normalized"] = value
    assert not VALIDATOR.is_valid(packet)


def test_planned_contract_allows_explicit_sensor_fault_without_dummy_measurement():
    packet = deepcopy(EXAMPLE)
    packet["pressureSensors"][0].update(status="fault", raw=None, normalized=None)
    packet["system"]["faults"].append("sensor_fault")
    packet["system"]["deviceState"] = "fault"
    VALIDATOR.validate(packet)
    V2TelemetryPacket.model_validate(packet)


def test_planned_contract_clock_provenance_and_data_source():
    packet = deepcopy(EXAMPLE)
    packet["timestampSource"] = "device_utc"
    assert not VALIDATOR.is_valid(packet)
    packet["timestamp"] = "2026-10-06T12:00:00Z"
    VALIDATOR.validate(packet)
    packet["timestamp"] = "2026-10-06T12:00:00"
    assert not VALIDATOR.is_valid(packet)
    packet = deepcopy(EXAMPLE)
    packet["source"] = "hardware"
    assert not VALIDATOR.is_valid(packet)


def test_current_v1_contract_remains_detection_only_and_rejects_planned_version():
    current = json.loads((ROOT / "tests/fixtures/simulated_high_pressure.json").read_text(encoding="utf-8-sig"))
    TelemetryPacket.model_validate(current)
    current["schemaVersion"] = "2.0"
    with pytest.raises(ValidationError, match="v1 detection"):
        TelemetryPacket.model_validate(current)


def test_v2_accepts_valid_pico_edge_prediction_and_rejects_bad_probabilities():
    packet = deepcopy(EXAMPLE)
    packet["source"] = "hardware"
    packet["system"]["mode"] = "hardware"
    packet["system"]["deviceState"] = "elevated_risk"
    packet["onDeviceAi"] = {
        "modelVersion": "groningen-rf-test-v1",
        "featureVersion": "features.v3.1.edge-immobility",
        "riskClass": "HIGH",
        "confidence": 0.6,
        "probabilities": {"LOW": 0.1, "MEDIUM": 0.2, "HIGH": 0.6, "EMERGENCY": 0.1},
    }
    VALIDATOR.validate(packet)
    V2TelemetryPacket.model_validate(packet)
    invalid = deepcopy(packet)
    invalid["onDeviceAi"]["probabilities"]["HIGH"] = 0.2
    invalid["onDeviceAi"]["probabilities"]["LOW"] = 0.1
    with pytest.raises(ValidationError):
        V2TelemetryPacket.model_validate(invalid)
