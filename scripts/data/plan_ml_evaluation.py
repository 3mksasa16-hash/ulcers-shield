"""Write a new reservation or explicit infeasibility result; never train/evaluate."""

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from backend.app.services.ml_training import MLTrainingService


def write_plan(dataset_path, output_path):
    target = Path(output_path)
    if target.exists():
        raise FileExistsError("A reservation/report must not be overwritten")
    try:
        _, plan = MLTrainingService().prepare_evaluation(dataset_path)
        result = {"feasible": True, **asdict(plan)}
    except ValueError as exc:
        result = {"feasible": False, "reason": str(exc), "seed": 42}
    result.update(
        input_sha256=hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest(),
        final_test_evaluated=False,
        serving_artifact_created=False,
    )
    with target.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Reserve groups before selection, or record why evaluation is infeasible"
    )
    parser.add_argument("dataset_csv")
    parser.add_argument("new_plan_json")
    args = parser.parse_args()
    result = write_plan(args.dataset_csv, args.new_plan_json)
    print("feasible" if result["feasible"] else "not feasible: " + result["reason"])
