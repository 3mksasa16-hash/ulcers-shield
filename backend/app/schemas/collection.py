"""Strict v2 collection boundary. No ADC or normalization is selected here."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    field_validator,
    model_validator,
)

SENSOR_LOCATIONS = (
    ("P1", "upper_left"),
    ("P2", "upper_right"),
    ("P3", "lower_left"),
    ("P4", "lower_right"),
)
MAX_SEQUENCE = 2**63 - 1


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ADCDeclaration(StrictContract):
    model: Literal["ADS1115", "RP2040", "SIMULATED_ADC", "unconfigured"]
    resolutionBits: StrictInt | None = Field(ge=1, le=32)
    encoding: Literal["unsigned", "twos_complement"] | None
    rawMin: StrictInt | None
    rawMax: StrictInt | None

    @model_validator(mode="after")
    def validate_profile(self):
        values = (self.resolutionBits, self.encoding, self.rawMin, self.rawMax)
        if self.model == "unconfigured":
            if any(value is not None for value in values):
                raise ValueError(
                    "unconfigured ADC requires null resolution, encoding and bounds"
                )
            return self
        if any(value is None for value in values):
            raise ValueError("configured ADC requires resolution, encoding and bounds")
        bits = self.resolutionBits
        expected = (
            (0, 2**bits - 1)
            if self.encoding == "unsigned"
            else (-(2 ** (bits - 1)), 2 ** (bits - 1) - 1)
        )
        if (self.rawMin, self.rawMax) != expected:
            raise ValueError(
                "ADC bounds must match the declared resolution and encoding"
            )
        if self.model == "ADS1115" and values != (16, "twos_complement", -32768, 32767):
            raise ValueError(
                "ADS1115 requires native signed 16-bit codes (-32768..32767)"
            )
        if self.model == "RP2040" and values != (12, "unsigned", 0, 4095):
            raise ValueError(
                "RP2040 requires native unsigned 12-bit codes (0..4095), not read_u16 scaling"
            )
        return self


class SensorLocation(StrictContract):
    sensorId: str
    zone: str


def check_locations(sensors):
    if tuple((sensor.sensorId, sensor.zone) for sensor in sensors) != SENSOR_LOCATIONS:
        raise ValueError(
            "Exactly P1/upper_left, P2/upper_right, P3/lower_left, P4/lower_right in order are required"
        )
    return sensors


class V2PressureSensor(SensorLocation):
    raw: StrictInt | None
    normalized: float | None = Field(ge=0, le=1, strict=True)
    status: Literal["normal", "high", "fault"]

    @model_validator(mode="after")
    def validate_reading(self):
        if self.status == "fault":
            if self.normalized is not None:
                raise ValueError("Faulted sensors require null normalized readings")
        elif self.raw is None or self.normalized is None:
            raise ValueError("Valid sensors require raw and normalized readings")
        return self

    @property
    def value(self) -> float:
        return self.normalized if self.normalized is not None else 0.0


class V2Environment(StrictContract):
    available: StrictBool
    celsius: float | None = Field(default=None, ge=-40, le=125, strict=True)
    humidityPercent: float | None = Field(default=None, ge=0, le=100, strict=True)

    @model_validator(mode="after")
    def validate_availability(self):
        if not self.available and (
            self.celsius is not None or self.humidityPercent is not None
        ):
            raise ValueError("Unavailable environment must not carry measurements")
        if self.available and self.celsius is None and self.humidityPercent is None:
            raise ValueError("Available environment requires at least one reading")
        return self


class V2System(StrictContract):
    deviceState: Literal["booting", "monitoring", "elevated_risk", "fault", "offline"]
    mode: Literal["hardware", "simulation"]
    faults: list[
        Literal[
            "sensor_fault",
            "adc_fault",
            "environment_unavailable",
            "communication_degraded",
            "clock_unsynced",
        ]
    ]
    uptimeSeconds: StrictInt = Field(ge=0, le=MAX_SEQUENCE)
    connectionStatus: Literal["connected", "retrying", "offline"]
    wifiRssi: StrictInt | None = Field(default=None, ge=-127, le=0)

    @field_validator("faults")
    @classmethod
    def unique_faults(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("Faults must be unique")
        return values


class OnDeviceAIPrediction(StrictContract):
    modelVersion: str = Field(min_length=1, max_length=96)
    featureVersion: Literal["features.v3.1.edge-immobility"]
    riskClass: Literal["LOW", "MEDIUM", "HIGH", "EMERGENCY"]
    confidence: float = Field(ge=0, le=1, strict=True)
    probabilities: dict[str, float]

    @model_validator(mode="after")
    def valid_probability_distribution(self):
        required = {"LOW", "MEDIUM", "HIGH", "EMERGENCY"}
        if set(self.probabilities) != required:
            raise ValueError("On-device AI probabilities must include all four classes")
        if any(value < 0 or value > 1 for value in self.probabilities.values()):
            raise ValueError("On-device AI probabilities must be in [0, 1]")
        if abs(sum(self.probabilities.values()) - 1.0) > 0.02:
            raise ValueError("On-device AI probabilities must sum to one")
        maximum = max(self.probabilities.values())
        if abs(self.confidence - maximum) > 0.02 or self.probabilities[self.riskClass] < maximum - 0.02:
            raise ValueError("AI class/confidence must match the maximum class probability")
        return self


class V2TelemetryPacket(StrictContract):
    schemaVersion: Literal["2.0"]
    packetType: Literal["telemetry"]
    deviceId: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")
    bootId: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")
    timestamp: datetime | None
    timestampSource: Literal["device_utc", "backend_receipt"]
    sequenceNumber: StrictInt = Field(ge=0, le=MAX_SEQUENCE)
    source: Literal["hardware", "simulation"]
    pressureUnit: Literal["normalized"]
    adc: ADCDeclaration
    pressureSensors: list[V2PressureSensor] = Field(min_length=4, max_length=4)
    temperature: V2Environment | None = None
    onDeviceAi: OnDeviceAIPrediction | None = None
    system: V2System

    @field_validator("timestamp", mode="before")
    @classmethod
    def utc_string_only(cls, value):
        if value is not None and (
            not isinstance(value, str)
            or not value.endswith(("Z", "z", "+00:00"))
            or "T" not in value.upper()
        ):
            raise ValueError("timestamp must be an RFC3339 UTC string or null")
        return value

    @field_validator("pressureSensors")
    @classmethod
    def locations(cls, values):
        return check_locations(values)

    @model_validator(mode="after")
    def consistent_packet(self):
        if self.timestamp is None:
            if (
                self.timestampSource != "backend_receipt"
                or "clock_unsynced" not in self.system.faults
            ):
                raise ValueError(
                    "Null timestamp requires backend_receipt and clock_unsynced"
                )
        elif (
            self.timestampSource != "device_utc"
            or self.timestamp.utcoffset() != timedelta(0)
        ):
            raise ValueError("UTC timestamp requires device_utc provenance")
        if self.system.mode != self.source:
            raise ValueError("source and system.mode must agree")
        if self.onDeviceAi is not None:
            if self.source != "hardware":
                raise ValueError("On-device model predictions require hardware telemetry")
            elevated = self.onDeviceAi.riskClass in ("HIGH", "EMERGENCY")
            if elevated != (self.system.deviceState == "elevated_risk"):
                raise ValueError("deviceState must reflect the on-device risk class")
        if self.source == "hardware" and self.adc.model == "SIMULATED_ADC":
            raise ValueError("SIMULATED_ADC cannot be declared as hardware")
        faults = [sensor for sensor in self.pressureSensors if sensor.status == "fault"]
        if faults and (
            self.system.deviceState != "fault"
            or not {"sensor_fault", "adc_fault"}.intersection(self.system.faults)
        ):
            raise ValueError(
                "Sensor faults require deviceState=fault and sensor_fault or adc_fault"
            )
        if self.adc.model == "unconfigured":
            if (
                len(faults) != 4
                or any(sensor.raw is not None for sensor in faults)
                or "adc_fault" not in self.system.faults
            ):
                raise ValueError(
                    "Unconfigured ADC requires four null fault readings and adc_fault"
                )
        else:
            for sensor in self.pressureSensors:
                if (
                    sensor.raw is not None
                    and not self.adc.rawMin <= sensor.raw <= self.adc.rawMax
                ):
                    raise ValueError(
                        f"{sensor.sensorId} raw reading outside declared ADC bounds"
                    )
        return self


class SamplingRate(StrictContract):
    acquisition_hz: float = Field(gt=0, le=10000, strict=True)
    telemetry_hz: float = Field(gt=0, le=10000, strict=True)

    @model_validator(mode="after")
    def rate_order(self):
        if self.telemetry_hz > self.acquisition_hz:
            raise ValueError("telemetry_hz cannot exceed acquisition_hz")
        return self


class SensorConfiguration(StrictContract):
    adc: ADCDeclaration
    sensors: list[SensorLocation] = Field(min_length=4, max_length=4)
    normalization_id: str = Field(min_length=1, max_length=128)
    normalization_description: str = Field(min_length=1, max_length=2000)
    firmware_version: str | None = Field(default=None, max_length=128)

    @field_validator("sensors")
    @classmethod
    def locations(cls, values):
        return check_locations(values)


class SessionCreate(StrictContract):
    device_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")
    condition: Literal[
        "normal", "elevated", "high", "prolonged", "increasing", "recovery"
    ]
    sampling_rate: SamplingRate
    sensor_configuration: SensorConfiguration
    source: Literal["hardware", "simulation"]
    notes: str = Field(default="", max_length=10000)

    @model_validator(mode="after")
    def source_profile(self):
        if (
            self.source == "hardware"
            and self.sensor_configuration.adc.model == "SIMULATED_ADC"
        ):
            raise ValueError("SIMULATED_ADC cannot be used in a hardware session")
        return self


class SessionNote(StrictContract):
    notes: str = Field(min_length=1, max_length=10000)


class SampleQuality(StrictContract):
    usable: StrictBool
    reason: str = Field(min_length=1, max_length=2000)
