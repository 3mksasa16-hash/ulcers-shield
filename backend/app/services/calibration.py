from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path


CALIBRATION_DATA_PATH = Path(__file__).resolve().parents[3] / "config" / "calibration_data.json"
MIN_CALIBRATION_POINTS = 3


@dataclass(frozen=True)
class CalibrationPoint:
    condition: str
    mass_kg: float
    reference_pressure_kpa: float
    trial_adc: tuple[float, ...]
    mean_adc: float
    number_of_trials: int

    @property
    def calculated_mean_adc(self) -> float:
        return sum(self.trial_adc) / len(self.trial_adc) if self.trial_adc else float("nan")

    @property
    def mean_matches_source(self) -> bool:
        return math.isclose(self.calculated_mean_adc, self.mean_adc, rel_tol=0.0, abs_tol=0.05)


@dataclass(frozen=True)
class CalibrationValidation:
    valid: bool
    point_count: int
    means_match: bool
    adc_ordering_valid: bool
    pressure_ordering_valid: bool
    monotonic: bool
    duplicate_adc_values: bool
    finite_values: bool
    issues: tuple[str, ...]


class CalibrationValidationError(ValueError):
    pass


def _load_points() -> tuple[CalibrationPoint, ...]:
    with CALIBRATION_DATA_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    number_of_trials = int(data["number_of_trials"])
    return tuple(
        CalibrationPoint(
            condition=str(point["condition"]),
            mass_kg=float(point["mass_kg"]),
            reference_pressure_kpa=float(point["reference_pressure_kpa"]),
            trial_adc=tuple(float(value) for value in point["trial_adc"]),
            mean_adc=float(point["mean_adc"]),
            number_of_trials=number_of_trials,
        )
        for point in data["points"]
    )


EXPERIMENTAL_CALIBRATION_POINTS = _load_points()


def validate_calibration_points(points: tuple[CalibrationPoint, ...] | list[CalibrationPoint] = EXPERIMENTAL_CALIBRATION_POINTS) -> CalibrationValidation:
    normalized_points = tuple(points)
    issues: list[str] = []
    finite_values = all(
        math.isfinite(value)
        for point in normalized_points
        for value in (*point.trial_adc, point.mean_adc, point.mass_kg, point.reference_pressure_kpa)
    )
    if not finite_values:
        issues.append("calibration values must be finite")

    if len(normalized_points) < MIN_CALIBRATION_POINTS:
        issues.append(f"at least {MIN_CALIBRATION_POINTS} calibration points are required")

    means_match = all(point.mean_matches_source for point in normalized_points)
    if not means_match:
        issues.append("supplied mean ADC does not match the mean of its trials")

    adc_values = [point.mean_adc for point in normalized_points]
    pressure_values = [point.reference_pressure_kpa for point in normalized_points]
    duplicate_adc_values = len(set(adc_values)) != len(adc_values)
    if duplicate_adc_values:
        issues.append("duplicate mean ADC values are not allowed")

    adc_ordering_valid = all(left < right for left, right in zip(adc_values, adc_values[1:]))
    if not adc_ordering_valid:
        issues.append("mean ADC values must be strictly increasing in the supplied calibration order")

    pressure_ordering_valid = all(left < right for left, right in zip(pressure_values, pressure_values[1:]))
    if not pressure_ordering_valid:
        issues.append("reference pressure values are not strictly increasing in the supplied calibration order")

    monotonic = adc_ordering_valid and pressure_ordering_valid
    if not monotonic:
        issues.append("ADC-to-pressure relationship is non-monotonic")

    return CalibrationValidation(
        valid=finite_values and len(normalized_points) >= MIN_CALIBRATION_POINTS and means_match and not duplicate_adc_values and monotonic,
        point_count=len(normalized_points),
        means_match=means_match,
        adc_ordering_valid=adc_ordering_valid,
        pressure_ordering_valid=pressure_ordering_valid,
        monotonic=monotonic,
        duplicate_adc_values=duplicate_adc_values,
        finite_values=finite_values,
        issues=tuple(issues),
    )


EXPERIMENTAL_CALIBRATION_VALIDATION = validate_calibration_points()


@dataclass(frozen=True)
class PiecewiseLinearCalibration:
    points: tuple[CalibrationPoint, ...]

    def pressure_kpa(self, adc: float) -> float:
        if not math.isfinite(adc):
            raise ValueError("ADC value must be finite")
        ordered = sorted(self.points, key=lambda point: point.mean_adc)
        if adc <= ordered[0].mean_adc:
            return ordered[0].reference_pressure_kpa
        if adc >= ordered[-1].mean_adc:
            return ordered[-1].reference_pressure_kpa
        for left, right in zip(ordered, ordered[1:]):
            if left.mean_adc <= adc <= right.mean_adc:
                fraction = (adc - left.mean_adc) / (right.mean_adc - left.mean_adc)
                return left.reference_pressure_kpa + fraction * (right.reference_pressure_kpa - left.reference_pressure_kpa)
        raise ValueError("ADC value is outside the calibration range")


def fit_piecewise_linear_calibration(points: tuple[CalibrationPoint, ...] | list[CalibrationPoint] = EXPERIMENTAL_CALIBRATION_POINTS) -> PiecewiseLinearCalibration:
    validation = validate_calibration_points(points)
    if not validation.valid:
        raise CalibrationValidationError(
            "physical kPa calibration is unverified: " + "; ".join(validation.issues)
        )
    return PiecewiseLinearCalibration(tuple(points))


def runtime_pressure_metadata() -> dict[str, object]:
    return {
        "unit": "normalized",
        "calibrated": False,
        "calibrationStatus": "unverified",
        "experimentalDataAvailable": True,
        "referenceDataset": "velostat_reference_experiment_2026",
        "sensorScope": "shared/reference experimental calibration dataset; not sensor-specific",
    }
