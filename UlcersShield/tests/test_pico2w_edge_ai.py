"""Parity, accuracy and MicroPython syntax check for the exported Pico model."""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import train_groningen_benchmark as bench
from firmware.pico_w import edge_features, edge_model
from firmware.pico_w.acquisition import ADS1115PressureAcquisition
from firmware.pico_w.telemetry import build_packet
from backend.app.schemas.collection import V2TelemetryPacket


def test_pico2w_edge_ai_parity_accuracy_and_micro_python_compatibility():
    metrics_path = ROOT / "docs/groningen_results/pico_edge_metrics.json"
    reference_path = ROOT / "docs/groningen_results/pico_edge_reference.joblib"
    assert metrics_path.is_file() and reference_path.is_file()
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    reference = joblib.load(reference_path)
    assert reference["train_participant_ids"] == metrics["train_participant_ids"]
    assert reference["test_participant_ids"] == bench.TEST_IDS
    assert not set(reference["train_participant_ids"]) & set(reference["test_participant_ids"])

    paths = bench.pressure_paths()
    test_paths = [path for path in paths if bench.participant(path)[0] in bench.TEST_IDS]
    records = []
    for path in test_paths:
        timeline = bench.resample_1hz(path, paths)
        rows, _ = bench.make_features(
            timeline, reference["ceiling"], reference["thresholds"], set()
        )
        buffer = edge_features.CausalFeatureBuffer(
            reference["thresholds"]["asymmetry_median"],
            reference["thresholds"]["concentration_median"],
        )
        row_index = 0
        previous_time = None
        for timestamp, matrix, posture in timeline["bins"]:
            elapsed = 1 if previous_time is None else max(1, timestamp - previous_time)
            gap = previous_time is not None and elapsed != 1
            vector = buffer.update(
                bench.raw_quadrants(matrix, reference["ceiling"]),
                gap=gap,
                elapsed_seconds=elapsed,
            )
            if posture is not None:
                expected = rows[row_index]
                row_index += 1
                for index, (left, right) in enumerate(zip(expected[0], vector)):
                    if np.isnan(left) and np.isnan(right):
                        continue
                    assert abs(float(left) - float(right)) <= 2e-5, (
                        path.name, timestamp, index, left, right
                    )
                records.append((vector, expected[1], expected[2]))
            previous_time = timestamp
        assert row_index == len(rows)

    X = np.asarray([record[0] for record in records], dtype=float)
    y = np.asarray([record[1] for record in records])
    sklearn_prediction = reference["pipeline"].predict(X)
    edge_prediction = np.asarray([edge_model.predict(record[0]) for record in records])
    parity = float(np.mean(sklearn_prediction == edge_prediction))
    accuracy = float(np.mean(edge_prediction == y))
    assert parity >= 0.999, "Pico and scikit-learn predictions diverged"
    assert accuracy >= 0.80, "Held-out Groningen accuracy is below 80%"
    assert set(np.unique(y)) == set(bench.CLASSES)

    class FakeADS1115:
        def read(self, channel):
            return (1000, 3000, 6000, 9000)[channel]

    acquisition = ADS1115PressureAcquisition(
        FakeADS1115(), (0, 1, 2, 3), (0, 0, 0, 0),
        (10000, 10000, 10000, 10000),
    )
    frame = acquisition.read()
    device_features = edge_features.CausalFeatureBuffer(
        reference["thresholds"]["asymmetry_median"],
        reference["thresholds"]["concentration_median"],
    ).update(frame["model_values"])
    prediction = edge_model.predict_detail(device_features)
    packet = build_packet(
        "pico-edge-host-test", "host-test-boot", 0, acquisition, 1,
        frame=frame, ai_prediction=prediction,
        environment_frame={"available": False},
    )
    parsed = V2TelemetryPacket.model_validate(packet)
    assert parsed.onDeviceAi.riskClass == prediction["risk_class"]
    assert set(parsed.onDeviceAi.probabilities) == set(bench.CLASSES)

    allowed = {
        "edge_features.py": {"array", "math"},
        "edge_model.py": {"array", "math", "struct", "binascii", "ubinascii"},
    }
    for filename, permitted in allowed.items():
        module_path = ROOT / "firmware/pico_w" / filename
        source = module_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=filename)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        assert imported <= permitted, (filename, imported - permitted)
        assert not {"numpy", "scipy", "sklearn"} & imported

    with tempfile.TemporaryDirectory(prefix="pico2w-mpy-") as temp_dir:
        model_bytecode_bytes = None
        for filename in ("edge_features.py", "edge_model.py"):
            source = ROOT / "firmware/pico_w" / filename
            target = Path(temp_dir) / (source.stem + ".mpy")
            subprocess.run(
                [sys.executable, "-m", "mpy_cross", "-o", str(target), str(source)],
                check=True,
                capture_output=True,
                text=True,
            )
            assert target.is_file() and target.stat().st_size > 0
            if filename == "edge_model.py":
                model_bytecode_bytes = target.stat().st_size

    metrics["test_evaluation_performed"] = True
    metrics["held_out_test_accuracy"] = accuracy
    metrics["test_prediction_parity"] = parity
    metrics["test_prediction_parity_percent"] = parity * 100.0
    metrics["model_bytecode_bytes"] = model_bytecode_bytes
    metrics["model_bytecode_kb"] = round(model_bytecode_bytes / 1024.0, 2)
    metrics["test_frame_count"] = len(records)
    metrics["test_class_counts"] = {name: int(np.sum(y == name)) for name in bench.CLASSES}
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps({
        "held_out_test_accuracy": accuracy,
        "test_prediction_parity": parity,
        "test_frame_count": len(records),
        "selected": metrics["selected"],
        "model_source_kb": metrics["model_source_kb"],
        "estimated_model_plus_feature_ram_kb": metrics["estimated_model_plus_feature_ram_kb"],
    }, indent=2))
