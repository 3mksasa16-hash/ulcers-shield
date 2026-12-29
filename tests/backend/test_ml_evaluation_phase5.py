"""Software-only independent-session/participant fixtures; no real measurements."""

import json
from copy import deepcopy
from dataclasses import replace

import numpy as np
import pytest
from sklearn.dummy import DummyClassifier
from test_ml_pipeline import sample

from backend.app.services.ml_evaluation import (
    EvaluationNotFeasible,
    EvaluationPlanner,
    assert_disjoint,
    select_candidates,
    validate_rows,
)
from backend.app.services.ml_features import FeatureExtractor, TemporalFeatureStream
from backend.app.services.ml_labels import LABEL_POLICY_VERSION


def evaluation_rows(groups=10):
    rows = []
    for group in range(groups):
        stream = TemporalFeatureStream()
        for i, (scenario, label, pressure) in enumerate(
            (
                ("normal", "LOW", 0.4),
                ("elevated_pressure", "MEDIUM", 0.67),
                ("high_pressure", "HIGH", 0.85),
                ("emergency", "EMERGENCY", 0.95),
            )
        ):
            s = sample(i, i * 5, pressure, session=f"software-protocol-{group:02d}")
            features, _ = stream.push(s)
            rows.append(
                {
                    **features,
                    "scenario": scenario,
                    "planned_sample_index": 0,
                    "planned_sample_count": 1,
                    "label_policy_version": LABEL_POLICY_VERSION,
                    "label_source": "controlled_simulation_protocol",
                    "annotation_protocol_id": LABEL_POLICY_VERSION,
                    "target_label": label,
                    "quality_approved": True,
                    "source_provenance": f"software-evaluation-fixture:{group}",
                    "faults_json": "[]",
                    "quality_flags_json": "[]",
                    "window_sample_ids_json": json.dumps(features["window_sample_ids"]),
                    "participant_id": "",
                    "participant_namespace": "",
                }
            )
    return rows


def test_fixed_seed_reservation_is_order_invariant_and_disjoint(tmp_path):
    rows = evaluation_rows()
    plan = EvaluationPlanner().reserve(rows)
    assert plan == EvaluationPlanner().reserve(list(reversed(rows)))
    assert plan.seed == 42 and len(plan.folds) == 3
    assert set(plan.train_sample_ids).isdisjoint(plan.final_test_sample_ids)
    by_id = {r["sample_id"]: r for r in rows}
    train, test = (
        [by_id[i] for i in plan.train_sample_ids],
        [by_id[i] for i in plan.final_test_sample_ids],
    )
    assert_disjoint(train, test)
    for fit, val in plan.folds:
        assert_disjoint([by_id[i] for i in fit], [by_id[i] for i in val])
    target = tmp_path / "locked-plan.json"
    plan.write_new(target)
    saved = json.loads(target.read_text())
    assert (
        not saved["final_test_evaluated"]
        and not saved["candidate_selection_uses_final_test"]
    )
    with pytest.raises(FileExistsError):
        plan.write_new(target)


def test_participant_groups_connect_all_sessions_without_leakage():
    rows = evaluation_rows(groups=16)
    for row in rows:
        group = int(row["session_id"].rsplit("-", 1)[1])
        row.update(
            participant_id=f"SOFTWARE-PARTICIPANT-{group // 2}",
            participant_namespace="test-cohort",
        )
    plan = EvaluationPlanner().reserve(rows)
    by_id = {r["sample_id"]: r for r in rows}
    train, test = (
        [by_id[i] for i in plan.train_sample_ids],
        [by_id[i] for i in plan.final_test_sample_ids],
    )
    assert {r["participant_id"] for r in train}.isdisjoint(
        {r["participant_id"] for r in test}
    )
    for fit, val in plan.folds:
        assert_disjoint([by_id[i] for i in fit], [by_id[i] for i in val])


@pytest.mark.parametrize("overlap", ["session", "participant", "window"])
def test_overlap_assertions_fail_for_each_leakage_route(overlap):
    left, right = evaluation_rows()[:1], evaluation_rows()[4:5]
    if overlap == "session":
        right[0]["session_id"] = left[0]["session_id"]
    if overlap == "participant":
        left[0].update(participant_id="same", participant_namespace="cohort")
        right[0].update(participant_id="same", participant_namespace="cohort")
    if overlap == "window":
        right[0]["window_sample_ids_json"] = json.dumps(
            [right[0]["sample_id"], left[0]["sample_id"]]
        )
    with pytest.raises(ValueError, match="Leakage"):
        assert_disjoint(left, right)


def test_window_overlap_connects_sessions_for_reservation():
    rows = evaluation_rows(groups=16)
    # A software overlap fixture joins pairs, so neither session can cross a split.
    for group in range(0, 16, 2):
        original = rows[group * 4]["sample_id"]
        row = rows[(group + 1) * 4]
        row["window_sample_ids_json"] = json.dumps([row["sample_id"], original])
    plan = EvaluationPlanner().reserve(rows)
    by_id = {r["sample_id"]: r for r in rows}
    assert_disjoint(
        [by_id[i] for i in plan.train_sample_ids],
        [by_id[i] for i in plan.final_test_sample_ids],
    )


@pytest.mark.parametrize(
    "case",
    ["few_groups", "missing_class", "participant_collapse", "one_class_one_group"],
)
def test_insufficient_independence_or_class_coverage_is_infeasible(case):
    rows = evaluation_rows(groups=3 if case == "few_groups" else 10)
    if case == "missing_class":
        rows = [r for r in rows if r["target_label"] != "EMERGENCY"]
    if case == "participant_collapse":
        for row in rows:
            row.update(participant_id="one", participant_namespace="cohort")
    if case == "one_class_one_group":
        rows = [
            r
            for r in rows
            if r["target_label"] != "EMERGENCY" or r["session_id"].endswith("00")
        ]
    with pytest.raises(EvaluationNotFeasible):
        EvaluationPlanner().reserve(rows)


def test_class_missing_from_fixed_holdout_is_not_fixed_by_seed_search():
    # Only one declared session carries EMERGENCY: never relabel or clone it.
    rows = evaluation_rows()
    rows = [
        r
        for r in rows
        if r["target_label"] != "EMERGENCY" or r["session_id"].endswith("00")
    ]
    with pytest.raises(EvaluationNotFeasible):
        EvaluationPlanner().reserve(rows)


@pytest.mark.parametrize(
    "changes",
    [
        {"label_source": "RiskEngine"},
        {"target_label": "HIGH"},
        {"source": "public_pressure_mat"},
        {"quality_approved": False},
        {"faults_json": '["sensor_fault"]'},
        {"quality_flags_json": '["range_unresolved"]'},
        {"session_id": ""},
        {"participant_id": "S1", "participant_namespace": ""},
        {"feature_version": "features.v2.temporal"},
        {"window_sample_ids_json": "[]"},
        {"source_provenance": ""},
    ],
)
def test_bad_provenance_quality_posture_or_detector_labels_are_rejected(changes):
    rows = evaluation_rows()[:1]
    rows[0].update(changes)
    with pytest.raises(ValueError):
        validate_rows(rows)


def test_sources_remain_separate():
    rows = evaluation_rows()[:2]
    rows[1]["source"] = "hardware"
    with pytest.raises(ValueError, match="mix"):
        validate_rows(rows)


def test_applicable_participant_identity_cannot_be_omitted():
    rows = evaluation_rows()[:1]
    rows[0]["participant_applicable"] = True
    with pytest.raises(ValueError, match="participant identity"):
        validate_rows(rows)


def test_historical_dataset_plan_records_infeasibility_without_rebuilding(tmp_path):
    from backend.app.services.ml_training import DATASET_PATH
    from scripts.data.plan_ml_evaluation import write_plan

    before = DATASET_PATH.read_bytes()
    result = write_plan(DATASET_PATH, tmp_path / "infeasible.json")
    assert result["feasible"] is False and result["final_test_evaluated"] is False
    assert DATASET_PATH.read_bytes() == before
    with pytest.raises(FileExistsError):
        write_plan(DATASET_PATH, tmp_path / "infeasible.json")


def test_candidate_selection_never_receives_final_test_and_fits_preprocessing_per_fold(
    monkeypatch,
):
    from sklearn.impute import SimpleImputer

    rows = evaluation_rows()
    plan = EvaluationPlanner().reserve(rows)
    by_id = {r["sample_id"]: r for r in rows}
    training = [by_id[i] for i in plan.train_sample_ids]
    calls = []
    original_fit = SimpleImputer.fit

    def spy_fit(self, x, y=None):
        calls.append(np.asarray(x, dtype=float))
        return original_fit(self, x, y)

    monkeypatch.setattr(SimpleImputer, "fit", spy_fit)
    result = select_candidates(
        training,
        plan,
        factories={"software-dummy": lambda: DummyClassifier(strategy="most_frequent")},
    )
    assert len(calls) == 3
    for x, (fit_ids, _) in zip(calls, plan.folds):
        expected = np.asarray([FeatureExtractor().vector(by_id[i]) for i in fit_ids])
        assert np.allclose(x, expected, equal_nan=True)
    assert result["selected_candidate"] == "software-dummy"
    assert (
        not result["final_test_evaluated"]
        and not result["serving_artifact_created"]
        and not result["full_training_refit"]
    )
    assert "accuracy" not in result and "final_test_metrics" not in result


def test_test_record_is_rejected_before_its_features_or_label_are_read():
    rows = evaluation_rows()
    plan = EvaluationPlanner().reserve(rows)
    by_id = {r["sample_id"]: r for r in rows}
    training = [by_id[i] for i in plan.train_sample_ids]

    class UntouchedTest(dict):
        def __getitem__(self, key):
            if key != "sample_id":
                raise AssertionError(
                    "Final test content was inspected during candidate selection"
                )
            return super().__getitem__(key)

        def get(self, key, *args):
            if key != "sample_id":
                raise AssertionError(
                    "Final test content was inspected during candidate selection"
                )
            return super().get(key, *args)

    poison = UntouchedTest(by_id[plan.final_test_sample_ids[0]])
    with pytest.raises(ValueError, match="never final test"):
        select_candidates([*training, poison], plan)


def test_fold_tampering_or_changed_session_reservation_is_rejected():
    rows = evaluation_rows()
    plan = EvaluationPlanner().reserve(rows)
    training = [r for r in rows if r["sample_id"] in plan.train_sample_ids]
    changed = deepcopy(training)
    changed[0]["session_id"] = "different"
    with pytest.raises(ValueError, match="reservation"):
        select_candidates(changed, plan)
    broken = replace(plan, folds=(plan.folds[0],) * 3)
    with pytest.raises(ValueError, match="exactly once"):
        select_candidates(training, broken)
