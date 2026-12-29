"""Session/participant/window-disjoint reservation and TRAINING-only selection."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.app.services.ml_features import FEATURE_VERSION, FeatureExtractor
from backend.app.services.ml_labels import (
    LABEL_POLICY_VERSION,
    PRESSURE_CLASSES,
    intended_pressure_label,
)

RANDOM_STATE = 42
CV_FOLDS = 3
TEST_FRACTION = 0.25


class EvaluationNotFeasible(ValueError):
    pass


def truth(value):
    return value is True or value == "True"


def json_list(row, field):
    value = row.get(field, "[]")
    parsed = json.loads(value) if isinstance(value, str) else value
    if not isinstance(parsed, list) or any(
        not isinstance(x, str) or not x for x in parsed
    ):
        raise ValueError(f"{field} must contain explicit string identities/flags")
    return parsed


def validate_rows(rows):
    sources = {r.get("source") for r in rows}
    if (
        not sources
        or len(sources) != 1
        or not sources.issubset({"simulation", "hardware"})
    ):
        raise ValueError(
            "One known source per task: never mix simulation, hardware or public mats"
        )
    ids = set()
    for row in rows:
        if (
            row.get("feature_version") != FEATURE_VERSION
            or row.get("label_policy_version") != LABEL_POLICY_VERSION
        ):
            raise ValueError("Feature and label policy versions must be current")
        if (
            not truth(row.get("quality_approved"))
            or json_list(row, "faults_json")
            or json_list(row, "quality_flags_json")
        ):
            raise ValueError(
                "Only approved unflagged observations may enter evaluation"
            )
        for key in (
            "sample_id",
            "device_id",
            "session_id",
            "source_provenance",
            "annotation_protocol_id",
        ):
            if not row.get(key):
                raise ValueError(
                    f"Known {key} required; do not manufacture grouping/provenance"
                )
        if row["sample_id"] in ids:
            raise ValueError("Duplicate row/sample identity")
        ids.add(row["sample_id"])
        if row.get("target_label") not in PRESSURE_CLASSES:
            raise ValueError(
                "Independent pressure ground truth required; posture/detector labels are not targets"
            )
        if row["source"] == "simulation":
            if row.get("label_source") != "controlled_simulation_protocol":
                raise ValueError(
                    "Simulation labels must come from the planned protocol, never RiskEngine"
                )
            expected = intended_pressure_label(
                row.get("scenario"),
                int(row.get("planned_sample_index", -1)),
                int(row.get("planned_sample_count", 0)),
            )
            if row["target_label"] != expected:
                raise ValueError(
                    "Label differs from independent intended simulation condition"
                )
        elif row.get("label_source") != "reviewed_bench_protocol" or not row.get(
            "annotation_reviewer"
        ):
            raise ValueError(
                "Hardware ground truth needs a separately reviewed bench protocol/reviewer"
            )
        if row["source"] == "hardware" and row.get("annotation_subject_kind") not in (
            "bench",
            "participant",
        ):
            raise ValueError(
                "Hardware annotations must declare bench or participant provenance"
            )
        participant_applicable = (
            truth(row.get("participant_applicable"))
            or row.get("annotation_subject_kind") == "participant"
        )
        if participant_applicable and not row.get("participant_id"):
            raise ValueError("Applicable participant identity cannot be omitted")
        if row.get("participant_id") and not row.get("participant_namespace"):
            raise ValueError("Participant identities require a cohort namespace")
        windows = json_list(row, "window_sample_ids_json")
        if (
            not windows
            or row["sample_id"] not in windows
            or len(set(windows)) != len(windows)
        ):
            raise ValueError(
                "Window provenance must include current sample once with unique identities"
            )
        vector = FeatureExtractor().vector(row)
        missing_allowed = {
            "temperature",
            "humidity",
            "pressure_change_rate",
            "temperature_change_rate",
        }
        for name, value in zip(FeatureExtractor.feature_names, vector):
            if name not in missing_allowed and row.get(name) in (None, ""):
                raise ValueError(
                    "Required pressure/time features cannot be missing in an approved observation"
                )
            if name.startswith("sensor_") and not 0 <= value <= 1:
                raise ValueError(
                    "Pressure features must preserve the validated normalized domain"
                )


def session_key(row):
    # Merge all devices in the same independent session; never fall back to device alone.
    return json.dumps([row["source"], row["session_id"]], separators=(",", ":"))


def participant_key(row):
    return (
        json.dumps(
            [row["source"], row.get("participant_namespace"), row["participant_id"]],
            separators=(",", ":"),
        )
        if row.get("participant_id")
        else None
    )


def window_keys(row):
    return {
        (row["source"], value) for value in json_list(row, "window_sample_ids_json")
    }


def assert_disjoint(left, right):
    for identity in (
        lambda r: {session_key(r)},
        lambda r: {participant_key(r)} if participant_key(r) else set(),
        window_keys,
    ):
        a = set().union(*(identity(r) for r in left))
        b = set().union(*(identity(r) for r in right))
        if a & b:
            raise ValueError(
                "Leakage: session, participant or overlapping temporal window crosses a split"
            )


def independent_components(rows):
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner = {}
    for i, row in enumerate(rows):
        keys = [
            ("session", session_key(row)),
            *([("participant", participant_key(row))] if participant_key(row) else []),
            *(("window", key) for key in window_keys(row)),
        ]
        for key in keys:
            if key in owner:
                parent[find(i)] = find(owner[key])
            else:
                owner[key] = i
    members = defaultdict(list)
    for i, row in enumerate(rows):
        members[find(i)].append(session_key(row))
    names = {root: min(values) for root, values in members.items()}
    return [names[find(i)] for i in range(len(rows))]


@dataclass(frozen=True)
class EvaluationPlan:
    seed: int
    feature_version: str
    label_policy_version: str
    source: str
    train_sample_ids: tuple[str, ...]
    final_test_sample_ids: tuple[str, ...]
    training_groups: tuple[str, ...]
    final_test_groups: tuple[str, ...]
    folds: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...]
    training_identity_digest: str

    def write_new(self, path):
        with Path(path).open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    **asdict(self),
                    "strategy": "One fixed-seed group holdout, then 3 training-only stratified group folds",
                    "test_fraction": TEST_FRACTION,
                    "final_test_evaluated": False,
                    "candidate_selection_uses_final_test": False,
                },
                stream,
                indent=2,
            )


def identity_digest(rows):
    payload = sorted(
        (r["sample_id"], session_key(r), participant_key(r), sorted(window_keys(r)))
        for r in rows
    )
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class EvaluationPlanner:
    def reserve(self, rows):
        from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

        validate_rows(rows)
        rows = sorted(rows, key=lambda r: r["sample_id"])
        groups = independent_components(rows)
        labels = [r["target_label"] for r in rows]
        required = set(PRESSURE_CLASSES)
        if set(labels) != required:
            raise EvaluationNotFeasible(
                "All four intended pressure classes must be represented; do not alter labels"
            )
        for label in required:
            support = {g for g, y in zip(groups, labels) if y == label}
            if len(support) < CV_FOLDS + 1:
                raise EvaluationNotFeasible(
                    f"Class {label} needs at least four independent groups for holdout + three-fold CV"
                )
        # Exactly one draw: no seed/fold search against test labels or metrics.
        train_indices, test_indices = next(
            GroupShuffleSplit(
                n_splits=1, test_size=TEST_FRACTION, random_state=RANDOM_STATE
            ).split(rows, labels, groups)
        )
        training = [rows[i] for i in train_indices]
        test = [rows[i] for i in test_indices]
        if {r["target_label"] for r in training} != required or {
            r["target_label"] for r in test
        } != required:
            raise EvaluationNotFeasible(
                "Fixed holdout lacks fair class coverage; collect more independent groups, do not search seeds"
            )
        assert_disjoint(training, test)
        train_groups = [groups[i] for i in train_indices]
        train_labels = [r["target_label"] for r in training]
        for label in required:
            if (
                len({g for g, y in zip(train_groups, train_labels) if y == label})
                < CV_FOLDS
            ):
                raise EvaluationNotFeasible(
                    f"Training class {label} has fewer than three independent groups"
                )
        folds = []
        splitter = StratifiedGroupKFold(
            n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE
        )
        for fit, validation in splitter.split(training, train_labels, train_groups):
            fit_rows, val_rows = (
                [training[i] for i in fit],
                [training[i] for i in validation],
            )
            if {r["target_label"] for r in fit_rows} != required or {
                r["target_label"] for r in val_rows
            } != required:
                raise EvaluationNotFeasible(
                    "Fixed training CV fold lacks fair class coverage; no reduced-class metric or manufactured groups"
                )
            assert_disjoint(fit_rows, val_rows)
            assert_disjoint(fit_rows + val_rows, test)
            folds.append(
                (
                    tuple(r["sample_id"] for r in fit_rows),
                    tuple(r["sample_id"] for r in val_rows),
                )
            )
        return EvaluationPlan(
            RANDOM_STATE,
            FEATURE_VERSION,
            LABEL_POLICY_VERSION,
            training[0]["source"],
            tuple(r["sample_id"] for r in training),
            tuple(r["sample_id"] for r in test),
            tuple(sorted(set(train_groups))),
            tuple(sorted({groups[i] for i in test_indices})),
            tuple(folds),
            identity_digest(training),
        )


def default_factories():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    return {
        "logistic_regression": lambda: LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=RANDOM_STATE
        ),
        "random_forest": lambda: RandomForestClassifier(
            n_estimators=60,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
    }


def select_candidates(training_rows, plan, *, factories=None):
    from sklearn.impute import SimpleImputer
    from sklearn.metrics import f1_score
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    by_id = {r["sample_id"]: r for r in training_rows}
    if set(by_id) != set(plan.train_sample_ids) or set(by_id) & set(
        plan.final_test_sample_ids
    ):
        raise ValueError(
            "Candidate selection accepts exactly the reserved training records, never final test rows"
        )
    if (
        plan.feature_version != FEATURE_VERSION
        or plan.label_policy_version != LABEL_POLICY_VERSION
        or plan.seed != RANDOM_STATE
        or identity_digest(training_rows) != plan.training_identity_digest
    ):
        raise ValueError("Changed/incompatible reservation; preserve the locked plan")
    validate_rows(training_rows)
    validation_ids = [sample_id for _, ids in plan.folds for sample_id in ids]
    if (
        len(plan.folds) != CV_FOLDS
        or len(validation_ids) != len(set(validation_ids))
        or set(validation_ids) != set(plan.train_sample_ids)
    ):
        raise ValueError(
            "Every training sample must be validated exactly once in the three folds"
        )
    candidates = factories if factories is not None else default_factories()
    if not candidates:
        raise ValueError("At least one training candidate required")
    results = []
    extractor = FeatureExtractor()
    for name, factory in candidates.items():
        scores = []
        for fit_ids, val_ids in plan.folds:
            if set(fit_ids) & set(val_ids) or set(fit_ids) | set(val_ids) != set(
                plan.train_sample_ids
            ):
                raise ValueError("Invalid fold membership")
            fit, val = [by_id[i] for i in fit_ids], [by_id[i] for i in val_ids]
            assert_disjoint(fit, val)
            if {r["target_label"] for r in fit} != set(PRESSURE_CLASSES) or {
                r["target_label"] for r in val
            } != set(PRESSURE_CLASSES):
                raise EvaluationNotFeasible(
                    "Changed fold labels cannot support fair selection"
                )
            pipeline = Pipeline(
                [
                    (
                        "imputer",
                        SimpleImputer(
                            strategy="median",
                            add_indicator=True,
                            keep_empty_features=True,
                        ),
                    ),
                    ("scaler", StandardScaler()),
                    ("classifier", factory()),
                ]
            )
            pipeline.fit(
                [extractor.vector(r) for r in fit], [r["target_label"] for r in fit]
            )
            predictions = pipeline.predict([extractor.vector(r) for r in val])
            scores.append(
                float(
                    f1_score(
                        [r["target_label"] for r in val],
                        predictions,
                        labels=list(PRESSURE_CLASSES),
                        average="macro",
                        zero_division=0,
                    )
                )
            )
        results.append(
            {
                "candidate": name,
                "training_cv_macro_f1": scores,
                "training_cv_mean_macro_f1": sum(scores) / len(scores),
            }
        )
    best = max(results, key=lambda r: r["training_cv_mean_macro_f1"])
    return {
        "selected_candidate": best["candidate"],
        "candidate_results": results,
        "seed": RANDOM_STATE,
        "feature_version": FEATURE_VERSION,
        "label_policy_version": LABEL_POLICY_VERSION,
        "final_test_evaluated": False,
        "serving_artifact_created": False,
        "full_training_refit": False,
        "notice": "Infrastructure check/CV only; no final test result or exhibition accuracy",
    }
