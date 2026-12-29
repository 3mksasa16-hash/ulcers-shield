"""Preparation provenance, not a new ML feature or label contract."""

import re
from typing import Literal

from pydantic import Field, StrictBool, StrictInt, model_validator

from backend.app.schemas.collection import StrictContract

PUBLIC_POSTURES = {
    1: "Supine",
    2: "Right",
    3: "Left",
    4: "Right",
    5: "Right",
    6: "Left",
    7: "Left",
    8: "Supine",
    9: "Supine",
    10: "Supine",
    11: "Supine",
    12: "Supine",
    13: "Right Fetus",
    14: "Left Fetus",
    15: "Supine",
    16: "Supine",
    17: "Supine",
}
PUBLIC_BASE_URL = "https://physionet.org/files/pmd/1.0.0/"
PUBLIC_LICENSE_URI = "https://physionet.org/content/pmd/view-license/1.0.0/"


class PreparedSessionRecord(StrictContract):
    dataset_source: Literal["own_hardware_declared", "simulation"]
    quality_policy: Literal["phase4.strict.v1"]
    selected_for_ml_preparation: StrictBool
    exclusion_reasons: list[str]
    original_csv_row: dict[str, str]

    @model_validator(mode="after")
    def consistent_selection(self):
        if self.selected_for_ml_preparation != (not self.exclusion_reasons):
            raise ValueError("Selected rows cannot carry exclusion reasons")
        expected = (
            "simulation"
            if self.original_csv_row.get("source") == "simulation"
            else "own_hardware_declared"
        )
        if self.selected_for_ml_preparation and (
            self.original_csv_row.get("source") not in ("hardware", "simulation")
            or self.dataset_source != expected
        ):
            raise ValueError("Preparation source must preserve original source")
        return self


class PublicRegion(StrictContract):
    region_id: Literal["Q_UL", "Q_UR", "Q_LL", "Q_LR"]
    row_start: StrictInt = Field(ge=0)
    row_stop: StrictInt = Field(gt=0)
    column_start: StrictInt = Field(ge=0)
    column_stop: StrictInt = Field(gt=0)
    mean_mat_units: float = Field(ge=0, strict=True)
    cell_count: StrictInt = Field(gt=0)


class PublicRegionRecord(StrictContract):
    schema_version: Literal["phase4.public_regions.v1"]
    source: Literal["public_pressure_mat"]
    dataset_id: Literal["physionet_pmd"]
    dataset_version: Literal["1.0.0"]
    participant_id: str = Field(pattern=r"^S(?:[1-9]|1[0-3])$")
    session_id: None  # The source does not provide an independent session ID.
    source_record_id: str
    source_url: str
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    frame_index: StrictInt = Field(ge=0)
    nominal_elapsed_seconds: float = Field(ge=0, strict=True)
    nominal_sampling_hz: Literal[1.0]
    acquisition_timestamp: None
    posture_code: StrictInt = Field(ge=1, le=17)
    posture_label: Literal["Supine", "Right", "Left", "Right Fetus", "Left Fetus"]
    extraction_id: Literal["quadrant_mean_32rows_64cols_c_order_v1"]
    matrix_rows: Literal[32]
    matrix_columns: Literal[64]
    value_unit: Literal["source_mat_units_unverified"]
    regions: list[PublicRegion] = Field(min_length=4, max_length=4)
    quality_flags: list[str]
    selected_for_ml_preparation: Literal[False]
    license_uri: str

    @model_validator(mode="after")
    def four_disjoint_regions(self):
        match = re.fullmatch(
            r"experiment-i/(S(?:[1-9]|1[0-3]))/([1-9]|1[0-7])\.txt",
            self.source_record_id,
        )
        if (
            not match
            or match[1] != self.participant_id
            or int(match[2]) != self.posture_code
        ):
            raise ValueError(
                "Participant and posture must preserve the original file identity"
            )
        if (
            self.source_url != PUBLIC_BASE_URL + self.source_record_id
            or self.license_uri != PUBLIC_LICENSE_URI
        ):
            raise ValueError("Original source URL and license URI are required")
        if self.posture_label != PUBLIC_POSTURES[
            self.posture_code
        ] or self.nominal_elapsed_seconds != float(self.frame_index):
            raise ValueError(
                "Original posture mapping and nominal 1 Hz elapsed time are required"
            )
        if not {
            "index_layout_assumption_unverified",
            "source_physical_units_unverified",
        }.issubset(self.quality_flags):
            raise ValueError("Unverified layout and physical units must remain flagged")
        expected = (
            ("Q_UL", 0, 16, 0, 32),
            ("Q_UR", 0, 16, 32, 64),
            ("Q_LL", 16, 32, 0, 32),
            ("Q_LR", 16, 32, 32, 64),
        )
        actual = tuple(
            (r.region_id, r.row_start, r.row_stop, r.column_start, r.column_stop)
            for r in self.regions
        )
        if actual != expected or any(r.cell_count != 512 for r in self.regions):
            raise ValueError(
                "Four fixed disjoint 512-cell index quadrants are required"
            )
        return self
