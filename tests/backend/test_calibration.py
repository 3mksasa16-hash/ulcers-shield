import math
from dataclasses import replace
from pathlib import Path

import pytest

from backend.app.services.calibration import (
    EXPERIMENTAL_CALIBRATION_POINTS,
    EXPERIMENTAL_CALIBRATION_VALIDATION,
    CalibrationPoint,
    CalibrationValidationError,
    fit_piecewise_linear_calibration,
    runtime_pressure_metadata,
    validate_calibration_points,
)
from backend.app.services.risk_engine import RuleBasedRiskEngine


def test_experimental_calibration_data_is_preserved_exactly():
    assert [(point.condition, point.mass_kg, point.reference_pressure_kpa, point.mean_adc) for point in EXPERIMENTAL_CALIBRATION_POINTS] == [
        ("light", 0.1, 0.4, 929.7),
        ("medium", 0.2, 0.8, 1080.7),
        ("high", 0.3, 0.12, 1730.7),
    ]
    assert [point.trial_adc for point in EXPERIMENTAL_CALIBRATION_POINTS] == [
        (908.0, 943.0, 938.0),
        (1059.0, 1094.0, 1089.0),
        (1709.0, 1744.0, 1739.0),
    ]
    assert all(point.number_of_trials == 3 for point in EXPERIMENTAL_CALIBRATION_POINTS)


def test_trial_means_match_supplied_means():
    assert [round(point.calculated_mean_adc, 1) for point in EXPERIMENTAL_CALIBRATION_POINTS] == [929.7, 1080.7, 1730.7]
    assert all(point.mean_matches_source for point in EXPERIMENTAL_CALIBRATION_POINTS)


def test_contradictory_pressure_ordering_is_detected():
    validation = EXPERIMENTAL_CALIBRATION_VALIDATION
    assert validation.finite_values is True
    assert validation.means_match is True
    assert validation.adc_ordering_valid is True
    assert validation.pressure_ordering_valid is False
    assert validation.monotonic is False
    assert validation.valid is False
    assert any("non-monotonic" in issue for issue in validation.issues)


def test_contradictory_data_cannot_become_kpa_calibration():
    with pytest.raises(CalibrationValidationError, match="physical kPa calibration is unverified"):
        fit_piecewise_linear_calibration()


def test_validator_detects_duplicate_nonfinite_and_insufficient_data():
    duplicate = validate_calibration_points(
        [
            CalibrationPoint("a", 0.1, 0.1, (10.0, 10.0, 10.0), 10.0, 3),
            CalibrationPoint("b", 0.2, 0.2, (10.0, 10.0, 10.0), 10.0, 3),
            CalibrationPoint("c", 0.3, 0.3, (20.0, 20.0, 20.0), 20.0, 3),
        ]
    )
    assert duplicate.duplicate_adc_values is True
    assert duplicate.valid is False

    nonfinite = validate_calibration_points([replace(EXPERIMENTAL_CALIBRATION_POINTS[0], mean_adc=math.nan)])
    assert nonfinite.finite_values is False
    assert nonfinite.valid is False

    insufficient = validate_calibration_points(EXPERIMENTAL_CALIBRATION_POINTS[:2])
    assert insufficient.point_count == 2
    assert insufficient.valid is False


def test_runtime_pressure_metadata_remains_normalized_and_unverified():
    metadata = runtime_pressure_metadata()
    assert metadata["unit"] == "normalized"
    assert metadata["calibrated"] is False
    assert metadata["calibrationStatus"] == "unverified"
    assert metadata["experimentalDataAvailable"] is True


def test_risk_engine_thresholds_remain_normalized():
    risk_engine = RuleBasedRiskEngine()
    assert (risk_engine.warning, risk_engine.high, risk_engine.critical) == (0.65, 0.8, 0.9)


def test_dashboard_uses_normalized_pressure_wording():
    dashboard_map = Path("dashboard/src/components/pressure/PhysicalPressureMap.tsx").read_text(encoding="utf-8")
    assert "normalized pressure" in dashboard_map.lower()
    assert "not kPa" in dashboard_map
