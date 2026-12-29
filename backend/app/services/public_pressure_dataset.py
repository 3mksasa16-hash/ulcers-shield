"""Public mat index-region demo; never generates Pico W/Velostat telemetry."""

import csv
import hashlib
import json
import re
from pathlib import Path

from backend.app.schemas.datasets import (
    PUBLIC_BASE_URL,
    PUBLIC_LICENSE_URI,
    PUBLIC_POSTURES,
    PublicRegionRecord,
)

BASE_URL = PUBLIC_BASE_URL
LICENSE_URI = PUBLIC_LICENSE_URI
ATTRIBUTION = "Contains information from A Pressure Map Dataset for In-bed Posture Classification (PhysioNet PMD v1.0.0), available under the Open Data Commons Attribution License v1.0."
POSTURES = PUBLIC_POSTURES
REGIONS = (
    ("Q_UL", 0, 16, 0, 32),
    ("Q_UR", 0, 16, 32, 64),
    ("Q_LL", 16, 32, 0, 32),
    ("Q_LR", 16, 32, 32, 64),
)


def quadrant_means(matrix):
    """Pure index-region arithmetic, also testable with explicit software fixtures."""
    import numpy as np

    matrix = np.asarray(matrix)
    if matrix.shape != (32, 64) or not np.isfinite(matrix).all() or (matrix < 0).any():
        raise ValueError("Expected a finite nonnegative 32 x 64 matrix")
    return [
        {
            "region_id": rid,
            "row_start": r0,
            "row_stop": r1,
            "column_start": c0,
            "column_stop": c1,
            "mean_mat_units": float(matrix[r0:r1, c0:c1].mean()),
            "cell_count": 512,
        }
        for rid, r0, r1, c0, c1 in REGIONS
    ]


def extract_public_frames(input_path, source_record_id, expected_sha256):
    match = re.fullmatch(
        r"experiment-i/(S(?:[1-9]|1[0-3]))/([1-9]|1[0-7])\.txt", source_record_id
    )
    if not match:
        raise ValueError(
            "Only documented Experiment I participant/posture paths are supported"
        )
    data = Path(input_path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise ValueError("Source SHA256 does not match the official record checksum")
    import io

    import numpy as np

    frames = np.loadtxt(io.BytesIO(data), ndmin=2)
    if (
        frames.shape[1] != 2048
        or len(frames) == 0
        or not np.isfinite(frames).all()
        or (frames < 0).any()
    ):
        raise ValueError(
            "Expected finite nonnegative Experiment I frames with 2048 cells"
        )
    participant_id, code = match[1], int(match[2])
    records = []
    for index, frame in enumerate(frames):
        # Explicit index-layout assumption. Anatomical/top/bottom orientation and
        # the source flattening order are not established by the text file alone.
        matrix = frame.reshape(32, 64, order="C")
        regions = quadrant_means(matrix)
        flags = [
            "index_layout_assumption_unverified",
            "source_physical_units_unverified",
        ]
        if frame.max() > 1000:
            flags.append("published_0_1000_range_exceeded")
        records.append(
            PublicRegionRecord(
                schema_version="phase4.public_regions.v1",
                source="public_pressure_mat",
                dataset_id="physionet_pmd",
                dataset_version="1.0.0",
                participant_id=participant_id,
                session_id=None,
                source_record_id=source_record_id,
                source_url=BASE_URL + source_record_id,
                source_sha256=digest,
                frame_index=index,
                nominal_elapsed_seconds=float(index),
                nominal_sampling_hz=1.0,
                acquisition_timestamp=None,
                posture_code=code,
                posture_label=POSTURES[code],
                extraction_id="quadrant_mean_32rows_64cols_c_order_v1",
                matrix_rows=32,
                matrix_columns=64,
                value_unit="source_mat_units_unverified",
                regions=regions,
                quality_flags=flags,
                selected_for_ml_preparation=False,
                license_uri=LICENSE_URI,
            )
        )
    summary = {
        "frame_count": len(frames),
        "columns_per_frame": 2048,
        "observed_min": float(frames.min()),
        "observed_max": float(frames.max()),
        "cells_above_published_range": int((frames > 1000).sum()),
        "frames_above_published_range": int((frames.max(axis=1) > 1000).sum()),
    }
    return records, summary


def derive_public_dataset(
    input_path, source_record_id, expected_sha256, output_directory
):
    records, summary = extract_public_frames(
        input_path, source_record_id, expected_sha256
    )
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    columns = [
        "source",
        "dataset_id",
        "dataset_version",
        "participant_id",
        "session_id",
        "source_record_id",
        "source_url",
        "source_sha256",
        "frame_index",
        "nominal_elapsed_seconds",
        "nominal_sampling_hz",
        "acquisition_timestamp",
        "posture_code",
        "posture_label",
        "extraction_id",
        "matrix_rows",
        "matrix_columns",
        "value_unit",
        *[r[0] + "_mean_mat_units" for r in REGIONS],
        "quality_flags_json",
        "selected_for_ml_preparation",
        "license_uri",
    ]
    with (
        (output / "four_regions.csv").open("x", encoding="utf-8", newline="") as stream,
        (output / "four_regions.jsonl").open("x", encoding="utf-8") as jsonl,
    ):
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for record in records:
            data = record.model_dump(mode="json")
            jsonl.write(json.dumps(data, separators=(",", ":")) + "\n")
            regions = data.pop("regions")
            flags = data.pop("quality_flags")
            data.pop("schema_version")
            data["quality_flags_json"] = json.dumps(flags)
            data.update(
                {
                    region["region_id"] + "_mean_mat_units": region["mean_mat_units"]
                    for region in regions
                }
            )
            writer.writerow(data)
    manifest = {
        "schema_version": "phase4.public_manifest.v1",
        "purpose": "public_pressure_mat_transform_demo_not_training_ready",
        "source": "public_pressure_mat",
        "dataset_id": "physionet_pmd",
        "version": "1.0.0",
        "source_record_id": source_record_id,
        "source_url": BASE_URL + source_record_id,
        "source_sha256": expected_sha256,
        "original_session_id_available": False,
        "acquisition_timestamps_available": False,
        "nominal_sampling_hz": 1,
        "index_layout": "Assumed C-order 32 rows x 64 columns; not confirmed anatomical orientation",
        "operation": "Mean of every cell in each of four disjoint 16 x 32 index quadrants; no clipping or normalization",
        "attribution": ATTRIBUTION,
        "license_uri": LICENSE_URI,
        "publication_doi": "10.1109/BHI.2017.7897206",
        "dataset_doi": "10.13026/C2W09K",
        "posture_mapping_source": "experiment-info.docx, Experiment 1 Data properties embedded image2.png",
        "labels_renamed": False,
        "split_assigned": False,
        "feature_extraction_run": False,
        "training_run": False,
        **summary,
        "output_sha256": {
            name: hashlib.sha256((output / name).read_bytes()).hexdigest()
            for name in ("four_regions.csv", "four_regions.jsonl")
        },
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (output / "ATTRIBUTION.md").write_text(
        ATTRIBUTION
        + "\n\nDataset: https://physionet.org/content/pmd/1.0.0/\n\nLicense: "
        + LICENSE_URI
        + "\n\nOriginal publication: M. Baran Pouyan, J. Birjandtalab, M. Heydarzadeh, M. Nourani, S. Ostadabbas. A pressure map dataset for posture and subject analytics. BHI 2017. DOI 10.1109/BHI.2017.7897206.\n\nPhysioNet citation: see the dataset landing page's standard citation. This derived data retains source units, participant and posture/file identities; it is not Velostat/Pico W data.\n",
        encoding="utf-8",
    )
    return manifest
