"""Prototype requirement evidence; software measurements never verify hardware."""

import csv
import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class SystemTestResult(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    requirement_id: str
    target: str
    measured_result: float | None
    unit: str
    status: Literal["pass", "fail", "not-tested"]
    date: date
    method: str
    source: Literal[
        "software_simulation",
        "prototype_hardware",
        "controlled_hardware_dataset",
        "deployed_cloud",
    ]
    notes: str

    @model_validator(mode="after")
    def evidence_required(self):
        if (self.status == "not-tested") != (self.measured_result is None):
            raise ValueError(
                "Not-tested requires null measurement; pass/fail requires measured evidence"
            )
        if not all(
            (self.requirement_id, self.target, self.unit, self.method, self.notes)
        ):
            raise ValueError("Target, identity, units, method and notes are required")
        return self


def pending_targets(assessed_date):
    definitions = [
        (
            "R1_AI_ACCURACY",
            ">=80% grouped final-test accuracy",
            "percent",
            "controlled_hardware_dataset",
            "Untouched grouped test after eligible real-data training",
            "Phase 6 pending; zero eligible hardware sessions; model incompatible",
        ),
        (
            "R2_END_TO_END",
            "<=2000 ms physical sensor-to-dashboard",
            "ms",
            "prototype_hardware",
            "Common-clock controlled load to dashboard presentation measurement",
            "No synchronized physical endpoints; software timings are separate",
        ),
        (
            "R3_WIRELESS",
            ">=95% telemetry success",
            "percent",
            "prototype_hardware",
            "Unique accepted sequence numbers / attempts in a declared Wi-Fi run",
            "Pico W wireless operation not physically verified; retries do not inflate successes",
        ),
        (
            "R4_REPEATABILITY",
            "<=10% repeated identical-load variation",
            "percent",
            "prototype_hardware",
            "Per P1-P4, sample SD / mean baseline-corrected response * 100; report n and uncertainty",
            "Final ADC and normalization/calibration pending; near-zero mean is not assessable",
        ),
        (
            "R5_ALERT_RELIABILITY",
            "100% expected HIGH/EMERGENCY alerts in controlled valid cases",
            "percent",
            "prototype_hardware",
            "Expected alerts observed / predeclared controlled cases, including cooldown escalation",
            "Software checks cannot establish physical reliability; fault diagnostics are separate",
        ),
        (
            "R6_DASHBOARD_DISPLAY",
            ">=95% correct display of valid accepted packets",
            "percent",
            "prototype_hardware",
            "Matched device/sequence/corners/risk/source in displayed snapshots / valid accepted packets",
            "Physical/cloud display run not tested; software rendering evidence is separate",
        ),
        (
            "R7_CLOUD_TRANSFER",
            "Successful authenticated HTTPS telemetry and dashboard reception",
            "percent",
            "deployed_cloud",
            "Controlled trace through actually deployed endpoint",
            "No deployment or demonstrated cloud transfer",
        ),
    ]
    return [
        SystemTestResult(
            requirement_id=i,
            target=t,
            measured_result=None,
            unit=u,
            status="not-tested",
            date=assessed_date,
            method=m,
            source=s,
            notes=n,
        )
        for i, t, u, s, m, n in definitions
    ]


def write_results(results, new_directory):
    directory = Path(new_directory)
    if directory.exists():
        raise FileExistsError(
            "Result directory must be new; preserve previous evidence"
        )
    rows = [r.model_dump(mode="json") for r in results]
    if len({r["requirement_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate requirement evidence identity")
    directory.mkdir(parents=True)
    (directory / "results.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf-8"
    )
    with (directory / "results.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(SystemTestResult.model_fields))
        writer.writeheader()
        writer.writerows(rows)

    def cell(value):
        return (
            str(value if value is not None else "not tested")
            .replace("|", "\\|")
            .replace("\n", " ")
        )

    columns = list(SystemTestResult.model_fields)
    lines = [
        "# System test evidence",
        "",
        "Software-only evidence is separate from physical targets.",
        "",
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    lines.extend(
        "| " + " | ".join(cell(row[c]) for c in columns) + " |" for row in rows
    )
    (directory / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return directory
