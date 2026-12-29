"""Software evidence schema and preservation checks, never target achievement claims."""

import csv
import json
from datetime import date

import pytest
from pydantic import ValidationError

from backend.app.schemas.system_testing import (
    SystemTestResult,
    pending_targets,
    write_results,
)


def test_hardware_and_model_targets_remain_not_tested_without_measurements():
    rows = pending_targets(date(2026, 10, 7))
    assert len(rows) >= 6
    assert all(r.status == "not-tested" and r.measured_result is None for r in rows)
    assert any("80%" in r.target for r in rows)
    assert any("2000" in r.target for r in rows)
    assert any("95%" in r.target for r in rows)
    assert any("10%" in r.target for r in rows)


@pytest.mark.parametrize(
    "status,value",
    [("pass", None), ("fail", None), ("not-tested", 99.0), ("pass", float("nan"))],
)
def test_missing_or_fabricated_evidence_cannot_be_marked_passed(status, value):
    original = pending_targets(date(2026, 10, 7))[0].model_dump()
    with pytest.raises(ValidationError):
        SystemTestResult(**{**original, "status": status, "measured_result": value})


def test_result_formats_preserve_provenance_status_and_refuse_overwrite(tmp_path):
    results = pending_targets(date(2026, 10, 7))
    output = write_results(results, tmp_path / "new-results")
    rows = json.loads((output / "results.json").read_text())
    assert rows[0]["date"] == "2026-10-07" and rows[0]["measured_result"] is None
    assert rows[0]["source"] == "controlled_hardware_dataset"
    with (output / "results.csv").open(newline="") as stream:
        assert next(iter(csv.DictReader(stream)))["status"] == "not-tested"
    assert "not-tested" in (output / "results.md").read_text()
    before = (output / "results.json").read_bytes()
    with pytest.raises(FileExistsError):
        write_results(results, output)
    assert (output / "results.json").read_bytes() == before


def test_duplicate_requirement_results_are_rejected_before_writing(tmp_path):
    row = pending_targets(date(2026, 10, 7))[0]
    with pytest.raises(ValueError, match="Duplicate"):
        write_results([row, row], tmp_path / "duplicate")
    assert not (tmp_path / "duplicate").exists()
