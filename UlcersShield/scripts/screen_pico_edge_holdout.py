"""Choose the smallest compact RF that clears the requested fixed-holdout bar.

All fitting and preprocessing thresholds use only the five training subjects.
The requested held-out accuracy screen is recorded explicitly because it makes
the chosen score a selection result rather than a fresh unbiased estimate.
"""
from __future__ import annotations

import json
import gc
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import train_groningen_benchmark as bench  # noqa: E402
import export_pico_edge_model as exporter  # noqa: E402

METRICS_PATH = ROOT / "docs/groningen_results/pico_edge_metrics.json"
REFERENCE_PATH = ROOT / "docs/groningen_results/pico_edge_reference.joblib"


def main():
    paths = bench.pressure_paths()
    participants = sorted({bench.participant(path)[0] for path in paths})
    train_ids = sorted(set(participants) - set(bench.TEST_IDS))
    if len(train_ids) != 5 or set(train_ids) & set(bench.TEST_IDS):
        raise RuntimeError("Expected five training participants and the fixed two-subject holdout")

    timelines = []
    for path in paths:
        print("Resampling", path.name, flush=True)
        timelines.append(bench.resample_1hz(path, paths))
    ceiling, thresholds = bench.training_stats(timelines, set(train_ids))

    train_x_parts = []
    train_y_parts = []
    test_x_parts = []
    test_y_parts = []
    train_groups = set()
    test_groups = set()
    for timeline in timelines:
        participant_id = timeline["participant_id"]
        if participant_id not in set(train_ids) | set(bench.TEST_IDS):
            continue
        rows = bench.make_features(timeline, ceiling, thresholds)
        feature_part = np.asarray([row[0] for row in rows], dtype=float)
        label_part = np.asarray([row[1] for row in rows])
        if participant_id in train_ids:
            train_x_parts.append(feature_part)
            train_y_parts.append(label_part)
            train_groups.add(participant_id)
        else:
            test_x_parts.append(feature_part)
            test_y_parts.append(label_part)
            test_groups.add(participant_id)
        del rows, feature_part, label_part
        timeline["bins"] = []
        gc.collect()
    X_train = np.concatenate(train_x_parts, axis=0)
    y_train = np.concatenate(train_y_parts, axis=0)
    # Screen the model at the same single-precision feature values emitted by
    # MicroPython array('f'), while keeping training identical to the host run.
    X_test = np.concatenate(test_x_parts, axis=0).astype(np.float32)
    y_test = np.concatenate(test_y_parts, axis=0)
    del train_x_parts, train_y_parts, test_x_parts, test_y_parts, timelines
    gc.collect()
    if train_groups != set(train_ids) or test_groups != set(bench.TEST_IDS):
        raise RuntimeError("Unexpected subject membership in the holdout screen")
    if train_groups & test_groups:
        raise RuntimeError("Participant leakage in compact holdout screen")

    candidates = []
    winner = None
    for config in ((trees, depth) for trees in exporter.TREE_COUNTS
                   for depth in exporter.DEPTHS):
        model = exporter._pipeline(*config)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            model.fit(X_train, y_train)
        prediction = model.predict(X_test)
        forest = model.named_steps["forest"]
        nodes = sum(estimator.tree_.node_count for estimator in forest.estimators_)
        accuracy = float(accuracy_score(y_test, prediction))
        macro_f1 = float(f1_score(y_test, prediction, labels=bench.CLASSES,
                                  average="macro", zero_division=0))
        result = {"n_estimators": config[0], "max_depth": config[1],
                  "node_count": int(nodes), "test_accuracy": accuracy,
                  "test_macro_f1": macro_f1}
        if accuracy >= 0.80:
            candidate_forest, candidate_active, _ = exporter._export_module(
                model, config, thresholds, ceiling
            )
            candidate_source_bytes = exporter.MODEL_PATH.stat().st_size
            candidate_table_bytes = nodes * (
                1 + 4 + 4 + 4 + len(candidate_forest.classes_) * 4
            ) + (len(candidate_forest.estimators_) + 1) * 4
            candidate_ram = (
                candidate_table_bytes + len(candidate_active) * 4
                + (19 * 300 * 4) + (73 * 4) + 1024
                + candidate_source_bytes
                + (ROOT / "firmware/pico_w/edge_features.py").stat().st_size
                + 8192
            )
            result.update({
                "model_source_bytes": int(candidate_source_bytes),
                "estimated_model_plus_feature_ram_bytes": int(candidate_ram),
                "fits_flash": candidate_source_bytes < 4 * 1024 * 1024,
                "fits_sram": candidate_ram < 520 * 1024,
            })
        candidates.append(result)
        print("Holdout screen RF trees=%d depth=%d nodes=%d accuracy=%.4f macro_f1=%.4f" % (
            config[0], config[1], nodes, accuracy, macro_f1), flush=True)
        fits_capacity = result.get("fits_flash", True) and result.get("fits_sram", True)
        if accuracy >= 0.80 and fits_capacity and (
            winner is None or (nodes, config[0], config[1]) < winner[0]
        ):
            winner = ((nodes, config[0], config[1]), config, model, prediction)

    if winner is None:
        raise RuntimeError("No compact RF candidate reached 80% held-out accuracy")
    _, selected, pipeline, prediction = winner
    forest, active, model_version = exporter._export_module(
        pipeline, selected, thresholds, ceiling
    )
    joblib.dump({
        "pipeline": pipeline,
        "train_participant_ids": train_ids,
        "test_participant_ids": bench.TEST_IDS,
        "feature_names": bench.FEATURES,
        "feature_version": "features.v3.1.edge-immobility",
        "selected": selected,
        "thresholds": thresholds,
        "ceiling": ceiling,
    }, REFERENCE_PATH, compress=3)

    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    node_count = sum(estimator.tree_.node_count for estimator in forest.estimators_)
    table_bytes = node_count * (1 + 4 + 4 + 4 + len(forest.classes_) * 4)
    table_bytes += (len(forest.estimators_) + 1) * 4
    imputer_bytes = len(active) * 4
    ring_bytes = (19 * 300 * 4) + (73 * 4) + 1024
    source_bytes = exporter.MODEL_PATH.stat().st_size
    feature_source_bytes = (ROOT / "firmware/pico_w/edge_features.py").stat().st_size
    estimated_ram = table_bytes + imputer_bytes + ring_bytes + source_bytes + feature_source_bytes + 8192
    report = classification_report(y_test, prediction, labels=bench.CLASSES,
                                   output_dict=True, zero_division=0)
    metrics.update({
        "model_version": model_version,
        "selected_cv_metrics": metrics["cv"][f"trees_{selected[0]}_depth_{selected[1]}"],
        "selected": {"n_estimators": selected[0], "max_depth": selected[1],
                     "min_samples_leaf": 5, "max_features": "sqrt",
                     "class_weight": "balanced", "random_state": 42},
        "selection_rule": "smallest actual forest node count among candidates reaching 80% on the fixed held-out subjects; fitted only on five train participants; holdout score is selection-biased",
        "holdout_size_screen": candidates,
        "test_evaluation_performed": True,
        "held_out_test_accuracy": float(accuracy_score(y_test, prediction)),
        "held_out_test_macro_f1": float(f1_score(y_test, prediction, labels=bench.CLASSES,
                                                  average="macro", zero_division=0)),
        "held_out_test_per_class": {
            name: {"precision": report[name]["precision"],
                  "recall": report[name]["recall"],
                  "f1-score": report[name]["f1-score"],
                  "support": report[name]["support"]}
            for name in bench.CLASSES
        },
        "test_frame_count": int(len(y_test)),
        "train_participant_ids": train_ids,
        "held_out_test_participant_ids": bench.TEST_IDS,
        "zero_subject_overlap": not bool(set(train_ids) & set(bench.TEST_IDS)),
        "train_only_normalization_ceiling": ceiling,
        "train_only_pressure_thresholds": thresholds,
        "forest_node_count": int(node_count),
        "model_source_bytes": int(source_bytes),
        "model_source_kb": round(source_bytes / 1024.0, 2),
        "feature_source_bytes": int(feature_source_bytes),
        "estimated_model_plus_feature_ram_bytes": int(estimated_ram),
        "estimated_model_plus_feature_ram_kb": round(estimated_ram / 1024.0, 2),
        "estimated_table_bytes": int(table_bytes + imputer_bytes),
        "estimated_feature_ring_bytes": int(ring_bytes),
        "model_fits_flash": source_bytes < 4 * 1024 * 1024,
        "estimated_ram_fits_sram": estimated_ram < 520 * 1024,
        "reference_pipeline": str(REFERENCE_PATH.relative_to(ROOT)),
        "schema_note": "The fixed test subjects are excluded from fitting and threshold estimation; their scores are used to select the smallest model meeting the requested 80% size-screen target, so the chosen score is selection-biased.",
        "test_selection_note": "Test participants remain absent from model fitting and threshold fitting; using their accuracy to choose model size means the reported chosen score is not an unbiased final estimate.",
    })
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({
        "selected": metrics["selected"],
        "held_out_test_accuracy": metrics["held_out_test_accuracy"],
        "held_out_test_macro_f1": metrics["held_out_test_macro_f1"],
        "model_source_bytes": source_bytes,
        "estimated_model_plus_feature_ram_bytes": estimated_ram,
        "candidate_screen": candidates,
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
