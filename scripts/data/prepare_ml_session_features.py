"""Offline causal features from a full Phase 3 export; no automatic ground truth."""

import argparse

from backend.app.services.ml_training import MLDatasetBuilder

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="New versioned session feature CSV plus manifest; no training"
    )
    parser.add_argument("input_csv")
    parser.add_argument("output_csv", help="New path, never an existing dataset")
    args = parser.parse_args()
    print(MLDatasetBuilder().build_session_dataset(args.input_csv, args.output_csv))
