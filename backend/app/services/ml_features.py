from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import pairwise
from math import isfinite, nan
from statistics import mean, pvariance
from typing import Any, ClassVar

FEATURE_VERSION = "features.v3.causal-session-time"
TEMPORAL_WINDOW_SECONDS = 300.0
MAX_CONTIGUOUS_GAP_SECONDS = 30.0
ELEVATED_PRESSURE_THRESHOLD = 0.65
HIGH_PRESSURE_THRESHOLD = 0.8
SENSOR_LOCATIONS = (
    ("P1", "upper_left"),
    ("P2", "upper_right"),
    ("P3", "lower_left"),
    ("P4", "lower_right"),
)


@dataclass(frozen=True)
class TelemetryFeatureSample:
    timestamp: datetime | None
    sensors: list[Any]
    temperature: Any
    device_id: str
    session_id: str
    source: str
    sequence_number: int | None
    sample_id: str
    quality_approved: bool = True
    faults: tuple[str, ...] = ()


@dataclass(frozen=True)
class FeatureWindow:
    current: TelemetryFeatureSample
    history: list[TelemetryFeatureSample] = field(default_factory=list)
    episode_start_sample: TelemetryFeatureSample | None = None


def timestamp_seconds(timestamp):
    if (
        not isinstance(timestamp, datetime)
        or timestamp.tzinfo is None
        or timestamp.utcoffset() is None
    ):
        return None
    try:
        value = timestamp.astimezone(timezone.utc).timestamp()
        return value if isfinite(value) else None
    except (ValueError, OSError, OverflowError):
        return None


def pressure_values(sample):
    by_location = {}
    for sensor in sample.sensors:
        location = (sensor.sensorId, sensor.zone)
        if (
            location in by_location
            or sensor.status not in ("normal", "high")
        ):
            return None
        value = getattr(sensor, "filtered", None)
        if value is None:
            value = getattr(sensor, "normalized", None)
        if value is None or not isfinite(value) or not 0 <= value <= 1:
            return None
        by_location[location] = float(value)
    if set(by_location) != set(SENSOR_LOCATIONS):
        return None
    return [by_location[key] for key in SENSOR_LOCATIONS]


def valid_sample(sample):
    return (
        sample.quality_approved is True
        and not sample.faults
        and bool(sample.device_id)
        and bool(sample.session_id)
        and sample.source in ("simulation", "hardware")
        and bool(sample.sample_id)
        and type(sample.sequence_number) is int
        and sample.sequence_number >= 0
        and timestamp_seconds(sample.timestamp) is not None
        and pressure_values(sample) is not None
    )


def scope(sample):
    return sample.source, sample.device_id, sample.session_id


def environment_value(sample, field):
    env = sample.temperature
    value = getattr(env, field, None) if env is not None and env.available else None
    lower, upper = (-40, 125) if field == "celsius" else (0, 100)
    return (
        float(value)
        if value is not None and isfinite(value) and lower <= value <= upper
        else None
    )


class FeatureExtractor:
    feature_names: ClassVar[list[str]] = [
        "sensor_1",
        "sensor_2",
        "sensor_3",
        "sensor_4",
        "temperature",
        "humidity",
        "pressure_mean",
        "pressure_max",
        "pressure_min",
        "pressure_range",
        "pressure_variance",
        "pressure_std",
        "pressure_imbalance",
        "pressure_distribution",
        "hotspot_count",
        "center_estimate",
        "horizontal_gradient",
        "vertical_gradient",
        "pressure_change_rate",
        "pressure_duration",
        "time_above_elevated",
        "time_above_high",
        "temperature_change_rate",
        "rolling_mean",
        "rolling_max",
        "rolling_variance",
        "temperature_available",
        "humidity_available",
        "temporal_support_seconds",
        "window_sample_count",
    ]

    def extract(self, window: FeatureWindow):
        current = window.current
        if not valid_sample(current):
            raise ValueError(
                "Features require a quality-approved, timestamped four-sensor sample with device/session/source/sequence provenance"
            )
        now = timestamp_seconds(current.timestamp)
        # Keep invalid/missing observations as barriers rather than bridging them.
        earlier = [
            s
            for s in window.history
            if scope(s) == scope(current)
            and type(s.sequence_number) is int
            and s.sequence_number < current.sequence_number
            and (
                timestamp_seconds(s.timestamp) is None
                or timestamp_seconds(s.timestamp) < now
            )
        ]
        earlier.sort(key=lambda s: s.sequence_number)
        sequence = []
        seen = set()
        for item in [*earlier, current]:
            if item.sequence_number in seen:
                sequence = []
                continue
            seen.add(item.sequence_number)
            if not valid_sample(item):
                sequence = []
                continue
            if sequence and not self.contiguous(sequence[-1], item):
                sequence = []
            sequence.append(item)
        values = pressure_values(current)
        m, q, low = mean(values), max(values), min(values)
        variance = pvariance(values)
        std = variance**0.5
        temperature = environment_value(current, "celsius")
        humidity = environment_value(current, "humidityPercent")
        cutoff = now - TEMPORAL_WINDOW_SECONDS
        rolling = [s for s in sequence if timestamp_seconds(s.timestamp) >= cutoff]
        means = [mean(pressure_values(s)) for s in rolling]
        previous = sequence[-2] if len(sequence) > 1 else None
        delta = now - timestamp_seconds(previous.timestamp) if previous else None
        rate = (m - mean(pressure_values(previous))) / delta if previous else None
        previous_temperature = (
            environment_value(previous, "celsius") if previous else None
        )
        temperature_rate = (
            (temperature - previous_temperature) / delta
            if temperature is not None and previous_temperature is not None
            else None
        )
        totals = {ELEVATED_PRESSURE_THRESHOLD: 0.0, HIGH_PRESSURE_THRESHOLD: 0.0}
        support = 0.0
        for before, after in pairwise(sequence):
            dt = max(
                0.0,
                timestamp_seconds(after.timestamp)
                - max(cutoff, timestamp_seconds(before.timestamp)),
            )
            support += dt
            for threshold in totals:
                if (
                    max(pressure_values(before)) >= threshold
                    and max(pressure_values(after)) >= threshold
                ):
                    totals[threshold] += dt
        start = current.timestamp if q >= ELEVATED_PRESSURE_THRESHOLD else None
        if start:
            for before, after in reversed(list(pairwise(sequence))):
                if (
                    max(pressure_values(before)) < ELEVATED_PRESSURE_THRESHOLD
                    or max(pressure_values(after)) < ELEVATED_PRESSURE_THRESHOLD
                ):
                    break
                start = before.timestamp
            # Stream retains the observed onset even when older rolling rows expire.
            origin = window.episode_start_sample
            if (
                origin is not None
                and valid_sample(origin)
                and scope(origin) == scope(current)
                and origin.sequence_number <= current.sequence_number
            ):
                onset = timestamp_seconds(origin.timestamp)
                if onset <= timestamp_seconds(start):
                    start = origin.timestamp
        duration = now - timestamp_seconds(start) if start else 0.0
        provenance = [s.sample_id for s in sequence]
        if (
            start
            and window.episode_start_sample is not None
            and scope(window.episode_start_sample) == scope(current)
            and start == window.episode_start_sample.timestamp
        ):
            provenance = list(
                dict.fromkeys([window.episode_start_sample.sample_id, *provenance])
            )
        return {
            "feature_version": FEATURE_VERSION,
            "timestamp": current.timestamp.isoformat(),
            "device_id": current.device_id,
            "session_id": current.session_id,
            "source": current.source,
            "sample_id": current.sample_id,
            "sequence_number": current.sequence_number,
            **{f"sensor_{i}": v for i, v in enumerate(values, 1)},
            "temperature": temperature,
            "humidity": humidity,
            "pressure_mean": m,
            "pressure_max": q,
            "pressure_min": low,
            "pressure_range": q - low,
            "pressure_variance": variance,
            "pressure_std": std,
            "pressure_imbalance": q - low,
            "pressure_distribution": std,
            "hotspot_count": float(sum(v >= HIGH_PRESSURE_THRESHOLD for v in values)),
            "center_estimate": m,
            "horizontal_gradient": abs(
                (values[0] + values[2] - values[1] - values[3]) / 2
            ),
            "vertical_gradient": abs(
                (values[0] + values[1] - values[2] - values[3]) / 2
            ),
            "pressure_change_rate": rate,
            "pressure_duration": duration,
            "time_above_elevated": totals[ELEVATED_PRESSURE_THRESHOLD],
            "time_above_high": totals[HIGH_PRESSURE_THRESHOLD],
            "temperature_change_rate": temperature_rate,
            "rolling_mean": mean(means),
            "rolling_max": max(max(pressure_values(s)) for s in rolling),
            "rolling_variance": pvariance(means),
            "temperature_available": float(temperature is not None),
            "humidity_available": float(humidity is not None),
            "temporal_support_seconds": support,
            "window_sample_count": float(len(rolling)),
            "window_sample_ids": provenance,
        }

    @staticmethod
    def contiguous(before, after):
        dt = timestamp_seconds(after.timestamp) - timestamp_seconds(before.timestamp)
        return (
            after.sequence_number == before.sequence_number + 1
            and 0 < dt <= MAX_CONTIGUOUS_GAP_SECONDS
        )

    def vector(self, features):
        if any(name not in features for name in self.feature_names):
            raise ValueError(
                "Complete versioned feature schema required; missing columns cannot default to zero"
            )
        result = []
        for name in self.feature_names:
            value = features[name]
            if value is None or value == "":
                result.append(nan)
            else:
                value = float(value)
                if not isfinite(value):
                    raise ValueError(
                        "Non-finite feature value; use explicit missingness instead"
                    )
                result.append(value)
        return result


@dataclass
class _StreamState:
    history: deque = field(default_factory=deque)
    last_sequence: int | None = None
    last_timestamp: float | None = None
    episode_start: TelemetryFeatureSample | None = None


class TemporalFeatureStream:
    """Same arrival policy and arithmetic for offline preparation and inference."""

    def __init__(self):
        self.extractor = FeatureExtractor()
        self._states = {}

    def clear(self, device_id=None):
        self._states = {
            key: state
            for key, state in self._states.items()
            if device_id is not None and key[1] != device_id
        }

    def push(self, sample):
        if (
            not sample.device_id
            or not sample.session_id
            or sample.source not in ("simulation", "hardware")
        ):
            return None, "missing_or_unsupported_scope"
        state = self._states.setdefault(scope(sample), _StreamState())
        seq, now = sample.sequence_number, timestamp_seconds(sample.timestamp)
        if type(seq) is not int or seq < 0:
            state.history.clear()
            state.episode_start = None
            return None, "sequence_unavailable"
        if state.last_sequence is not None and seq <= state.last_sequence:
            return None, "duplicate_or_late_sequence"  # Never mutate accepted history.
        if (
            now is not None
            and state.last_timestamp is not None
            and now <= state.last_timestamp
        ):
            return None, "duplicate_or_late_timestamp"
        state.last_sequence = seq
        if now is not None:
            state.last_timestamp = now
        if not valid_sample(sample):
            state.history.clear()
            state.episode_start = None
            return None, "invalid_or_flagged_sample"
        reset = None
        previous = state.history[-1] if state.history else None
        if previous is not None and not self.extractor.contiguous(previous, sample):
            reset = (
                "sequence_gap" if seq != previous.sequence_number + 1 else "long_gap"
            )
            state.history.clear()
            state.episode_start = None
            previous = None
        above = max(pressure_values(sample)) >= ELEVATED_PRESSURE_THRESHOLD
        if not above:
            state.episode_start = None
        elif (
            previous is None
            or max(pressure_values(previous)) < ELEVATED_PRESSURE_THRESHOLD
        ):
            state.episode_start = sample
        # Retain one predecessor at the rolling boundary for clipped interval evidence.
        cutoff = now - TEMPORAL_WINDOW_SECONDS
        while (
            len(state.history) > 1
            and timestamp_seconds(state.history[1].timestamp) < cutoff
        ):
            state.history.popleft()
        features = self.extractor.extract(
            FeatureWindow(sample, list(state.history), state.episode_start)
        )
        state.history.append(sample)
        features["temporal_reset_reason"] = reset or (
            "session_start" if previous is None else ""
        )
        return features, "accepted"
