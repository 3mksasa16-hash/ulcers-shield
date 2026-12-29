from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from backend.app.schemas import SimulationRequest, TelemetryPacket


class SimulationService:
    def generate_packets(self, request: SimulationRequest, *, seed: int | None = None, start_time: datetime | None = None) -> list[TelemetryPacket]:
        packets: list[TelemetryPacket] = []
        start_time = start_time or datetime.now(timezone.utc)
        rng = random.Random(seed) if seed is not None else random
        scenario = (request.scenario or "").strip().lower()
        if request.high_pressure and not scenario:
            scenario = "high_pressure"
        elif request.high_temperature and not scenario:
            scenario = "high_temperature"
        elif not scenario:
            scenario = "normal"

        for sequence in range(request.samples):
            base_values = self._pressure_profile(scenario, sequence, request.samples)
            sensors = []
            for index, zone in enumerate(["upper_left", "upper_right", "lower_left", "lower_right"]):
                value = max(0.0, min(1.0, base_values[index] + rng.uniform(-0.025, 0.025)))
                status = "fault" if scenario == "sensor_fault" and index == 2 else "high" if value >= 0.8 else "normal"
                sensors.append({"sensorId": f"P{index + 1}", "zone": zone, "raw": int(value * 4095), "filtered": round(value, 3), "status": status})

            high_temperature = request.high_temperature or scenario == "high_temperature"
            faults = self._faults_for_scenario(scenario)
            temp = 35.2 if high_temperature else 27.0 + rng.uniform(-1.0, 1.0)

            packets.append(
                TelemetryPacket(
                    deviceId=request.device_id,
                    timestamp=start_time + timedelta(seconds=sequence * 10),
                    sequenceNumber=sequence,
                    pressureSensors=sensors,
                    temperature={"available": True, "celsius": round(temp, 2)},
                    system={"deviceState": "safe" if faults else "monitoring", "wifiRssi": -78 if scenario == "communication_failure" else -55, "uptimeSeconds": 100 + sequence, "faults": faults, "mode": "SIMULATION"},
                )
            )
        return packets

    def _pressure_profile(self, scenario: str, sequence: int, samples: int) -> list[float]:
        profiles = {
            "normal": [0.42, 0.48, 0.51, 0.46],
            "elevated_pressure": [0.66, 0.61, 0.68, 0.57],
            "high_pressure": [0.86, 0.78, 0.91, 0.65],
            "prolonged_high_pressure": [0.84, 0.82, 0.88, 0.79],
            "high_temperature": [0.5, 0.52, 0.48, 0.51],
            "sensor_fault": [0.55, 0.5, 0.0, 0.49],
            "communication_failure": [0.5, 0.52, 0.48, 0.51],
            "emergency": [0.93, 0.88, 0.95, 0.87],
        }
        if scenario == "increasing_pressure":
            denominator = max(1, samples - 1)
            step = sequence / denominator
            return [0.42 + step * 0.43, 0.45 + step * 0.33, 0.5 + step * 0.35, 0.44 + step * 0.28]
        if scenario == "pressure_recovery":
            denominator = max(1, samples - 1)
            step = sequence / denominator
            return [0.9 - step * 0.42, 0.84 - step * 0.34, 0.88 - step * 0.36, 0.75 - step * 0.28]
        return profiles.get(scenario, profiles["normal"])

    def _faults_for_scenario(self, scenario: str) -> list[str]:
        if scenario == "sensor_fault":
            return ["sensor_fault"]
        if scenario == "communication_failure":
            return ["communication_degraded"]
        return []
