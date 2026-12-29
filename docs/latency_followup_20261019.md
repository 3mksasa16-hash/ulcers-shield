# First-request latency follow-up

Assessed 2026-10-19, Africa/Cairo. **The existing <=2000 ms every-request software requirement passes in the after-fix measurements.** The historical Phase 7 first request, **2,429.48 ms (fail)**, and p95 **58.16 ms** remain unchanged in the [original evidence](phase7_system_results/software_timing_details.json). This is software evidence, not physical sensor-to-dashboard latency.

## Boundaries and reproduction

The [original benchmark](../scripts/test/measure_software_phase7.py) starts perf_counter immediately before TestClient POST to the v1 telemetry route and stops immediately after GET of that device's latest snapshot. The pair includes request encoding, in-process ASGI dispatch, validation, ORM first use and database operations, deterministic RiskEngine, any executed lazy imports/model deserialization, and response serialization. Packet construction and correctness/alert checks are outside the timer.

It **excludes** interpreter/process startup, framework/backend imports performed during setup, schema creation, TestClient initialization/lifespan, authentication/login/admin seeding, real TCP/Wi-Fi, physical sensing and frontend rendering. There is no authenticated login in this test. Its bare FastAPI/router setup does not run the real application's startup hook. Lazy ML imports triggered inside POST were therefore included even though setup imports were excluded.

The new [harness](../scripts/test/measure_latency_followup.py) measures that same pair, with additional POST/GET and artifact-inspection intervals. Each child owns a new temporary SQLite database, sets configuration before importing the backend, and checks the actual cached engine URL against that owned directory before schema writes. No development server was launched. Two modes use the Phase 7 router setup or the actual application including its startup hook; admin seeding is disabled. All packets are explicitly simulation, with no collection/training sessions created.

Before and after: sequential fresh Python interpreters, five router processes and three actual-application processes per stage, ten pairs each (one process-cold and nine warm). Cold means a fresh interpreter/module cache, **not a flushed operating-system cache**. [Every interval](latency_followup_20261019/requests.csv), [raw runs](latency_followup_20261019/manifest.json), environment and UTC completion timestamps are retained. Eight completed baseline runs preceded the production edit. One initial application attempt failed because ordinary HTTP logs broke the harness's original JSON parser; no reliable timings survived. Its [error and disposition](latency_followup_20261019/before/application-01.instrumentation-failure.json) are retained. Logger-safe capture was fixed before collecting the three completed baseline application runs; that failed attempt is not a pass or a numeric latency observation.

Repeat against the current code, choosing a new output directory each time:

    .venv311/Scripts/python.exe scripts/test/measure_latency_followup.py --stage after --directory C:/Temp/ulcs-latency-new-run --runs 5 --application-runs 3 --requests 10

Environment: Windows build 26200, Python 3.11.15 AMD64, Intel Core 5 210H (8 cores/12 logical processors); FastAPI 0.142.2, Starlette 1.7.0, HTTPX 0.28.1, SQLAlchemy 2.1.1. Full versions are in the [summary](latency_followup_20261019/summary.json). OS cache, power state and background load were uncontrolled. No packages were changed.

## Cause and smallest fix

V1 has no explicit collection session, so causal ML features are unavailable. Nevertheless, predict previously called inspect_artifact first: it imported joblib and deserialized the historical incompatible forest, importing NumPy/SciPy/scikit-learn, before returning unavailable. It repeated inspection on subsequent calls. Artifact inspection accounted for **89.66–98.97%** of each completed baseline cold pair. A separate [endpoint-thread profile](latency_followup_20261019/profile-before-summary.json) measured 3,064.99 ms inspection within a 3,254.93 ms pair; joblib.load consumed 2,738.68 ms, chiefly unpickling/importing estimator classes. Profile overhead is retained and excluded from the unprofiled comparison, not discarded.

The sole production change moves the existing no-features return before artifact inspection in [ml_inference.py](../backend/app/services/ml_inference.py). Scoped valid features still undergo all artifact/version/approval/source checks. Unscoped/faulted results retain unavailable status, no class and no confidence; model name/version are now null because no artifact was inspected. The model-status route still reports the historical artifact as incompatible. AI remains unavailable and Phase 6 training pending.

There is **no startup change or model preload**. Heavy ML modules were absent before the first request in both stages; after the fix they remained absent after all requests, and inspection calls fell from 80 to zero. This removes unnecessary work rather than relocating its delay. Model-status inspection and valid-session model initialization remain unchanged and outside this v1 paired-request benchmark.

## Measurements

All times below are milliseconds. Every cold value and all warm intervals are retained in CSV/JSON, including the slowest 18,076.03 ms baseline observation. No slow numeric sample was excluded.

| Stage / setup | Cold pairs: count; min–max | Warm pairs: count; median / maximum | Process launch to ready: min–max |
| --- | --- | --- | --- |
| Before / Phase 7 router | 5; 2,766.81–18,076.03 | 45; 91.21 / 147.84 | 2,558.76–4,956.11 |
| Before / actual application | 3; 2,729.37–3,985.89 | 27; 57.53 / 72.46 | 2,688.74–3,342.10 |
| After / Phase 7 router | 5; 83.74–173.05 | 45; 17.55 / 27.59 | 1,351.55–1,738.97 |
| After / actual application | 3; 90.70–117.39 | 27; 17.92 / 23.27 | 1,590.15–2,718.43 |

[Startup intervals](latency_followup_20261019/startup.csv) use a parent timer started just before log-file opening/Popen and stopped when the ready event is parsed after TestClient enters its context. This includes launch preparation, interpreter, imports, setup/lifespan and signal delivery; worker phase timings are also retained. It is not TCP-listener readiness. It has no supplied target and is assessed separately, with no startup pass claim. Startup still reached **2,718.43 ms** after the fix. Differences between stages are observational; the guard did not change startup code, and cache/load effects were not controlled.

The [unchanged original benchmark rerun](latency_followup_20261019/original-benchmark-after/results.json), in another fresh process with 40 pairs, measured **first/maximum 90.70 ms; p95 42.37 ms**. Its 39 warm pairs had median 24.55 ms and maximum 42.37 ms. Acceptance, snapshots and persisted alerts were 40/40 correct. That original script does not assert AI status; the new harness and regression tests do.

Against the unchanged maximum requirement: all eight completed baseline cold pairs **failed**; all **120 after-fix pairs passed**, including nine independent first requests. The evidence contains 160 primary pairs, 40 original-script rerun pairs and two separately marked profiled pairs: **202 available numeric pairs**, plus the disclosed failed instrumentation attempt. P95 uses the original capped, zero-based floor(0.95*n) order statistic. These finite observations do not guarantee latency on every host or workload.

## Correctness, changes and preservation

The [focused run](latency_followup_20261019/focused-tests.log) passed **26 tests**, with 15 retained deprecation warnings: v1 detection/API behavior, cooldown escalation, explicit-session/temporal feature handling, unavailable AI, incompatible model handling and blocked final training. Five new checks prevent model inspection for unscoped/faulted samples and require compatibility inspection for valid scoped samples. Ruff and diff whitespace checks passed. No training fixture was fitted; no broad firmware/frontend suite was rerun because those implementations were unchanged. The v2 collection code is unchanged and is not the subject of these timing measurements.

Files changed:

- [ML inference](../backend/app/services/ml_inference.py): move the existing feature-availability gate.
- [Latency harness](../scripts/test/measure_latency_followup.py): independent processes, isolated databases and separate startup timing.
- [Focused tests](../tests/backend/test_ml_inference_latency.py): prevent unnecessary initialization and retain compatibility checks.
- [Current results table](results.md), this follow-up report and its new evidence directory.

[Artifact manifest](latency_followup_20261019/manifest.json) lists evidence and source hashes. Historical Phase 7/8 reports, timing evidence, datasets, calibration and model artifacts were preserved.

[Byte-hash verification](latency_followup_20261019/protection.json) compared all 669 pre-existing inventoried files. Only the authorized ML source and current results document changed. Working SQLite database and persistent recovery copy both retain SHA-256 **96eaf40b4144f33eb3648012a6fc6d4795ede8eaf94497361a007eb64bf5e5b7**, with no WAL/SHM/journal sidecars added. They were never opened through SQLite by this work. Database recovery remains unresolved, including eleven overwritten device metadata records; no rows were recovered or removed.

Physical sensor-to-dashboard latency, Pico W sensing/calibration/wireless remain **not physically verified**; cloud transfer is **not tested**. Authenticated/network/browser timing, concurrency, large historical databases and cold model-status requests were not measured. The small fix supports the recorded software requirement only. No hardware assumptions, datasets, calibration, models, deployment or AI feature/label semantics changed.
