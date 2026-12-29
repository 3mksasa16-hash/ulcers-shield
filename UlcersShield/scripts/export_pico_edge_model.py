"""Train a compact RF with participant-grouped CV and export MicroPython tables.

Test subjects are never used during model selection or training. The host parity
test performs the one final held-out evaluation after this script completes.
"""
from __future__ import annotations

import base64
import json
import math
import struct
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import train_groningen_benchmark as bench  # noqa: E402


TREE_COUNTS = (15, 25, 35, 50)
DEPTHS = (7, 8, 9, 10)
CHUNK_ITEMS = 256
REFERENCE_PATH = ROOT / "docs/groningen_results/pico_edge_reference.joblib"
MODEL_PATH = ROOT / "firmware/pico_w/edge_model.py"
METRICS_PATH = ROOT / "docs/groningen_results/pico_edge_metrics.json"


def _pipeline(n_estimators, max_depth):
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("forest", RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            min_samples_leaf=5,
            max_features="sqrt",
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )),
    ])


def _pack_chunks(fmt, values, size):
    chunks = []
    for start in range(0, len(values), CHUNK_ITEMS):
        part = values[start:start + CHUNK_ITEMS]
        raw = struct.pack("<" + str(len(part)) + fmt, *part)
        chunks.append(base64.b64encode(raw).decode("ascii"))
    return tuple(chunks)


def _export_module(pipeline, selected, thresholds, ceiling):
    forest = pipeline.named_steps["forest"]
    imputer = pipeline.named_steps["imputer"]
    active = [i for i, value in enumerate(imputer.statistics_) if not np.isnan(value)]
    medians = [float(imputer.statistics_[i]) for i in active]
    classes = [str(value) for value in forest.classes_]
    feature_idx = []
    left_child = []
    right_child = []
    threshold_values = []
    leaf_probabilities = []
    tree_starts = [0]

    for estimator in forest.estimators_:
        tree = estimator.tree_
        offset = len(feature_idx)
        for node in range(tree.node_count):
            left = int(tree.children_left[node])
            right = int(tree.children_right[node])
            is_leaf = left < 0
            feature_idx.append(-1 if is_leaf else int(tree.feature[node]))
            threshold_values.append(0.0 if is_leaf else float(tree.threshold[node]))
            left_child.append(-1 if is_leaf else left + offset)
            right_child.append(-1 if is_leaf else right + offset)
            if is_leaf:
                counts = [float(value) for value in tree.value[node][0]]
                total = sum(counts)
                leaf_probabilities.extend(
                    [value / total if total > 0 else 0.0 for value in counts]
                )
            else:
                leaf_probabilities.extend([0.0] * len(classes))
        tree_starts.append(len(feature_idx))

    model_version = "groningen-rf-%d-d%d-edge-v1" % (selected[0], selected[1])
    source = f'''"""Generated Pico 2 W RF; tables contain no scikit-learn objects."""
from array import array
import math
import struct
try:
    import binascii
except ImportError:
    import ubinascii as binascii

MODEL_VERSION = {model_version!r}
FEATURE_VERSION = "features.v3.1.edge-immobility"
FEATURE_COUNT = 73
INPUT_CEILING_RAW_UNITS = {ceiling!r}
TRAIN_ONLY_THRESHOLDS = {{"asymmetry_median": {thresholds['asymmetry_median']!r}, "concentration_median": {thresholds['concentration_median']!r}, "asymmetry_p75": {thresholds['asymmetry_p75']!r}, "concentration_p75": {thresholds['concentration_p75']!r}}}
CLASS_NAMES = {tuple(classes)!r}
FEATURE_MAP = {tuple(active)!r}
IMPUTE_VALUES = array("f", {tuple(medians)!r})
TREE_STARTS = array("i", {tuple(tree_starts)!r})

def _load_table(typecode, chunks, fmt, item_size):
    table = array(typecode)
    for encoded in chunks:
        raw = binascii.a2b_base64(encoded)
        count = len(raw) // item_size
        table.extend(struct.unpack("<" + str(count) + fmt, raw))
    return table

FEATURE_IDX = _load_table("b", {_pack_chunks('b', feature_idx, 1)!r}, "b", 1)
THRESHOLD = _load_table("f", {_pack_chunks('f', threshold_values, 4)!r}, "f", 4)
LEFT_CHILD = _load_table("i", {_pack_chunks('i', left_child, 4)!r}, "i", 4)
RIGHT_CHILD = _load_table("i", {_pack_chunks('i', right_child, 4)!r}, "i", 4)
LEAF_PROBS = _load_table("f", {_pack_chunks('f', leaf_probabilities, 4)!r}, "f", 4)
TREE_COUNT = {len(forest.estimators_)}
NODE_COUNT = {len(feature_idx)}

def predict_proba(features):
    if len(features) != FEATURE_COUNT:
        raise ValueError("Expected 73 causal features")
    result = array("f", [0.0] * len(CLASS_NAMES))
    for tree_index in range(TREE_COUNT):
        node = TREE_STARTS[tree_index]
        while LEFT_CHILD[node] >= 0:
            source_index = FEATURE_MAP[FEATURE_IDX[node]]
            value = features[source_index]
            if value != value:
                value = IMPUTE_VALUES[FEATURE_IDX[node]]
            if value <= THRESHOLD[node]:
                node = LEFT_CHILD[node]
            else:
                node = RIGHT_CHILD[node]
        probability_offset = node * len(CLASS_NAMES)
        for class_index in range(len(CLASS_NAMES)):
            result[class_index] += LEAF_PROBS[probability_offset + class_index]
    for class_index in range(len(CLASS_NAMES)):
        result[class_index] /= TREE_COUNT
    return result

def predict(features):
    probabilities = predict_proba(features)
    best = 0
    for index in range(1, len(probabilities)):
        if probabilities[index] > probabilities[best]:
            best = index
    return CLASS_NAMES[best]

def predict_detail(features):
    probabilities = predict_proba(features)
    best = 0
    for index in range(1, len(probabilities)):
        if probabilities[index] > probabilities[best]:
            best = index
    return {{"risk_class": CLASS_NAMES[best], "confidence": probabilities[best],
            "probabilities": {{CLASS_NAMES[i]: probabilities[i] for i in range(len(CLASS_NAMES))}},
            "model_version": MODEL_VERSION, "feature_version": FEATURE_VERSION}}
'''
    MODEL_PATH.write_text(source, encoding="utf-8")
    return forest, active, model_version


def main():
    paths = bench.pressure_paths()
    participants = sorted({bench.participant(path)[0] for path in paths})
    train_ids = sorted(set(participants) - set(bench.TEST_IDS))
    if len(train_ids) != 5 or set(bench.TEST_IDS) & set(train_ids):
        raise RuntimeError("Expected fixed 5-train/2-test participant split")
    timelines = []
    for path in paths:
        print("Resampling", path.name, flush=True)
        timelines.append(bench.resample_1hz(path, paths))

    configs = [(trees, depth) for trees in TREE_COUNTS for depth in DEPTHS]
    cv_scores = {config: {"fold_accuracy": [], "fold_macro_f1": []} for config in configs}
    grouped = GroupKFold(n_splits=5)
    for fold, (train_index, valid_index) in enumerate(
        grouped.split(np.asarray(train_ids), groups=np.asarray(train_ids)), 1
    ):
        fold_train_ids = {train_ids[i] for i in train_index}
        fold_valid_ids = {train_ids[i] for i in valid_index}
        if fold_train_ids & fold_valid_ids:
            raise RuntimeError("Participant overlap in compact-model CV")
        ceiling, thresholds = bench.training_stats(timelines, fold_train_ids)
        rows = []
        for timeline in timelines:
            if timeline["participant_id"] in fold_train_ids | fold_valid_ids:
                fold_rows = bench.make_features(timeline, ceiling, thresholds)
                rows.extend(fold_rows)
        train_rows = [row for row in rows if row[2] in fold_train_ids]
        valid_rows = [row for row in rows if row[2] in fold_valid_ids]
        X_train = np.asarray([row[0] for row in train_rows], dtype=float)
        y_train = np.asarray([row[1] for row in train_rows])
        X_valid = np.asarray([row[0] for row in valid_rows], dtype=float)
        y_valid = np.asarray([row[1] for row in valid_rows])
        for config in configs:
            model = _pipeline(*config)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                model.fit(X_train, y_train)
            prediction = model.predict(X_valid)
            scores = cv_scores[config]
            scores["fold_accuracy"].append(float(accuracy_score(y_valid, prediction)))
            scores["fold_macro_f1"].append(float(f1_score(
                y_valid, prediction, labels=bench.CLASSES, average="macro", zero_division=0
            )))
            print("CV fold %d/5 RF trees=%d depth=%d accuracy=%.4f macro_f1=%.4f" % (
                fold, config[0], config[1], scores["fold_accuracy"][-1],
                scores["fold_macro_f1"][-1]), flush=True)
        del rows, train_rows, valid_rows, X_train, X_valid, y_train, y_valid

    results = {}
    for config, values in cv_scores.items():
        results["trees_%d_depth_%d" % config] = {
            **values,
            "mean_accuracy": float(np.mean(values["fold_accuracy"])),
            "mean_macro_f1": float(np.mean(values["fold_macro_f1"])),
        }
    best_macro = max(item["mean_macro_f1"] for item in results.values())
    best_accuracy = max(item["mean_accuracy"] for item in results.values())
    near_best = [
        config for config in configs
        if results["trees_%d_depth_%d" % config]["mean_macro_f1"] >= best_macro - 0.01
    ]
    best_accuracy_near_best = max(
        results["trees_%d_depth_%d" % config]["mean_accuracy"] for config in near_best
    )
    eligible = [
        config for config in near_best
        if results["trees_%d_depth_%d" % config]["mean_accuracy"] >= best_accuracy_near_best - 0.01
    ] or near_best
    # Upper-bound node count is a training-only proxy for compactness.
    selected = min(eligible, key=lambda config: (
        config[0] * ((2 ** (config[1] + 1)) - 1),
        -results["trees_%d_depth_%d" % config]["mean_macro_f1"],
        -results["trees_%d_depth_%d" % config]["mean_accuracy"],
    ))
    print("Selected compact RF by grouped CV:", selected, flush=True)

    final_ceiling, final_thresholds = bench.training_stats(timelines, set(train_ids))
    training_rows = []
    for timeline in timelines:
        if timeline["participant_id"] in train_ids:
            rows = bench.make_features(timeline, final_ceiling, final_thresholds)
            training_rows.extend(rows)
    X_train = np.asarray([row[0] for row in training_rows], dtype=float)
    y_train = np.asarray([row[1] for row in training_rows])
    final_pipeline = _pipeline(*selected)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        final_pipeline.fit(X_train, y_train)
    forest, active, model_version = _export_module(
        final_pipeline, selected, final_thresholds, final_ceiling
    )
    REFERENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "pipeline": final_pipeline,
        "train_participant_ids": train_ids,
        "test_participant_ids": bench.TEST_IDS,
        "feature_names": bench.FEATURES,
        "feature_version": "features.v3.1.edge-immobility",
        "selected": selected,
        "thresholds": final_thresholds,
        "ceiling": final_ceiling,
    }, REFERENCE_PATH, compress=3)

    node_count = sum(estimator.tree_.node_count for estimator in forest.estimators_)
    tree_table_bytes = node_count * (1 + 4 + 4 + 4 + len(forest.classes_) * 4)
    tree_table_bytes += (len(forest.estimators_) + 1) * 4
    imputer_bytes = len(active) * 4
    ring_bytes = (19 * 300 * 4) + (73 * 4) + 1024
    source_bytes = MODEL_PATH.stat().st_size
    feature_source_bytes = (ROOT / "firmware/pico_w/edge_features.py").stat().st_size
    # Include the embedded source/constants as a conservative allowance in
    # addition to the decoded flat tables, feature ring, and scratch objects.
    estimated_ram = (tree_table_bytes + imputer_bytes + ring_bytes
                     + source_bytes + feature_source_bytes + 8192)
    summary = {
        "model_version": model_version,
        "feature_version": "features.v3.1.edge-immobility",
        "feature_count": len(bench.FEATURES),
        "selected": {"n_estimators": selected[0], "max_depth": selected[1],
                     "min_samples_leaf": 5, "max_features": "sqrt",
                     "class_weight": "balanced", "random_state": 42},
        "selection_rule": "smallest theoretical forest within 0.01 of best 5-fold mean macro-F1 and within 0.01 accuracy of the best model in that group; test data excluded",
        "cv": results,
        "cv_best_mean_macro_f1": best_macro,
        "cv_best_mean_accuracy": best_accuracy,
        "train_participant_ids": train_ids,
        "held_out_test_participant_ids": bench.TEST_IDS,
        "test_evaluation_performed": False,
        "train_only_normalization_ceiling": final_ceiling,
        "train_only_pressure_thresholds": final_thresholds,
        "forest_node_count": int(node_count),
        "model_source_bytes": int(source_bytes),
        "model_source_kb": round(source_bytes / 1024.0, 2),
        "feature_source_bytes": int(feature_source_bytes),
        "estimated_model_plus_feature_ram_bytes": int(estimated_ram),
        "estimated_model_plus_feature_ram_kb": round(estimated_ram / 1024.0, 2),
        "estimated_table_bytes": int(tree_table_bytes + imputer_bytes),
        "estimated_feature_ring_bytes": int(ring_bytes),
        "flash_capacity_bytes": 4 * 1024 * 1024,
        "sram_capacity_bytes": 520 * 1024,
        "model_fits_flash": source_bytes < 4 * 1024 * 1024,
        "estimated_ram_fits_sram": estimated_ram < 520 * 1024,
        "reference_pipeline": str(REFERENCE_PATH.relative_to(ROOT)),
        "schema_note": "This CV-only export does not score the fixed holdout; run screen_pico_edge_holdout.py for the requested compact-size threshold.",
    }
    METRICS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
