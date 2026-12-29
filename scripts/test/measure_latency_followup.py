"""Fresh-process, temporary-DB latency evidence; never physical end-to-end timing."""

import argparse
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
LIMIT_MS = 2000
EVENT_PREFIX = "ULCS_LATENCY_EVENT "


def packet(index):
    value = 0.84 if index % 2 == 0 else 0.96
    return {
        "schemaVersion": "1.0",
        "packetType": "telemetry",
        "deviceId": f"SIM-LATENCY-{index // 2:04d}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sequenceNumber": index % 2,
        "pressureSensors": [
            {
                "sensorId": f"P{i}",
                "zone": zone,
                "raw": 1000,
                "normalized": value,
                "status": "normal",
            }
            for i, zone in enumerate(
                ("upper_left", "upper_right", "lower_left", "lower_right"), 1
            )
        ],
        "temperature": {"available": True, "celsius": 25.0},
        "system": {"mode": "simulation", "deviceState": "monitoring", "faults": []},
    }


def emit(event, **values):
    print(EVENT_PREFIX + json.dumps({"event": event, **values}), flush=True)


def heavy_modules():
    return {
        name: name in sys.modules for name in ("joblib", "numpy", "scipy", "sklearn")
    }


def worker(mode, requests, profile_path=None):
    begin = perf_counter()
    if "backend.app.db.session" in sys.modules:
        raise RuntimeError(
            "Worker requires a fresh interpreter before any backend import"
        )
    with tempfile.TemporaryDirectory(prefix="ulcs-latency-db-") as directory:
        owned = Path(directory).resolve()
        database = owned / "software.db"
        url = "sqlite:///" + database.as_posix()
        os.environ.update(
            {
                "ULCS_DATABASE_URL": url,
                "ULCS_ENV": "development",
                "ULCS_SEED_ADMIN": "false",
                "ULCS_SIMULATION_ENABLED": "true",
                "ULCS_JWT_SECRET": "latency-software-fixture-only",
                "ULCS_CORS_ORIGINS": '["http://localhost:5173"]',
            }
        )
        sys.path.insert(0, str(ROOT))
        phase = perf_counter()
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy import select
        from sqlalchemy.engine import make_url

        framework_ms = (perf_counter() - phase) * 1000

        phase = perf_counter()
        if mode == "application":
            from backend.app.main import app
        else:
            from backend.app.api.v1.router import api_router

            app = FastAPI()
            app.include_router(api_router)
        from backend.app.db.session import Base, SessionLocal, engine
        from backend.app.models import Alert, Device
        from backend.app.services import ml_inference

        backend_ms = (perf_counter() - phase) * 1000
        # Check the cached engine itself, not just the environment, before any DB writes.
        if engine.url != make_url(url) or not Path(
            engine.url.database
        ).resolve().is_relative_to(owned):
            raise RuntimeError(
                "Refusing any database outside this worker's owned temporary directory"
            )
        phase = perf_counter()
        if mode == "phase7_router":
            Base.metadata.create_all(engine)
        explicit_schema_ms = (perf_counter() - phase) * 1000
        inspection_events = []
        original_inspect = ml_inference.inspect_artifact

        def timed_inspect(*args, **kwargs):
            inspection_profile = None
            if profile_path and not inspection_events:
                import cProfile

                inspection_profile = cProfile.Profile()
                inspection_profile.enable()
            start = perf_counter()
            try:
                return original_inspect(*args, **kwargs)
            finally:
                inspection_events.append(
                    {"elapsed_ms": (perf_counter() - start) * 1000}
                )
                if inspection_profile:
                    inspection_profile.disable()
                    inspection_profile.dump_stats(str(profile_path) + ".inspection")

        ml_inference.inspect_artifact = timed_inspect
        phase = perf_counter()
        rows = []
        with TestClient(app) as client:
            lifespan_ms = (perf_counter() - phase) * 1000
            before = heavy_modules()
            emit(
                "ready",
                mode=mode,
                pid=os.getpid(),
                temporary_database=str(database),
                engine_database=str(engine.url.database),
                framework_import_ms=framework_ms,
                backend_import_ms=backend_ms,
                explicit_schema_ms=explicit_schema_ms,
                client_and_lifespan_ms=lifespan_ms,
                worker_start_to_ready_ms=(perf_counter() - begin) * 1000,
                heavy_modules_before_first_request=before,
                readiness_scope="TestClient context entered; no TCP server, model preload or authenticated login",
            )
            profiler = None
            if profile_path:
                import cProfile

                profiler = cProfile.Profile()
            for index in range(requests):
                payload = packet(index)
                device = payload["deviceId"]
                expected = "HIGH" if index % 2 == 0 else "EMERGENCY"
                inspection_start = len(inspection_events)
                if profiler and index == 0:
                    profiler.enable()
                start = perf_counter()
                response = client.post(
                    f"/api/v1/devices/{device}/telemetry", json=payload
                )
                posted = perf_counter()
                latest = client.get(f"/api/v1/devices/{device}/telemetry/latest")
                end = perf_counter()
                if profiler and index == 0:
                    profiler.disable()
                # Correctness and alert queries are outside the original POST+GET boundary.
                body, snapshot = response.json(), latest.json()
                correct = (
                    response.status_code == latest.status_code == 200
                    and body.get("status") == "accepted"
                    and body.get("riskLevel") == expected
                    and body["mlPrediction"]["status"] == "unavailable"
                    and body["mlPrediction"]["riskLevel"] is None
                    and body["mlPrediction"]["confidence"] is None
                    and snapshot.get("source") == "simulation"
                    and snapshot.get("deviceId") == device
                    and snapshot.get("sequenceNumber") == index % 2
                    and snapshot["risk"]["riskLevel"] == expected
                    and snapshot.get("freshnessKnown") is True
                    and len(snapshot["readings"]) == 4
                    and all(
                        r["value"] == payload["pressureSensors"][0]["normalized"]
                        for r in snapshot["readings"]
                    )
                )
                with SessionLocal() as db:
                    record = db.scalar(
                        select(Device).where(Device.device_uid == device)
                    )
                    alerts = list(
                        db.scalars(
                            select(Alert).where(
                                Alert.device_id == record.id, Alert.type == "pressure"
                            )
                        )
                    )
                    alert_correct = (
                        len(alerts) == 1 and alerts[0].context["riskLevel"] == expected
                    )
                row = {
                    "index": index,
                    "cold_first_request": index == 0,
                    "post_ms": (posted - start) * 1000,
                    "get_ms": (end - posted) * 1000,
                    "pair_ms": (end - start) * 1000,
                    "artifact_inspections": inspection_events[inspection_start:],
                    "post_status": response.status_code,
                    "get_status": latest.status_code,
                    "correct": correct,
                    "alert_correct": alert_correct,
                    "ai_status": body["mlPrediction"]["status"],
                    "within_2000_ms": (end - start) * 1000 <= LIMIT_MS,
                }
                rows.append(row)
                emit("request", mode=mode, row=row)
            if profiler:
                # ASGI endpoints run in a worker thread; this profile covers the caller thread.
                profiler.dump_stats(profile_path)
            after = heavy_modules()
        ml_inference.inspect_artifact = original_inspect
        engine.dispose()
        emit(
            "result",
            mode=mode,
            pid=os.getpid(),
            rows=rows,
            heavy_modules_after_requests=after,
            environment={
                "python": sys.version,
                "executable": sys.executable,
                "os": platform.platform(),
                "machine": platform.machine(),
                "logical_cpu_count": os.cpu_count(),
                "versions": {
                    name: importlib.metadata.version(name)
                    for name in (
                        "fastapi",
                        "starlette",
                        "httpx",
                        "sqlalchemy",
                        "pydantic",
                        "joblib",
                        "scikit-learn",
                        "numpy",
                        "scipy",
                    )
                },
            },
            source="software_simulation",
            physical_latency_measured=False,
            completed_utc=datetime.now(timezone.utc).isoformat(),
        )


def run_child(directory, name, mode, requests):
    launched = perf_counter()
    ready = result = None
    streamed_rows = []
    with (
        (directory / f"{name}.stderr.log").open("x", encoding="utf-8") as stderr,
        (directory / f"{name}.stdout.log").open("x", encoding="utf-8") as stdout,
        subprocess.Popen(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                mode,
                "--requests",
                str(requests),
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=stderr,
            text=True,
            encoding="utf-8",
        ) as process,
    ):
        for line in process.stdout:
            stdout.write(line)
            stdout.flush()
            if not line.startswith(EVENT_PREFIX):
                continue  # Preserve real application's ordinary HTTP logs too.
            event = json.loads(line[len(EVENT_PREFIX) :])
            if event["event"] == "ready":
                ready = {
                    **event,
                    "process_launch_to_ready_signal_ms": (perf_counter() - launched)
                    * 1000,
                }
            elif event["event"] == "result":
                result = event
            elif event["event"] == "request":
                streamed_rows.append(event["row"])
        code = process.wait(timeout=120)
    record = {
        "run": name,
        "mode": mode,
        "exit_code": code,
        "ready": ready,
        "result": result,
        "streamed_rows": streamed_rows,
        "process_total_ms": (perf_counter() - launched) * 1000,
    }
    (directory / f"{name}.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    if code or result is None or ready is None:
        raise RuntimeError(
            f"Worker failed; retained {name} logs/result; no replacement run"
        )
    return record


def run_stage(directory, stage, runs=5, application_runs=3, requests=10):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    records = []
    for mode, count in (("phase7_router", runs), ("application", application_runs)):
        for number in range(1, count + 1):
            name = f"{mode}-{number:02d}"
            record = run_child(directory, name, mode, requests)
            records.append(record)
            print(
                json.dumps(
                    {
                        "stage": stage,
                        "run": name,
                        "startup_to_ready_ms": record["ready"][
                            "process_launch_to_ready_signal_ms"
                        ],
                        "cold_pair_ms": record["result"]["rows"][0]["pair_ms"],
                        "maximum_pair_ms": max(
                            row["pair_ms"] for row in record["result"]["rows"]
                        ),
                    }
                ),
                flush=True,
            )
    report = {
        "stage": stage,
        "limit_ms": LIMIT_MS,
        "planned_router_runs": runs,
        "planned_application_runs": application_runs,
        "requests_per_run": requests,
        "cold_definition": "new independent Python interpreter and module cache; OS filesystem cache uncontrolled",
        "all_runs_retained": True,
        "records": records,
    }
    (directory / "stage.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", choices=("phase7_router", "application"))
    parser.add_argument("--directory", type=Path)
    parser.add_argument("--stage", choices=("before", "after"))
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--application-runs", type=int, default=3)
    parser.add_argument("--requests", type=int, default=10)
    parser.add_argument("--profile-path", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.requests, args.profile_path)
    else:
        if (
            not args.directory
            or not args.stage
            or min(args.runs, args.application_runs) < 0
            or args.runs + args.application_runs < 1
            or args.requests < 2
        ):
            parser.error(
                "Choose a new directory/stage, at least one independent run and at least two requests"
            )
        run_stage(
            args.directory, args.stage, args.runs, args.application_runs, args.requests
        )
