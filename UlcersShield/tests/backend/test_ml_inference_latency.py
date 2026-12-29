"""Prevent unnecessary model initialization on detection-only/invalid samples."""

import pytest

from backend.app.schemas import SimulationRequest
from backend.app.services import ml_inference
from backend.app.services.ml_inference import MLInferenceService
from backend.app.services.simulation_service import SimulationService


def simulation(scenario="normal"):
    return SimulationService().generate_packets(
        SimulationRequest(samples=1, scenario=scenario), seed=42
    )[0]


@pytest.mark.parametrize("session_id", [None, ""])
def test_unscoped_v1_never_inspects_or_deserializes_a_model(monkeypatch, session_id):
    def forbidden(*args, **kwargs):
        raise AssertionError("Unscoped v1 must not load a model")

    monkeypatch.setattr(ml_inference, "inspect_artifact", forbidden)
    result = MLInferenceService().predict(
        simulation(), "simulation", session_id=session_id
    )
    assert result.status == "unavailable"
    assert result.predicted_risk_level is result.confidence is result.features is None
    assert result.model_name is result.model_version is None
    assert "explicit_session_required" in result.message


@pytest.mark.parametrize("scenario", ["sensor_fault", "communication_failure"])
def test_faulted_session_cannot_initialize_a_model(monkeypatch, scenario):
    def forbidden(*args, **kwargs):
        raise AssertionError("Faulted samples must not load a model")

    monkeypatch.setattr(ml_inference, "inspect_artifact", forbidden)
    result = MLInferenceService().predict(
        simulation(scenario), "simulation", session_id="SOFTWARE-FAULT"
    )
    assert result.status == "unavailable"
    assert result.features is result.predicted_risk_level is result.confidence is None


def test_valid_session_still_checks_artifact_compatibility(monkeypatch):
    calls = []

    def incompatible(path):
        calls.append(path)
        return {
            "message": "Historical model incompatible; final training pending"
        }, None

    monkeypatch.setattr(ml_inference, "inspect_artifact", incompatible)
    result = MLInferenceService().predict(
        simulation(), "simulation", session_id="SOFTWARE-VALID"
    )
    assert len(calls) == 1
    assert result.features is not None
    assert result.status == "unavailable"
    assert result.predicted_risk_level is result.confidence is None
    assert "incompatible" in result.message
