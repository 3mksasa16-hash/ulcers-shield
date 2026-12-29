"""Temporary SQLite + in-process HTTP software evidence, never physical latency."""

import argparse
import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean
from time import perf_counter


def measure(assessed_date, new_output_dir, samples=40):
    if Path(new_output_dir).exists():
        raise FileExistsError("Evidence directory must not exist")
    if not 4 <= samples <= 1000:
        raise ValueError("Use 4..1000 declared software cases")
    with tempfile.TemporaryDirectory(prefix="ulcs-phase7-bench-") as temporary:
        # Set isolation BEFORE backend imports, irrespective of a shell's original URL.
        os.environ["ULCS_DATABASE_URL"] = "sqlite:///" + str(
            Path(temporary) / "software.db"
        ).replace("\\", "/")
        os.environ["ULCS_ENV"] = "development"
        os.environ["ULCS_SEED_ADMIN"] = "false"
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy.engine import make_url

        from backend.app.api.v1.router import api_router
        from backend.app.db.session import Base, engine
        from backend.app.schemas.system_testing import (
            SystemTestResult,
            pending_targets,
            write_results,
        )

        if engine.url != make_url(os.environ["ULCS_DATABASE_URL"]):
            raise RuntimeError(
                "Backend was already imported with another database; run this benchmark in a fresh process"
            )
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(api_router)
        timings, snapshots, accepted, correct, alert_correct = [], [], 0, 0, 0
        with TestClient(app) as client:
            for i in range(samples):
                # Each pair explicitly tests HIGH -> EMERGENCY inside cooldown.
                device = f"SIM-SOFTWARE-BENCH-{i // 2:04d}"
                value = 0.84 if i % 2 == 0 else 0.96
                expected = "HIGH" if i % 2 == 0 else "EMERGENCY"
                packet = {
                    "schemaVersion": "1.0",
                    "packetType": "telemetry",
                    "deviceId": device,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "sequenceNumber": i % 2,
                    "pressureSensors": [
                        {
                            "sensorId": f"P{j}",
                            "zone": zone,
                            "raw": 1000,
                            "normalized": value,
                            "status": "normal",
                        }
                        for j, zone in enumerate(
                            ("upper_left", "upper_right", "lower_left", "lower_right"),
                            1,
                        )
                    ],
                    "temperature": {"available": True, "celsius": 25.0},
                    "system": {
                        "mode": "simulation",
                        "deviceState": "monitoring",
                        "faults": [],
                    },
                }
                start = perf_counter()
                response = client.post(
                    f"/api/v1/devices/{device}/telemetry", json=packet
                )
                latest = client.get(f"/api/v1/devices/{device}/telemetry/latest")
                timings.append((perf_counter() - start) * 1000)
                if (
                    response.status_code == 200
                    and response.json().get("status") == "accepted"
                ):
                    accepted += 1
                if latest.status_code == 200:
                    body = latest.json()
                    snapshots.append(body)
                    valid = (
                        body["deviceId"] == device
                        and body["sequenceNumber"] == i % 2
                        and body["source"] == "simulation"
                        and body["risk"]["riskLevel"] == expected
                        and len(body["readings"]) == 4
                        and all(r["value"] == value for r in body["readings"])
                        and body["freshnessKnown"]
                    )
                    correct += int(valid)
                    # Read the current device's actual persisted alert, not an expected/fabricated result.
                    from sqlalchemy import select

                    from backend.app.db.session import SessionLocal
                    from backend.app.models import Alert, Device

                    with SessionLocal() as db:
                        record = db.scalar(
                            select(Device).where(Device.device_uid == device)
                        )
                        events = list(
                            db.scalars(
                                select(Alert).where(
                                    Alert.device_id == record.id,
                                    Alert.type == "pressure",
                                )
                            )
                        )
                        alert_correct += int(
                            len(events) == 1
                            and events[0].context.get("riskLevel") == expected
                        )
        ordered = sorted(timings)
        p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
        results = pending_targets(assessed_date)
        for rid, target, value, unit, passed, method, notes in [
            (
                "S2_ASGI_RESPONSE",
                "<=2000 ms software POST + snapshot GET p95",
                p95,
                "ms",
                p95 <= 2000,
                "perf_counter around TestClient POST plus GET, temporary SQLite",
                f"n={samples}; mean={mean(timings):.3f} ms; max={max(timings):.3f} ms; no TCP/Wi-Fi/sensor/browser timing",
            ),
            (
                "S2_ASGI_MAXIMUM",
                "<=2000 ms for every software POST + snapshot GET",
                max(timings),
                "ms",
                max(timings) <= 2000,
                "Maximum of all perf_counter intervals, including the first request",
                f"n={samples}; cold request retained; software only, not sensor-to-dashboard latency",
            ),
            (
                "S3_API_ACCEPTANCE",
                "100% declared valid software fixtures",
                100 * accepted / samples,
                "percent",
                accepted == samples,
                "HTTP acceptance count / attempted software packets",
                f"{accepted}/{samples}; explicit simulation source; not wireless success",
            ),
            (
                "S5_ALERT_CASES",
                "100% software HIGH/EMERGENCY cases and cooldown pairs",
                100 * alert_correct / samples,
                "percent",
                alert_correct == samples,
                "Read actual persisted alert state for each controlled software packet",
                f"{alert_correct}/{samples}; no physical load tests",
            ),
            (
                "S6_API_DISPLAY_CONTRACT",
                "100% correct software snapshot contracts",
                100 * correct / samples,
                "percent",
                correct == samples,
                "Verify accepted packet identity, sequence, four values, source, risk and receipt metadata",
                f"{correct}/{samples}; UI rendering measured separately; not physical display reliability",
            ),
        ]:
            results.append(
                SystemTestResult(
                    requirement_id=rid,
                    target=target,
                    measured_result=value,
                    unit=unit,
                    status="pass" if passed else "fail",
                    date=assessed_date,
                    method=method,
                    source="software_simulation",
                    notes=notes,
                )
            )
        output = write_results(results, new_output_dir)
        # Explicit software snapshots are temporary test input, not project datasets.
        fixture = (
            Path(tempfile.mkdtemp(prefix="ulcs-phase7-snapshots-"))
            / "accepted_software_snapshots.json"
        )
        fixture.write_text(json.dumps(snapshots), encoding="utf-8")
        (output / "software_timing_details.json").write_text(
            json.dumps(
                {
                    "samples": samples,
                    "durations_ms": timings,
                    "software_snapshot_fixture": str(fixture),
                    "physical_latency_measured": False,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        engine.dispose()
        return {
            "output": str(output),
            "fixture": str(fixture),
            "p95_ms": p95,
            "accepted": accepted,
            "correct": correct,
            "alert_correct": alert_correct,
            "samples": samples,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_output_directory")
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--samples", type=int, default=40)
    args = parser.parse_args()
    print(
        json.dumps(
            measure(args.date, args.new_output_directory, args.samples), indent=2
        )
    )
