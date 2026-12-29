# Ulcers Shield software: detailed implementation report

**Prepared:** 2026-11-11 (Africa/Cairo)  
**Scope:** Read-only review of the current project source, configuration, tests, and reports. This document describes the software that exists and its recorded verification. It does not claim that tests were run for this report, that the Pico W was operated, or that this is a clinical device.

## 1. What the software does

Ulcers Shield is a local pressure-monitoring prototype with three separate functions:

1. **RiskEngine** applies fixed rules to the current detection packet and emits a deterministic prototype condition and component scores.
2. **AI Advisory Pressure-Risk Classification** is intended to apply a learned model to eligible, independently labelled session data. It is currently unavailable: Phase 6 final training is pending and the preserved model is incompatible with current feature and label versions.
3. **Virtual sensing** interpolates between four PHYSICAL corner locations to draw a mathematical display grid. Interior cells are estimates, not additional sensors or measurements.

The runnable local path is a React dashboard calling a FastAPI v1 detection API, which validates packets, stores observations in SQLite, computes or accepts the packet's deterministic risk input, creates alert records, and returns a snapshot. A separate v2 path validates and stores controlled collection sessions for future review and CSV export. The prepared Pico W path speaks v2 collection telemetry, but pressure acquisition is deliberately unavailable until the team confirms the hardware.

This is a controlled prototype. LOW, MEDIUM, HIGH and EMERGENCY are not diagnoses, patient outcomes, pressure injury observations or proof of ulcer prevention. There is no active pump, actuator, redistribution or automatic adaptation implementation.

## 2. Status at a glance

| Area | Current status | What that status means |
| --- | --- | --- |
| FastAPI v1 detection, SQLite persistence, deterministic risk and alerts | Implemented; software-tested | Local software behavior has recorded tests. It does not establish physical sensor behavior. |
| Session-based v2 validation, storage, notes, quality flags and CSV | Implemented; software-tested | The backend contract can preserve declared hardware or simulation provenance. It does not authenticate a physical sensor. |
| React dashboard, interpolation, freshness and simulation controls | Implemented; software-tested | Historical Phase 7 tests cover software fixtures and JSDOM, not actual browser paint or hardware. |
| AI advisory | Unavailable; training pending | Zero eligible hardware sessions in every target class; no compatible final model. |
| Pico W firmware path | Prepared; host checks/bytecode checks reported | No physical board sensing or wireless operation has been verified. |
| ADC, wiring and P1–P4 calibration | Pending | ADS1115 is proposed only; channel wiring, pins, calibration and repeatability are not established. |
| Cloud backend and transfer | Not tested | No service was deployed and no cloud transfer was demonstrated. |
| Historical database incident | Unresolved | Identified rows were not removed/restored; original values of eleven device metadata records were not recovered. |

Evidence is split by date and scope. Phase 7 system results are from 2026-10-07. The latency follow-up on 2026-10-19 measured the same software POST-plus-snapshot boundary before and after a code fix. Phase 8 documentation checks were reported on 2026-10-18. No results in those reports imply physical verification. See [results](results.md), [Phase 7](phase7_report.md), [latency follow-up](latency_followup_20261019.md), [Phase 8](phase8_report.md), and [readiness snapshot](phase6_readiness.json).

## 3. Software layout and responsibilities

| Location | Responsibility |
| --- | --- |
| backend/app/main.py | Constructs the FastAPI application, installs CORS and validation behavior, and runs database initialization/admin-seeding startup logic. |
| backend/app/api/v1/endpoints | HTTP route groups for authentication, health, patients, devices, telemetry, sessions, risk, alerts, reports, simulation and ML status. |
| backend/app/schemas | Pydantic request/response models, strict v1 and v2 telemetry contracts, collection/session schemas and test-result schemas. |
| backend/app/models | SQLAlchemy detection/identity entities and separate session-collection entities. |
| backend/app/services | Risk, telemetry persistence, alerts, session collection, simulation, calibration audit, dataset preparation, ML labels/features/evaluation/readiness/inference and report services. |
| backend/app/db and backend/alembic | Database engine/session setup, development schema initialization and versioned migrations. |
| backend/app/security | Password hashing, token creation/validation and role dependencies. |
| dashboard/src | React/TypeScript pages, API client/types, monitoring/freshness/interpolation logic, chart, alert, map and AI components. |
| firmware/pico_w | MicroPython v2 packet creation, explicitly unavailable acquisition, Wi-Fi/socket HTTP transport and bounded retry loop. |
| arduino/UlcersShield_ESP32 and bridge | Historical ESP32/Arduino and bridge code; these do not constitute Pico W verification or an approved school controller path. |
| config | Risk thresholds, device/network defaults and historical calibration records. Runtime pressure values remain normalized. |
| docs, scripts, tests | Phase evidence, contracts, procedures, dataset/readiness utilities, reproducible checks and report artifacts. |

The recorded host stack includes Python 3.11.15, FastAPI 0.142.2, Starlette 1.7.0, Pydantic 2.13.5, SQLAlchemy 2.1.1 and SQLite for the backend; React 18.3.1, TypeScript 5.6.3 and Vite 5.4.21 for the dashboard; and MicroPython 1.29.0 as the prepared Pico W firmware target. These versions describe the latency-follow-up environment and pinned dashboard/Pico dependencies, not a claim that every backend dependency is version-pinned. See [requirements](../requirements.txt), [backend requirements](../requirements/backend.txt), [dashboard package manifest](../dashboard/package.json) and [Pico W requirements](../requirements/pico_w.txt).

## 4. Backend request and persistence flow

The application configures structured logging, loads environment settings, adds explicit-origin CORS, installs a validation-error handler, and registers the API router. Its startup hook creates missing tables and may seed an administrator when configured. SQLAlchemy sessions are provided through a dependency and routes commit or roll back their own work. Alembic holds the versioned schema history. Runtime create-all is a development convenience; it is not a substitute for reviewing and applying migrations to a known database.

For v1 detection, POST telemetry is parsed as schemaVersion 1.0, mapped to four canonical physical sensor locations, associated with a device and any active patient-device assignment, and written as sensor readings. RiskHistory stores the deterministic state/scores; MLPrediction stores advisory status and provenance even when no prediction is available. The service adds an ingestion log containing reading IDs and the matching risk-history ID, and creates or escalates alerts. Latest telemetry is assembled from the accepted receipt and returns matching readings, risk and freshness information.

The backend permits the legacy v1 packet’s optional risk object. If supplied, that deterministic sender risk is stored and used; otherwise the backend runs RiskEngine. In either case it remains deterministic monitoring data and is never treated as AI output or ML ground truth. V1 packets without an explicit collection session cannot form causal ML history. Since the latency fix, the inference path returns unavailable before inspecting a model when features are absent, avoiding an unnecessary historical-model load. The separate /ml/status route still inspects the historical artifact to report incompatibility, so the latency follow-up does not claim to optimize that endpoint.

### API route inventory

All routes are under /api/v1:

| Group | Routes |
| --- | --- |
| Health | GET /health; GET /health/version |
| Authentication | POST /auth/login; POST /auth/users; GET /auth/me |
| Patients | GET /patients; POST /patients; GET /patients/{patient_id} |
| Devices | POST /devices/register; GET /devices; GET /devices/{device_id}; POST /devices/{device_id}/heartbeat |
| Detection telemetry | POST /devices/{device_id}/telemetry; GET /devices/{device_id}/telemetry/latest; GET /devices/{device_id}/telemetry |
| Risk history | GET /devices/{device_id}/risk/latest; GET /devices/{device_id}/risk/history; GET /patients/{patient_id}/risk/history |
| Alerts | GET /alerts; POST /alerts/{alert_id}/acknowledge; POST /alerts/{alert_id}/resolve |
| Reports | GET /reports; POST /reports |
| Simulation | POST /simulation/telemetry |
| ML | GET /ml/status; GET /ml/devices/{device_id}/latest; POST /ml/dataset/simulation; POST /ml/train |
| Collection | POST /sessions; GET /sessions; GET /sessions/{session_id}; POST /sessions/{session_id}/samples; GET /sessions/{session_id}/samples; POST /sessions/{session_id}/notes; POST /sessions/{session_id}/stop; PATCH /sessions/{session_id}/samples/{sample_id}/quality; GET /sessions/{session_id}/export.csv |

The v1 latest route accepts rows and cols from 3 through 15 and defaults to 5×5. The v1 response retains the legacy pressureMap point-array shape and reports dimensions/source per point. Its calibration metadata explicitly says normalized, uncalibrated and unverified. V2 is accepted either by the session sample route or by the telemetry endpoint when session_id is supplied; without session_id, the existing v1 detection path remains available. V2 does not run RiskEngine or update dashboard history/heatmap.

### Authentication boundary

Password hashing, HS256 JWTs, the administrator/caregiver/viewer roles and role-check dependencies exist. Some management actions require roles, including user creation, patient creation, alert acknowledgement/resolution and report creation. Local monitoring reads do not require JWT authentication, and local telemetry, collection or simulation writes are not a complete authenticated public device gateway. Do not expose this prototype as a public service based on the presence of JWT helpers alone. Production configuration checks require a private 32-character-or-longer JWT secret, HTTPS origins and disabled automatic admin seeding; explicit CORS origins reject wildcard and credentialed origins. See [API access notes](api.md) and [deployment limits](deployment.md).

## 5. Telemetry contracts

### V1 detection contract

V1 is schemaVersion 1.0 and detection-only. A packet carries device ID, optional device timestamp and sequence, exactly P1–P4 with their canonical zones, a 0–4095 nonnegative raw integer, optional normalized/filtered 0–1 value, status and physical/interpolated flag; optional temperature/environment and optional deterministic risk; and system state/mode/faults. Extra fields are rejected. When neither normalized nor filtered value is supplied, pressure falls back to raw/4095. The selected filtered value takes precedence over normalized. This conversion is a transport fallback, not calibration into kPa.

The detection service enforces exactly four physical sensor identities/zones. Sensor faults/nulls and system faults feed the detector’s fault path. The latest endpoint distinguishes server receipt time from unverified device time; it refuses to treat an old record without exact reading/risk receipt identity as live. Sensor readings, deterministic risk and source are retained with the packet sequence and timestamp. Legacy battery/pump/actuator fields and fault labels are rejected/retired from this contract.

### V2 collection contract

V2 is schemaVersion 2.0, strict, extra-field-forbidden collection telemetry. It requires device ID, boot ID, nonnegative sequence, explicit source, normalized pressure-unit declaration, timestamp plus its source, ADC declaration, four ordered P1–P4 locations, system state and optional environment. A device UTC timestamp must be an RFC3339 UTC string and declare device_utc. An unsynchronized timestamp is null with backend_receipt and clock_unsynced. Source and system mode must agree.

ADC profiles are declared rather than guessed: ADS1115 is signed 16-bit two’s-complement native counts −32768…32767; RP2040 is unsigned 12-bit native counts 0…4095; SIMULATED_ADC is for simulation; unconfigured has null profile bounds. ADS1115 is supported by the schema but remains a proposed hardware choice. The validator does not allow RP2040 read_u16 scaling to masquerade as native 12-bit raw data. Hardware source cannot use SIMULATED_ADC. Valid sensors have raw and normalized 0–1 values; faulted sensors must have null normalized values and explicit fault state. An unconfigured ADC requires four null fault readings and adc_fault. It does not fabricate complete-looking values.

Optional environment ranges are −40…125 °C and 0…100% humidity, with explicit availability. Sampling metadata constrains positive configured acquisition/telemetry rates and telemetry rate cannot exceed acquisition rate. These are declared rates, not measured performance. The canonical machine-readable contract and example are [here](contracts/pico_w_telemetry.schema.json) and [here](contracts/pico_w_telemetry.example.json); examples are software fixtures, not measurements.

## 6. Session collection, quality and CSV

A session contains generated unique session ID, device ID, backend start/end timestamps, one of six controlled labels (normal, elevated, high, prolonged, increasing, recovery), nominal acquisition/telemetry sampling rates, ADC and sensor configuration, normalization identifier/description, source (hardware or simulation), firmware metadata and notes. A device may have only one active session; a reboot/boot ID change requires stopping and starting a new session. Hardware and simulation may not be mixed in a session.

Accepted samples preserve original packet JSON and sample identity, sequence, effective/acquisition/receipt timestamps and timestamp source, native raw and normalized P1–P4 values, optional temperature/humidity, source, boot ID, out-of-order and gap-before flags, usability, reason, and quality-update time. Fault samples are stored unusable. Operators can flag placement errors or interruptions without deleting source observations; sensor/ADC-fault samples cannot be restored to usable.

Sequences are unique within a session, guarded by serialized SQLite insertion and a database unique constraint. Duplicates receive conflict status and do not replace the original sample. Late packets are retained as out-of-order; gap_before records the gap observed when each packet arrived, while current missing ranges are recomputed from sorted accepted sequences. No missing rows are invented. Device time and receipt time are both retained; unsynchronized backend receipt is not relabelled as device acquisition time.

CSV export requires a stopped session and revalidates every stored v2 packet against session source, device, ADC, boot ID, timestamp, sequence and stored sensor columns. Export has a session_metadata row and sequence-ordered sample rows. A sample repeats the metadata needed to interpret it and includes packet/quality/provenance, fault, timing, raw/normalized and environmental columns. Unavailable values are blank. Spreadsheet-formula-leading text is escaped. The default export retains unusable samples with their flags; usable_only=true omits them from sample rows while preserving metadata. The original session and packet records remain recoverable. Simulation and hardware are identified separately. “Hardware” remains a sender declaration until hardware operation is separately verified.

The procedure lists condition actions and event notes, but a condition label alone is not an ML ground-truth label. See the [collection operation procedure](session_collection.md), [CSV quality preparation](dataset_preparation_phase4.md), [v2 schema](contracts/pico_w_telemetry.schema.json) and [migration 0004](../backend/alembic/versions/0004_collection_sessions.py).

## 7. SQLite data model and migrations

The detection store has users, patients, devices, patient-device assignments, sensor readings, risk history, alerts, ML prediction history, logs and reports. Collection data are isolated in collection_sessions and collection_samples. Session sample sequence is unique per session. Each stored packet and quality state remains traceable. Alembic revision 0004_collection_sessions follows 0003_detection_only and adds the two collection tables/indexes/constraints. Earlier migration history includes removal of retired battery/pump/command records.

The actual working data/sqlite/ulcers_shield.db is a historical, unversioned database that includes legacy structures and the unresolved Phase 7 incident. It must not be assumed to match the migration chain or current ORM. The Phase 7 test incident added simulation records and updated metadata; no rows were restored/deleted and prior values of eleven device records remain unavailable. Its older ZIP is not an exact restore point. This report made no SQLite connection, migration, recovery or server launch. Keep the database and the external recovery copy untouched; use a new explicitly isolated database for any future local run. Details and exact historical criteria are in [the incident report](phase7_database_incident.md) and [database guide](database.md).

The database incident audit identified 27 telemetry packet logs, 108 linked sensor-reading rows, 27 risk-history rows, 27 ML-prediction rows and nine associated pressure alerts from the earlier mis-isolated software test. Eleven pre-existing device records also had metadata changed, and their prior values remain unrecovered. No cleanup or restoration was performed; the separate incident report contains the exact row criteria.

## 8. RiskEngine, alerts and virtual map

The deterministic RiskEngine reads normalized, non-interpolated sensor values. Default configured pressure thresholds are warning 0.65, high 0.80 and critical 0.90. Temperature warning and critical values are 30 °C and 34 °C. These are prototype rules in config/thresholds.json, not measured calibration values, medical limits or learned model thresholds.

For valid pressure values, the implementation computes a pressure score from the peak versus warning threshold; pressure distribution from population standard deviation; a movement proxy from one minus the sensor range; temperature score from the configured temperature thresholds; a duration score as pressure score (or half below the high threshold); and trend score from 0.35 times mean pressure plus 0.65 times pressure score. Overall score weights are pressure 0.38, duration 0.22, temperature 0.12, movement 0.10, trend 0.10 and distribution 0.08, clamped to 0–1. A score at least 0.85 or a peak at least 0.90 returns EMERGENCY; otherwise score ≥0.65 or peak ≥0.80 returns HIGH; score ≥0.40 or peak ≥0.65 returns MEDIUM; otherwise LOW. These are deterministic calculations; the legacy duration score is a rule proxy, not measured elapsed high-pressure time. The actual timestamp-based duration is a separate ML feature and has different semantics.

If there are no valid values, the engine returns LOW unless system faults are present; any fault sets an emergency overall score of 1.0. The associated fault alert is distinct from a validated pressure-risk label. Existing fault-triggered emergency behavior is kept for v1 compatibility, but fault records cannot be relabelled as EMERGENCY ML pressure ground truth. The dashboard separates the deterministic state and fault panel from unavailable AI.

HIGH and EMERGENCY create pressure alert records. Active records are rate-limited by a 300-second cooldown; an incoming EMERGENCY upgrades an existing HIGH record in place and does not downgrade it. Temperature ≥34 °C can create a temperature alert; system faults can create a separate critical device-fault alert. Acknowledgement/resolution are stored through the alert endpoints. User-enabled sound is browser behavior and has no physical speaker verification.

P1 upper-left, P2 upper-right, P3 lower-left and P4 lower-right are the four anchor points. For normalized x/y coordinates, the bilinear estimate is (1−x)(1−y)P1 + x(1−y)P2 + (1−x)yP3 + xyP4. At resolutions 3×3, 5×5, 7×7, 10×10 and 15×15, the grid displays respectively 5, 21, 45, 96 and 221 estimated cells in addition to the four physical corners. The display changes only the mathematical grid. It neither acquires nor implies new measurements. Current dashboard code suppresses map estimates when four unique, valid, explicitly sourced physical corners are not available. Backend compatibility map behavior is not a substitute for those dashboard checks.

## 9. Dashboard behavior and browser boundary

The dashboard uses React, TypeScript, Vite, React Router, Recharts and Tailwind. Its main screen shows deterministic risk first, then four physical cards, the labelled estimated grid, pressure/risk history, optional temperature context, AI unavailable state, device/session/packet metadata, alerts and simulation controls. Settings and reports are separate pages. Simulation buttons post explicitly synthetic v1 data to the simulation API; they do not create hardware collection sessions. The API simulator supports normal, elevated_pressure, high_pressure, prolonged_high_pressure, increasing_pressure, pressure_recovery, high_temperature, sensor_fault, communication_failure and emergency scenarios. A generated request can use multiple samples and an explicit seed/start time in offline preparation; all generated values remain simulation data.

The API base is VITE_API_BASE_URL or the local http://localhost:8000/api/v1 default. Monitored device and poll/freshness timing can be configured through Vite variables. Requests have a five-second browser abort timeout. The client rejects URL credentials and non-HTTP(S) URLs; an HTTPS dashboard requires an HTTPS API. VITE variables are public browser configuration, not secret storage.

Polling defaults to 1 second; packet state becomes stale after 15 seconds and offline after 60 seconds. Freshness advances from backend receipt age plus browser monotonic elapsed time, rather than trusting an unsynchronized controller clock. Request failure marks offline. A retained value is marked last known, not live. The alert panel can collapse, emergency state is visually prominent, and sound requires user activation. Trends use existing API history and do not guarantee every packet is displayed: polling latest snapshots can skip intermediate accepted packets.

Phase 7 reported 27 dashboard behavior checks, a separate 40-packet display check and a production build. JSDOM verifies component commits, not actual browser paint, visible color correctness in every browser, audible sound or hardware-to-screen timing. See [dashboard source](../dashboard/src/pages/DashboardPage.tsx), [monitoring logic](../dashboard/src/services/monitoring.ts), [dashboard tests](../dashboard/tests/monitoring.test.tsx) and [accepted-packet test](../dashboard/tests/accepted-display.test.tsx).

## 10. AI features, labels and current inference status

The policy versions are feature schema features.v3.causal-session-time, label policy labels.v2.pressure-protocol-faults-excluded and prepared data pressure.dataset.v5.causal-protocol. Thirty ordered model inputs cover:

- Four normalized sensors: sensor_1 through sensor_4.
- Environment: temperature, humidity, temperature_available and humidity_available.
- Spatial snapshot: pressure_mean, pressure_max, pressure_min, pressure_range, pressure_variance, pressure_std, pressure_imbalance, pressure_distribution, hotspot_count, center_estimate, horizontal_gradient and vertical_gradient.
- Temporal evidence: pressure_change_rate, pressure_duration, time_above_elevated, time_above_high, temperature_change_rate, rolling_mean, rolling_max, rolling_variance, temporal_support_seconds and window_sample_count.

The extractor requires an approved fault-free P1–P4 sample with finite 0–1 values, explicit source/device/session/sample/sequence identities and a timezone-aware timestamp. Optional environment data remains missing when unavailable. Histories are scoped by source/device/session, use current and earlier valid samples only, and never borrow from a later sample or another session. A contiguous pair requires adjacent sequence numbers and a strictly positive timestamp gap no greater than 30 seconds. Sequence gaps, late/duplicate packets, invalid/flagged observations and long gaps reset or reject history under explicit rules; no default elapsed interval is substituted.

Elevated/high feature thresholds are normalized 0.65/0.80; the timestamp rolling horizon is 300 seconds. Pressure rate is the change in four-sensor mean divided by actual elapsed seconds. Temperature rate uses adjacent present temperatures and the same measured interval. Pressure duration measures time since the observed onset of an uninterrupted supported episode at maximum pressure ≥0.65. Time-above features sum only intervals whose two observed endpoints meet the respective threshold, clipping elapsed seconds to the rolling window. Rolling mean and population variance are sample-weighted over observed samples in the timestamp window; rolling maximum is the maximum observed peak. These definitions describe observation-supported features, not proof of unobserved pressure between samples. Missing feature values remain missing through feature extraction and are handled by fold-local preprocessing when training is eventually eligible.

Label creation is independent of RiskEngine and packet risk. In simulation, normal→LOW, elevated_pressure→MEDIUM, high_pressure and prolonged_high_pressure→HIGH, emergency→EMERGENCY, and high_temperature→LOW. Increasing pressure and recovery map to planned three-stage ramps under the request’s predeclared sample count. Sensor/network faults have null pressure labels; injected faults remove the target. These are protocol labels for synthetic software, not physical pressure measurements. PhysioNet posture labels are not renamed to risk categories.

The preserved historical Random Forest uses old feature-v2/label-v1 semantics. Runtime compatibility checks include feature and label versions, exact feature names/classes, source allow-list and serving approval. It is retained as history and marked incompatible. No current class or confidence is served. AI output never reuses RiskEngine score. The fixed seed-42 prospective policy reserves 25% of independent groups for one untouched test and uses three-fold grouped CV only on training groups; all classes and at least four supporting independent groups per class are a necessary starting condition. Current default training-only factories are Logistic Regression and Random Forest; the proposed complete final comparison/evaluation has not run. The readiness snapshot records zero eligible hardware sessions, zero groups for LOW/MEDIUM/HIGH/EMERGENCY, no training, no final evaluation, and no serving artifact. The training and default simulation-dataset API routes are guarded while final training is pending. Phase 6 remains pending; retraining is required after eligible reviewed data exist. See [ML policy](ml_policy_phase5.md), [model status](model_status.md), and [readiness JSON](phase6_readiness.json).

## 11. Datasets and calibration records

Data sources are kept distinct: explicit simulation fixtures for software behavior; future own hardware sessions for the controlled prototype task; and derived public pressure-mat records, which are not the project’s Velostat/ADC. The Phase 6 readiness snapshot counts the preserved simulation dataset as 1,200 rows over 40 simulation sessions; it is not a hardware dataset and carries superseded feature/label semantics. The old simulation dataset and its evaluations are not eligible current evidence. The public PMD sample is 82 frames from participant S1, sampled nominally at 1 Hz in the source description. A demonstration assumes C-order 32×64 indexing and computes four means over disjoint 16×32 quadrants (512 source cells each); orientation and physical units are unresolved. Observed values range 0–3841, and 915 cells in 81 frames exceed the publication’s stated maximum 1000. All 82 derived frames remain excluded from pressure-risk training. Their posture/source identities remain preserved; no posture class is re-labelled.

The calibration records preserve three historical one-sensor trials: 0.1 kg with ADC 908/943/938 and mean 929.7, reference 0.4 kPa; 0.2 kg with ADC 1059/1094/1089 and mean 1080.7, reference 0.8 kPa; 0.3 kg with ADC 1709/1744/1739 and mean 1730.7, with a conflicting 0.12 versus 1.2 kPa reference. The old poster caption documents 25 cm² as a stated contact-area assumption for one handmade sensor. Using F=mg, g=9.81 m/s², A=25 cm²=0.0025 m² and P=F/A gives 0.3924, 0.7848 and 1.1772 kPa. These calculations match 0.4/0.8/1.2 rounded to one decimal, but do not experimentally verify pressure. A 0.12 kPa reference at 0.3 kg implies about 245.25 cm²; the tenfold discrepancy remains unresolved. Exact sensor identity, whether those trials used onboard ESP32 ADC or an external ADS module, ADC settings and four-sensor applicability are not established. No live kPa conversion is enabled; runtime units remain normalized 0–1. Keep records and data unchanged. See [calibration evidence](calibration_audit_phase4.md) and [future P1–P4 protocol](calibration_procedure_p1_p4.md).

## 12. Pico W firmware preparation

The prepared path selects MicroPython 1.29.0 for Pico W, with optional matching mpy-cross bytecode compilation. This is a source/bytecode workflow, not a Pico SDK build, UF2 board flash or board-operation test. acquisition.py defines the sensor interface but defaults to four unavailable/null fault readings and unconfigured ADC. No GPIO, I²C channel mapping, gain, converter purchase, or normalization constants are assigned. Environment acquisition is optional and currently unavailable.

telemetry.py emits schema 2.0, a boot ID, sequence, hardware-declared source and explicit clock/fault metadata; it generates no readings. An unsynchronized clock sends null timestamp with backend receipt provenance and clock_unsynced. transport.py uses MicroPython WLAN and sockets for direct plain HTTP to a backend computer’s LAN host; TLS is not implemented in this local transport. main.py requires session/network/host configuration, maintains an increasing sequence, queues one pending packet, retries the same packet up to three attempts, counts dropped packets, treats the matching duplicate-sequence response as an accepted retry, and stops for operator correction on client validation/session rejection. There is no persistent offline queue. These source-level capabilities and host tests do not establish radio performance, physical acquisition cadence or transmission reliability. Physical sensing and wireless operation are not physically verified.

## 13. Configuration, safe operation and deployment

Backend configuration is supplied via environment settings; root .env is not automatically loaded. Relevant variables include ULCS_DATABASE_URL, ULCS_ENV, ULCS_JWT_SECRET, ULCS_SEED_ADMIN, ULCS_CORS_ORIGINS and ULCS_SIMULATION_ENABLED. The dashboard uses VITE_API_BASE_URL, VITE_DEVICE_ID, VITE_POLL_INTERVAL_MS, VITE_STALE_AFTER_MS and VITE_OFFLINE_AFTER_MS. Example files are [root environment template](../.env.example) and [hosted-backend template](env/cloud_backend.env.example). Hosted settings are preparation only. The firmware’s configured transport targets direct local HTTP and cannot currently demonstrate the production HTTPS path in those hosted settings.

Do not start a backend with the default database URL: it points to the preserved historical database and startup can create/write tables. Do not migrate/recover/delete against the working database or recovery copies during report review. A future rehearsal must choose a new empty temporary or reviewed database, set ULCS_DATABASE_URL before importing/launching backend code, and verify the target path. The local project does not have a deployed cloud service, hosted migration, measured HTTPS path or authenticated device gateway. No deployment claim is supported. See [database protection](database.md), [deployment](deployment.md) and [isolated demo draft](exhibition/demo_script.md).

## 14. Verification record and known limits

### Reported historical software checks

Phase 7 reported 295 backend/firmware-host tests, 27 dashboard checks, a separate one-test/40-packet accepted-display check and a successful TypeScript/Vite production build. Its build retained a bundle-size warning. Firmware tests are host-side; dashboard tests use simulated/software fixtures. A browser automation visual check was unavailable. Phase 8 ran documentation consistency checks: the report records 97 Markdown files and 420 local links checked with no missing links; it explicitly did not rerun application tests, migrations, firmware build or services. These are dated prior results, not commands executed for this report.

### Latency history

Phase 7 measured an in-process TestClient POST plus latest-snapshot GET: n=40, p95 58.16 ms, mean 102.89 ms, maximum/first request 2,429.48 ms. The all-request software maximum ≤2 seconds failed. Its timer excluded process start, imports/schema setup completed before the timer, auth and frontend rendering; lazy ML imports and model loading triggered by POST were included. It was never physical sensor-to-dashboard timing.

The 2026-10-19 follow-up found that v1 observations without a usable session feature window still loaded/unpickled the historical incompatible model before returning unavailable. The fix returns unavailable before artifact inspection when causal features are absent; valid scoped features retain artifact compatibility checks. Across nine independent fresh-process starts and 120 after-fix software pairs, the maximum was 173.05 ms and every measured pair met the unchanged ≤2-second software target. The unchanged original benchmark rerun measured a 90.70 ms first request and 42.37 ms p95. Startup-to-TestClient-ready timing was measured separately and reached 2,718.43 ms; it has no project target and is not TCP server readiness. The original Phase 7 failure remains preserved in the results table. See [full measurement boundaries and logs](latency_followup_20261019.md).

### Targets not measured physically

The project’s target list includes grouped AI accuracy ≥80%, physical sensor-to-dashboard response ≤2 seconds, wireless success ≥95%, per-sensor repeated-load variation ≤10%, correct controlled HIGH/EMERGENCY alerts, dashboard display of ≥95% of accepted valid packets, and authenticated HTTPS cloud transfer. Hardware-dependent rows remain not tested. Software simulation results do not pass these physical targets. There are no eligible real hardware sessions, calibrated P1–P4 sensors, Pico W sensing/Wi-Fi run or demonstrated cloud endpoint.

## 15. Practical next steps

1. Preserve the working database and backups; resolve the historical incident through a separately reviewed recovery process. Do not infer missing previous values from event rows.
2. Confirm the physical controller accepted by the school, obtain the Pico W, choose an ADC through the team, and document wiring/channel identities without assuming ADS1115.
3. Complete per-sensor calibration/repeatability under the documented load/contact-area protocol. Reconcile old sensor/ADC identity and the 0.12/1.2 kPa discrepancy without rewriting history.
4. Implement and inspect the real acquisition driver so unavailable/fault states become actual traceable measurements only when the hardware supplies them; then verify timing, Wi-Fi and packet delivery on the board.
5. Collect quality-approved independent sessions with independently annotated controlled conditions, retaining packet provenance, session groups, faults and all failed attempts.
6. Follow the fixed grouped Phase 5 split policy and complete Phase 6 readiness/training/evaluation only when all data eligibility and class coverage conditions are met. Keep the historical model and do not claim final accuracy before untouched evaluation.
7. Validate physical alerts/display and common-clock response; only then evaluate the physical targets. Deploy/cloud-test only after security, origins, credentials, HTTPS, storage and public-gateway access controls are actually ready.

## 16. Primary references

- [Project README](../README.md), [architecture](architecture.md), [API](api.md), [database](database.md), and [deployment](deployment.md).
- [V2 telemetry contract](telemetry_contract_pico_w.md), [session procedure](session_collection.md), and [calibration audit](calibration_audit_phase4.md).
- [Dataset preparation](dataset_preparation_phase4.md), [ML policy](ml_policy_phase5.md), [model status](model_status.md), and [Phase 6 readiness](phase6_readiness.json).
- [Results table](results.md), [Phase 7 report](phase7_report.md), [latency follow-up](latency_followup_20261019.md), [Phase 8 report](phase8_report.md), and [database incident](phase7_database_incident.md).
- Implementation: [risk engine](../backend/app/services/risk_engine.py), [telemetry service](../backend/app/services/telemetry_service.py), [collection service](../backend/app/services/collection_service.py), [ML feature engine](../backend/app/services/ml_features.py), [ML label policy](../backend/app/services/ml_labels.py), [dashboard monitoring](../dashboard/src/services/monitoring.ts), [Pico W firmware](../firmware/pico_w/README.md).
