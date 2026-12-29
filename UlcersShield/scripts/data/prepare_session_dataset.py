"""python -m scripts.data.prepare_session_dataset INPUT.csv NEW_OUTPUT_DIRECTORY"""

import argparse
import json

from backend.app.services.dataset_preparation import prepare_session_dataset


def main():
    parser = argparse.ArgumentParser(
        description="Validate and quality-screen a Phase 3 CSV without feature extraction or training"
    )
    parser.add_argument("input_csv")
    parser.add_argument("output_directory", help="Must not already exist")
    args = parser.parse_args()
    print(
        json.dumps(
            prepare_session_dataset(args.input_csv, args.output_directory), indent=2
        )
    )


if __name__ == "__main__":
    main()
