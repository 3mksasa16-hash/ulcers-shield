"""Write a new read-only data readiness audit; never generate or train."""

import argparse
import json
from pathlib import Path

from backend.app.services.ml_readiness import audit_data


def write_readiness(data_dir, output_path):
    target = Path(output_path)
    if target.exists():
        raise FileExistsError("A readiness report must not be overwritten")
    result = audit_data(data_dir)
    with target.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Audit existing hardware training readiness without collecting/training"
    )
    parser.add_argument("data_directory")
    parser.add_argument("new_report_json")
    args = parser.parse_args()
    result = write_readiness(args.data_directory, args.new_report_json)
    print(
        result["decision"]
        + ": final training pending; no model or final-test evaluation created"
    )
