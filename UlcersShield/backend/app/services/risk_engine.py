from __future__ import annotations

from statistics import mean, pstdev
from typing import Protocol

from backend.app.core.config import get_thresholds
from backend.app.schemas import PressureSensorPacket, RiskLevel


class RiskModel(Protocol):
    def score(self, sensors: list[PressureSensorPacket], temperature_c: float | None, faults: list[str]) -> dict[str, float | str]:
        ...


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


class RuleBasedRiskEngine:
    def __init__(self) -> None:
        thresholds = get_thresholds()
        pressure = thresholds.get("pressure", {})
        temperature = thresholds.get("temperature", {})
        self.warning = float(pressure.get("warningThreshold", 0.65))
        self.high = float(pressure.get("highThreshold", 0.8))
        self.critical = float(pressure.get("criticalThreshold", 0.9))
        self.temp_warning = float(temperature.get("warningCelsius", 30.0))
        self.temp_critical = float(temperature.get("criticalCelsius", 34.0))

    def score(self, sensors: list[PressureSensorPacket], temperature_c: float | None, faults: list[str]) -> dict[str, float | str]:
        valid = [sensor.value for sensor in sensors if sensor.status != "fault"]
        if not valid or faults:
            return {
                "pressureScore": 0.0,
                "pressureDurationScore": 0.0,
                "temperatureScore": 0.0,
                "movementScore": 0.0,
                "pressureTrendScore": 0.0,
                "pressureDistributionScore": 0.0,
                "overallRiskScore": 1.0 if faults else 0.0,
                "riskLevel": RiskLevel.emergency.value if faults else RiskLevel.low.value,
            }
        peak = max(valid)
        pressure_score = clamp((peak - self.warning) / max(0.01, 1.0 - self.warning)) if peak >= self.warning else clamp(peak / self.warning * 0.45)
        distribution_score = clamp(pstdev(valid) * 1.8) if len(valid) > 1 else 0.0
        movement_score = clamp(1.0 - (max(valid) - min(valid))) if len(valid) > 1 else 0.5
        temperature_score = 0.0
        if temperature_c is not None:
            if temperature_c >= self.temp_critical:
                temperature_score = 1.0
            elif temperature_c >= self.temp_warning:
                temperature_score = clamp((temperature_c - self.temp_warning) / max(0.1, self.temp_critical - self.temp_warning))
        duration_score = pressure_score if peak >= self.high else pressure_score * 0.5
        trend_score = clamp(mean(valid) * 0.35 + pressure_score * 0.65)
        overall = clamp(
            pressure_score * 0.38
            + duration_score * 0.22
            + temperature_score * 0.12
            + movement_score * 0.10
            + trend_score * 0.10
            + distribution_score * 0.08
        )
        level = RiskLevel.low.value
        if overall >= 0.85 or peak >= self.critical:
            level = RiskLevel.emergency.value
        elif overall >= 0.65 or peak >= self.high:
            level = RiskLevel.high.value
        elif overall >= 0.4 or peak >= self.warning:
            level = RiskLevel.medium.value
        return {
            "pressureScore": round(pressure_score, 3),
            "pressureDurationScore": round(duration_score, 3),
            "temperatureScore": round(temperature_score, 3),
            "movementScore": round(movement_score, 3),
            "pressureTrendScore": round(trend_score, 3),
            "pressureDistributionScore": round(distribution_score, 3),
            "overallRiskScore": round(overall, 3),
            "riskLevel": level,
        }


