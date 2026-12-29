"""Pure software quadrant fixtures and checksum-verified real PUBLIC MAT data."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from backend.app.schemas.datasets import PublicRegionRecord
from backend.app.services.public_pressure_dataset import (
    derive_public_dataset,
    extract_public_frames,
    quadrant_means,
)
from scripts.data.fetch_pmd_sample import fetch

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data/public/physionet_pmd_1_0_0_sample/experiment-i/S1/1.txt"
SHA = "9b67bd23c0e07c4fba2100dff137dfe9045d18aa508f61a25ec6ef02433adf29"


@pytest.fixture
def public_records():
    if not SAMPLE.exists():
        pytest.skip(
            "Download documented public sample first; tests never fetch over the network"
        )
    return extract_public_frames(SAMPLE, "experiment-i/S1/1.txt", SHA)


def test_quadrants_use_every_cell_with_explicit_software_fixture():
    matrix = np.arange(2048).reshape(
        32, 64
    )  # Software arithmetic, no sensor/source claim.
    regions = quadrant_means(matrix)
    assert [r["mean_mat_units"] for r in regions] == [495.5, 527.5, 1519.5, 1551.5]
    assert all(r["cell_count"] == 512 for r in regions)
    assert sum(r["mean_mat_units"] for r in regions) / 4 == matrix.mean()
    sparse = np.zeros((32, 64))
    sparse[0, 0] = 512
    assert (
        quadrant_means(sparse)[0]["mean_mat_units"] == 1
    )  # Zeros included, not active-cell mean.


@pytest.mark.parametrize(
    "matrix",
    [
        np.zeros((64, 32)),
        np.full((32, 64), -1),
        np.full((32, 64), np.nan),
        np.full((32, 64), np.inf),
    ],
)
def test_invalid_matrix_rejected(matrix):
    with pytest.raises(ValueError):
        quadrant_means(matrix)


def test_real_sample_format_range_provenance_and_labels(public_records):
    records, summary = public_records
    assert summary == {
        "frame_count": 82,
        "columns_per_frame": 2048,
        "observed_min": 0.0,
        "observed_max": 3841.0,
        "cells_above_published_range": 915,
        "frames_above_published_range": 81,
    }
    assert all(
        r.source == "public_pressure_mat"
        and r.participant_id == "S1"
        and r.session_id is None
        for r in records
    )
    assert all(r.posture_code == 1 and r.posture_label == "Supine" for r in records)
    assert all(
        not r.selected_for_ml_preparation and r.acquisition_timestamp is None
        for r in records
    )
    assert records[-1].nominal_elapsed_seconds == 81.0
    assert (
        sum("published_0_1000_range_exceeded" in r.quality_flags for r in records) == 81
    )
    frames = np.loadtxt(SAMPLE)
    for index, record in enumerate(records):
        assert sum(r.mean_mat_units for r in record.regions) / 4 == pytest.approx(
            frames[index].mean()
        )
        assert record.source_sha256 == hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
        assert (
            "p1_raw" not in record.model_dump()
            and record.value_unit == "source_mat_units_unverified"
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"participant_id": "S2"},
        {"posture_code": 2},
        {"posture_label": "LOW"},
        {"source": "hardware"},
        {"source_url": "https://example.com"},
        {"license_uri": "unknown"},
        {"quality_flags": []},
        {"selected_for_ml_preparation": True},
        {"nominal_elapsed_seconds": 99.0},
    ],
)
def test_public_schema_preserves_identity_labels_and_quality(public_records, changes):
    value = public_records[0][0].model_dump()
    with pytest.raises(ValidationError):
        PublicRegionRecord.model_validate({**value, **changes})


def test_public_schema_requires_four_disjoint_regions(public_records):
    value = public_records[0][0].model_dump()
    value["regions"][1] = value["regions"][0]
    with pytest.raises(ValidationError):
        PublicRegionRecord.model_validate(value)


def test_public_outputs_originals_license_and_overwrite_protection(
    public_records, tmp_path
):
    original = SAMPLE.read_bytes()
    manifest = derive_public_dataset(
        SAMPLE, "experiment-i/S1/1.txt", SHA, tmp_path / "derived"
    )
    assert SAMPLE.read_bytes() == original
    assert not any(
        manifest[k]
        for k in (
            "labels_renamed",
            "split_assigned",
            "training_run",
            "feature_extraction_run",
        )
    )
    with (tmp_path / "derived/four_regions.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert (
        len(rows) == 82
        and rows[0]["participant_id"] == "S1"
        and rows[0]["session_id"] == ""
    )
    assert (
        rows[0]["posture_label"] == "Supine"
        and rows[0]["selected_for_ml_preparation"] == "False"
    )
    for line in (tmp_path / "derived/four_regions.jsonl").read_text().splitlines():
        PublicRegionRecord.model_validate_json(line)
    assert (
        "Open Data Commons Attribution"
        in (tmp_path / "derived/ATTRIBUTION.md").read_text()
    )
    assert "license_uri" in manifest
    with pytest.raises(FileExistsError):
        derive_public_dataset(
            SAMPLE, "experiment-i/S1/1.txt", SHA, tmp_path / "derived"
        )
    with pytest.raises(ValueError, match="SHA256"):
        extract_public_frames(SAMPLE, "experiment-i/S1/1.txt", "0" * 64)
    with pytest.raises(ValueError, match="Experiment I"):
        extract_public_frames(SAMPLE, "experiment-ii/S1/1.txt", SHA)
    with pytest.raises(FileExistsError):
        fetch(tmp_path / "derived")  # No network call occurs for existing paths.
    manifest_path = (
        ROOT / "data/public/physionet_pmd_1_0_0_sample/download_manifest.json"
    )
    download = json.loads(manifest_path.read_text())
    assert download["verified_record_sha256"] == SHA
