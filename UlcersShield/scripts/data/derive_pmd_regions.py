"""python -m scripts.data.derive_pmd_regions INPUT SOURCE_RECORD SHA256 NEW_DIRECTORY"""

import argparse
import json

from backend.app.services.public_pressure_dataset import derive_public_dataset


def main():
    parser = argparse.ArgumentParser(
        description="Derive four index quadrants from an original PMD Experiment I file"
    )
    parser.add_argument("input_file")
    parser.add_argument(
        "source_record_id", help="Original experiment-i/S*/posture.txt path"
    )
    parser.add_argument("sha256", help="Official source-file checksum")
    parser.add_argument("output_directory", help="Must not already exist")
    args = parser.parse_args()
    print(
        json.dumps(
            derive_public_dataset(
                args.input_file,
                args.source_record_id,
                args.sha256,
                args.output_directory,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
