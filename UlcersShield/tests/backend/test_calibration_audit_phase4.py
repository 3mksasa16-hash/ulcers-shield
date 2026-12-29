"""Dimensional arithmetic with software examples, not physical calibration trials."""

import math

import pytest

from backend.app.services.calibration_audit import (
    pressure_from_load,
    pressure_standard_uncertainty,
    repeatability_statistics,
)


@pytest.mark.parametrize(
    "mass,force,pa,kpa",
    [
        (0.1, 0.981, 392.4, 0.3924),
        (0.2, 1.962, 784.8, 0.7848),
        (0.3, 2.943, 1177.2, 1.1772),
    ],
)
def test_documented_area_unit_conversions(mass, force, pa, kpa):
    result = pressure_from_load(mass, 25)
    assert result["area_m2"] == pytest.approx(0.0025)
    assert result["force_n"] == pytest.approx(force)
    assert result["pressure_pa"] == pytest.approx(pa)
    assert result["pressure_kpa"] == pytest.approx(kpa)
    assert "not_physically_verified" in result["evidence_status"]


def test_decimal_conflict_and_zero_are_not_a_calibration_fix():
    assert pressure_from_load(0.3, 25, 10)["pressure_kpa"] == pytest.approx(1.2)
    assert pressure_from_load(0.3, 245.25)["pressure_kpa"] == pytest.approx(0.12)
    assert pressure_from_load(0.3, 250)["pressure_kpa"] == pytest.approx(0.11772)
    assert pressure_from_load(0, 25)["pressure_kpa"] == 0


@pytest.mark.parametrize(
    "args",
    [(-0.1, 25), (0.1, 0), (0.1, -25), (math.nan, 25), (0.1, math.inf), (0.1, 25, 0)],
)
def test_invalid_units_inputs_rejected(args):
    with pytest.raises(ValueError):
        pressure_from_load(*args)


def test_uncertainty_includes_area_conversion_and_zero_load():
    p = pressure_from_load(0.1, 25)["pressure_kpa"]
    assert pressure_standard_uncertainty(0.1, 25, 0.001, 0.25) == pytest.approx(
        p * math.sqrt(0.01**2 + 0.01**2)
    )
    assert pressure_standard_uncertainty(0, 25, 0.001, 0.25) == pytest.approx(0.003924)
    with pytest.raises(ValueError):
        pressure_standard_uncertainty(0.1, 25, -0.001, 0.25)


def test_repeatability_uses_independent_baseline_adjusted_means():
    result = repeatability_statistics([99, 100, 101, 100, 100])
    assert result["applications"] == 5
    assert result["range_percent_of_mean"] == 2
    assert result["sample_sd_counts"] == pytest.approx(math.sqrt(0.5))
    assert result["cv_percent"] == pytest.approx(math.sqrt(0.5))
    assert "passed" not in result
    for values in ([0, 0], [1], [math.inf, 1], [-1, -2]):
        with pytest.raises(ValueError):
            repeatability_statistics(values)
