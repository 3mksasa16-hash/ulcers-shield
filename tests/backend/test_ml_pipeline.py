"""Phase 5 causal features and independent labels; numeric samples are simulation."""

import csv
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import joblib
import pytest

from backend.app.schemas import (
    PressureSensorPacket,
    SimulationRequest,
    TemperaturePacket,
)
from backend.app.services.ml_features import (
    FEATURE_VERSION,
    FeatureExtractor,
    FeatureWindow,
    TelemetryFeatureSample,
    TemporalFeatureStream,
)
from backend.app.services.ml_inference import MLInferenceService, inspect_artifact
from backend.app.services.ml_labels import LABEL_POLICY_VERSION, intended_pressure_label
from backend.app.services.ml_training import (
    MLDatasetBuilder,
    MLTrainingService,
    Phase5TrainingBlocked,
)
from backend.app.services.risk_engine import RuleBasedRiskEngine
from backend.app.services.simulation_service import SimulationService

EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)


def sample(
    index,
    seconds,
    pressure=0.85,
    temperature=25.0,
    *,
    device="SIM",
    session="run",
    source="simulation",
):
    sensors = [
        PressureSensorPacket(sensorId=f"P{i}", zone=zone, raw=1000, normalized=pressure)
        for i, zone in enumerate(
            ("upper_left", "upper_right", "lower_left", "lower_right"), 1
        )
    ]
    return TelemetryFeatureSample(
        EPOCH + timedelta(seconds=seconds),
        sensors,
        TemperaturePacket(available=temperature is not None, celsius=temperature),
        device,
        session,
        source,
        index,
        json.dumps([source, device, session, index]),
    )


def extract(samples):
    return FeatureExtractor().extract(FeatureWindow(samples[-1], samples[:-1]))


def test_duration_is_current_episode_not_cumulative_time_above():
    rows = [sample(i, i * 5, p) for i, p in enumerate((0.85, 0.85, 0.4, 0.85, 0.85))]
    f = extract(rows)
    assert f["pressure_duration"] == 5
    assert f["time_above_elevated"] == f["time_above_high"] == 10
    assert f["temporal_support_seconds"] == 20
    assert f["rolling_mean"] == pytest.approx(0.76)
    assert f["rolling_variance"] == pytest.approx(0.0324)
    assert f["rolling_max"] == 0.85


def test_actual_irregular_pressure_and_temperature_rates():
    f = extract([sample(0, 0, 0.4, 20), sample(1, 2, 0.6, 22), sample(2, 9, 0.9, 29)])
    assert f["pressure_change_rate"] == pytest.approx(0.3 / 7)
    assert f["temperature_change_rate"] == 1
    assert f["temporal_support_seconds"] == 9
    assert f["time_above_high"] == 0  # Crossing instant is unknown, never invented.


def test_missing_environment_and_start_rates_are_not_zero_imputation():
    f = extract([sample(0, 0, temperature=None)])
    assert f["temperature"] is None and f["humidity"] is None
    assert f["pressure_change_rate"] is None and f["temperature_change_rate"] is None
    assert f["pressure_duration"] == f["temporal_support_seconds"] == 0
    assert f["rolling_variance"] == 0
    assert f["temperature_available"] == f["humidity_available"] == 0
    assert "risk_label" not in f
    with pytest.raises(ValueError):
        FeatureExtractor().vector({})


def test_missing_temperature_does_not_bridge_to_an_older_value():
    f = extract(
        [
            sample(0, 0, temperature=20),
            sample(1, 5, temperature=None),
            sample(2, 10, temperature=30),
        ]
    )
    assert f["temperature_change_rate"] is None
    assert f["pressure_duration"] == 10


@pytest.mark.parametrize(
    "change",
    [
        {"device_id": "other"},
        {"session_id": "other"},
        {"source": "hardware"},
        {"sequence_number": 9},
        {"timestamp": EPOCH + timedelta(seconds=100)},
    ],
)
def test_future_or_other_scope_history_never_changes_current_features(change):
    baseline = sample(0, 0, 0.4)
    current = sample(1, 5, 0.5)
    poison = replace(sample(0, 0, 0.99), **change)
    expected = FeatureExtractor().extract(FeatureWindow(current, [baseline]))
    actual = FeatureExtractor().extract(FeatureWindow(current, [baseline, poison]))
    assert actual == expected


def test_duplicate_and_late_arrivals_do_not_rewrite_state():
    stream = TemporalFeatureStream()
    stream.push(sample(0, 0, 0.4))
    stream.push(sample(1, 5, 0.5))
    assert stream.push(sample(1, 6, 0.99))[1] == "duplicate_or_late_sequence"
    assert stream.push(sample(0, 1, 0.99))[1] == "duplicate_or_late_sequence"
    assert stream.push(sample(2, 4, 0.99))[1] == "duplicate_or_late_timestamp"
    f, disposition = stream.push(sample(2, 10, 0.6))
    assert disposition == "accepted"
    assert f["pressure_change_rate"] == pytest.approx(0.02)
    assert f["rolling_max"] == 0.6


@pytest.mark.parametrize(
    "kind", ["gap", "long_gap", "fault", "quality", "no_time", "no_pressure"]
)
def test_invalid_samples_or_unknown_intervals_break_continuity(kind):
    stream = TemporalFeatureStream()
    stream.push(sample(0, 0))
    if kind == "gap":
        next_sample = sample(2, 10)
    elif kind == "long_gap":
        next_sample = sample(1, 31)
    else:
        bad = sample(1, 5)
        if kind == "fault":
            bad = replace(bad, faults=("communication_degraded",))
        if kind == "quality":
            bad = replace(bad, quality_approved=False)
        if kind == "no_time":
            bad = replace(bad, timestamp=None)
        if kind == "no_pressure":
            bad = replace(bad, sensors=bad.sensors[:3])
        assert stream.push(bad)[0] is None
        next_sample = sample(2, 10)
    f, _ = stream.push(next_sample)
    assert f["pressure_duration"] == 0 and f["pressure_change_rate"] is None
    assert f["time_above_high"] == 0 and f["window_sample_count"] == 1


def test_thirty_second_boundary_and_unbounded_observed_episode():
    stream = TemporalFeatureStream()
    stream.push(sample(0, 0))
    assert stream.push(sample(1, 30))[0]["pressure_duration"] == 30
    stream = TemporalFeatureStream()
    first = sample(0, 0)
    for i in range(41):
        f, _ = stream.push(sample(i, i * 10))
    assert f["pressure_duration"] == 400  # Episode continues beyond the rolling window.
    assert f["time_above_high"] == f["temporal_support_seconds"] == 300
    assert f["window_sample_count"] == 31
    assert first.sample_id in f["window_sample_ids"]  # Retained onset provenance.


def test_session_starts_and_sequence_zero_retries_are_explicit():
    stream = TemporalFeatureStream()
    stream.push(sample(0, 0, session="a"))
    assert stream.push(sample(1, 10, session="a"))[0]["pressure_duration"] == 10
    f, _ = stream.push(sample(0, 20, session="b"))
    assert f["pressure_duration"] == 0
    assert stream.push(sample(0, 21, session="b"))[1] == "duplicate_or_late_sequence"


def test_missing_normalization_and_naive_timestamp_are_not_fabricated():
    s = sample(0, 0)
    for sensor in s.sensors:
        sensor.normalized = None
    with pytest.raises(ValueError):
        extract([s])
    with pytest.raises(ValueError):
        extract([replace(sample(0, 0), timestamp=EPOCH.replace(tzinfo=None))])


@pytest.mark.parametrize(
    "scenario,label",
    [
        ("normal", "LOW"),
        ("elevated_pressure", "MEDIUM"),
        ("high_pressure", "HIGH"),
        ("prolonged_high_pressure", "HIGH"),
        ("emergency", "EMERGENCY"),
        ("high_temperature", "LOW"),
        ("sensor_fault", None),
        ("communication_failure", None),
    ],
)
def test_independent_static_protocol_labels_and_faults(scenario, label):
    assert intended_pressure_label(scenario, 0, 6) == label
    assert intended_pressure_label(scenario, 0, 6, faults=["sensor_fault"]) is None


def test_ramp_and_recovery_labels_follow_predeclared_current_stages():
    assert [intended_pressure_label("increasing_pressure", i, 6) for i in range(6)] == [
        "LOW",
        "LOW",
        "MEDIUM",
        "MEDIUM",
        "HIGH",
        "HIGH",
    ]
    assert [intended_pressure_label("pressure_recovery", i, 6) for i in range(6)] == [
        "HIGH",
        "HIGH",
        "MEDIUM",
        "MEDIUM",
        "LOW",
        "LOW",
    ]
    assert intended_pressure_label("increasing_pressure", 0, 2) is None


def test_builder_never_uses_risk_engine_and_preserves_diagnostics(
    tmp_path, monkeypatch
):
    def forbidden(*args, **kwargs):
        raise AssertionError("RiskEngine must never create training labels")

    monkeypatch.setattr(RuleBasedRiskEngine, "score", forbidden)
    path = MLDatasetBuilder().build_simulation_dataset(
        tmp_path / "new.csv", samples_per_scenario=6, scenario_instances=1
    )
    rows = list(csv.DictReader(path.open()))
    faulty = [
        r for r in rows if r["scenario"] in ("sensor_fault", "communication_failure")
    ]
    assert faulty and all(
        r["target_label"] == ""
        and r["quality_approved"] == "False"
        and json.loads(r["faults_json"])
        for r in faulty
    )
    approved = MLTrainingService._read_dataset(path)
    assert all(
        r["feature_version"] == FEATURE_VERSION
        and r["label_policy_version"] == LABEL_POLICY_VERSION
        for r in approved
    )
    assert all(
        "risk_label" not in r and "synthetic_ground_truth" not in r for r in approved
    )
    with pytest.raises(FileExistsError):
        MLDatasetBuilder().build_simulation_dataset(path)
    with pytest.raises(Phase5TrainingBlocked):
        MLDatasetBuilder().build_simulation_dataset()
    with pytest.raises(Phase5TrainingBlocked):
        MLTrainingService().train(path, tmp_path / "model.joblib")
    assert not (tmp_path / "model.joblib").exists()


def test_repeatable_seeded_dataset_and_manifest_hash_guard(tmp_path):
    a = MLDatasetBuilder().build_simulation_dataset(tmp_path / "a.csv", 6, 1)
    b = MLDatasetBuilder().build_simulation_dataset(tmp_path / "b.csv", 6, 1)
    assert a.read_bytes() == b.read_bytes()
    a.write_text(a.read_text() + "\n")
    with pytest.raises(ValueError, match="manifest"):
        MLTrainingService._read_dataset(a)


def test_truncated_simulation_cannot_change_predeclared_stage_labels(
    tmp_path, monkeypatch
):
    original_generate = SimulationService.generate_packets

    def truncated(self, request, **kwargs):
        return original_generate(self, request, **kwargs)[:3]

    monkeypatch.setattr(SimulationService, "generate_packets", truncated)
    path = MLDatasetBuilder().build_simulation_dataset(tmp_path / "truncated.csv", 6, 1)
    rows = list(csv.DictReader(path.open()))
    increasing = [r for r in rows if r["scenario"] == "increasing_pressure"]
    assert [r["target_label"] for r in increasing] == ["LOW", "LOW", "MEDIUM"]
    assert all(r["planned_sample_count"] == "6" for r in rows)


def test_live_and_offline_same_feature_stream_and_v1_requires_session(tmp_path):
    packets = SimulationService().generate_packets(
        SimulationRequest(samples=3), seed=42, start_time=EPOCH
    )
    live = MLInferenceService(tmp_path / "absent.joblib")
    offline = TemporalFeatureStream()
    from backend.app.services.ml_training import sample_from_packet

    for packet in packets:
        expected, _ = offline.push(
            sample_from_packet(packet, "simulation", "same-session")
        )
        actual = live.predict(packet, "simulation", session_id="same-session")
        assert actual.features == expected and actual.status == "unavailable"
    unknown = MLInferenceService(tmp_path / "absent.joblib").predict(
        packets[0], "simulation"
    )
    assert unknown.features is None and "explicit_session_required" in unknown.message


def test_historical_model_is_incompatible_without_modification():
    state, artifact = inspect_artifact()
    assert state["status"] == "incompatible" and artifact is None
    assert state["artifactFeatureVersion"] == "features.v2.temporal"
    assert state["retrainingRequired"] is True


@pytest.mark.parametrize(
    "change",
    [
        {"feature_version": "features.v2.temporal"},
        {"features": []},
        {"label_policy_version": "labels.v1"},
        {"serving_approved": False},
    ],
)
def test_version_or_approval_mismatch_never_calls_predict(tmp_path, change):
    from sklearn.dummy import DummyClassifier

    model = DummyClassifier().fit([[0], [1]], ["LOW", "HIGH"])
    artifact = {
        "model": model,
        "feature_version": FEATURE_VERSION,
        "features": FeatureExtractor.feature_names,
        "label_policy_version": LABEL_POLICY_VERSION,
        "serving_approved": True,
        "allowed_sources": ["simulation"],
    }
    artifact.update(change)
    path = tmp_path / "historical-fixture.joblib"
    joblib.dump(artifact, path)
    before = path.read_bytes()
    packet = SimulationService().generate_packets(
        SimulationRequest(samples=1), seed=42
    )[0]
    result = MLInferenceService(path).predict(
        packet, "simulation", session_id="fixture"
    )
    assert result.status == "unavailable" and result.predicted_risk_level is None
    assert path.read_bytes() == before


def test_compatible_temporary_pipeline_handles_missing_rates_without_publication(
    tmp_path,
):
    from sklearn.dummy import DummyClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    features = [extract([sample(0, 0, p)]) for p in (0.4, 0.67, 0.85, 0.95)]
    pipeline = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True, add_indicator=True),
        StandardScaler(),
        DummyClassifier(strategy="constant", constant="LOW"),
    )
    pipeline.fit(
        [FeatureExtractor().vector(f) for f in features],
        ["LOW", "MEDIUM", "HIGH", "EMERGENCY"],
    )
    artifact = {
        "model": pipeline,
        "feature_version": FEATURE_VERSION,
        "features": FeatureExtractor.feature_names,
        "label_policy_version": LABEL_POLICY_VERSION,
        "serving_approved": True,
        "allowed_sources": ["simulation"],
        "model_version": "software-fixture-not-published",
        "model_name": "software-dummy",
    }
    path = tmp_path / "software-fixture-only.joblib"
    joblib.dump(artifact, path)
    packet = SimulationService().generate_packets(
        SimulationRequest(samples=1), seed=42
    )[0]
    result = MLInferenceService(path).predict(
        packet, "simulation", session_id="software-fixture"
    )
    assert result.status == "available" and result.predicted_risk_level == "LOW"
    assert result.features["pressure_change_rate"] is None


def test_posture_class_model_is_incompatible_even_with_matching_version_claims(
    tmp_path,
):
    from sklearn.dummy import DummyClassifier

    model = DummyClassifier().fit([[0], [1]], ["Supine", "Left"])
    path = tmp_path / "posture-model-fixture.joblib"
    joblib.dump(
        {
            "model": model,
            "feature_version": FEATURE_VERSION,
            "features": FeatureExtractor.feature_names,
            "label_policy_version": LABEL_POLICY_VERSION,
            "serving_approved": True,
            "allowed_sources": ["simulation"],
        },
        path,
    )
    state, artifact = inspect_artifact(path)
    assert state["status"] == "incompatible" and artifact is None
