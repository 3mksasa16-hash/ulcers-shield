# Controlled sensor-session collection (Phase 3)

This is a bench procedure for normal, elevated, high, prolonged, increasing and recovery prototype pressure conditions. These conditions are operator annotations, not patient outcomes, diagnoses, tissue injury claims, or ML target labels. No real measurements were collected during implementation.

Pico W sensing and wireless transmission are **not physically verified**. ADS1115 remains a recommendation, not confirmed hardware. GPIOs, ADC channel wiring, gain, divider impedance, filtering and normalization remain team decisions. Until those are confirmed, the prepared firmware sends only unavailable/fault diagnostics with null readings.

## Current evidence and database protection (Phase 8)

This workflow is implemented/software-tested; the [Phase 6 snapshot](phase6_readiness.json) has zero eligible hardware sessions. The [Phase 7 incident](phase7_database_incident.md) remains unresolved: do not migrate, launch against, recover or delete records in the historical DB or backups. The instructions below are for separately authorized collection with a new explicit DB, not actions performed in Phase 8. A [temporary simulation rehearsal](exhibition/demo_script.md) is a different workflow from hardware collection.

V2 is collection-only and does not feed live detection, heatmap or AI. Six collection conditions do not automatically create ML targets; `emergency` is not a collection enum. A future critical bench protocol/independent annotation needs explicit review under [Phase 6](phase6_report.md), not relabelling a fault. No new measurements or target labels are created by this documentation.

## Choose the collection database explicitly

The existing `data/sqlite/ulcers_shield.db` is an unversioned historical database with retired actuator records. Do not stamp it as revision 0003 or run the complete migration chain over it without a separate review: older migrations discard those retired records. It was left unchanged in Phase 3.

Use the existing FastAPI/SQLite architecture with a new empty local database, created through Alembic:

```powershell
# Run from the original UlcersShield folder. Refuses to overwrite an existing file.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup/setup_collection_db.ps1
$collectionDatabase = (Join-Path (Get-Location) 'data/sqlite/phase3_collection.db').Replace('\', '/')
$env:ULCS_DATABASE_URL = 'sqlite:///' + $collectionDatabase
.venv311/Scripts/python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Keep the chosen database URL in each backend launch environment. This script does not change the project's default URL or copy old datasets. For an existing **versioned** revision-0003 database, `python -m alembic -c backend/alembic.ini upgrade head` adds only the two collection tables. Runtime `create_all` is a development convenience, not a replacement for migrations. Existing stored calibration and saved ML datasets are not imported or modified.

Use Swagger at `http://localhost:8000/docs`, PowerShell or any HTTP client for collection. The local prototype follows the existing telemetry API's access model; this workflow is intended for the project's controlled local network, not a public deployment.

## Start a session

Create one session per device boot, source, sensor configuration and controlled condition. `POST /api/v1/sessions` returns a UUID `session_id` and backend UTC start time. End time is null until stopped. Only one active session per device is allowed. The first accepted packet fixes `boot_id`; a restart requires a new session.

The following is a **simulation setup example**. Its ADC declaration and normalization text are test metadata, not hardware decisions:

```json
{
  "device_id": "SIM-PICO-W-design-only",
  "condition": "normal",
  "source": "simulation",
  "sampling_rate": {"acquisition_hz": 2.0, "telemetry_hz": 0.2},
  "sensor_configuration": {
    "adc": {"model": "ADS1115", "resolutionBits": 16, "encoding": "twos_complement", "rawMin": -32768, "rawMax": 32767},
    "sensors": [
      {"sensorId": "P1", "zone": "upper_left"},
      {"sensorId": "P2", "zone": "upper_right"},
      {"sensorId": "P3", "zone": "lower_left"},
      {"sensorId": "P4", "zone": "lower_right"}
    ],
    "normalization_id": "simulation-example-only",
    "normalization_description": "Invented software pairs; not fitted physical calibration",
    "firmware_version": "software-fixture"
  },
  "notes": "Simulation only; no physical measurements"
}
```

For hardware, use `source: hardware`, the actual approved ADC profile and an accurately documented normalization identifier/method. Do not copy the simulation description or transfer legacy calibration constants blindly. Supported profile declarations are native ADS1115 signed-16, RP2040 unsigned-12 (including a separately agreed multiplexed design), and simulation-only `SIMULATED_ADC`. Another converter requires a reviewed validator profile. Supporting a declaration does not select that converter.

For unavailable diagnostics, use ADC model `unconfigured` with `resolutionBits`, `encoding`, `rawMin`, `rawMax` all null, and a normalization description stating that acquisition is unavailable. The default firmware has no physical acquisition rate; record its diagnostic polling target as nominal sampling metadata, with that limitation in the notes. Sampling fields record **configured/nominal targets**, not measured performance. Backend receipt rate and gaps can be inspected separately.

## Collect and annotate

1. Prepare a bench fixture with a repeatable load footprint and location over the four sensing locations. Record sensor construction identifiers, fixture/support material, load magnitude and units, contact area, placement, ambient conditions and operator in notes. Do not infer pressure in mmHg or calibrated force from unverified normalized values.
2. Agree load levels, ramp steps, dwell duration, repetition count and rest interval **before** the run. Keep that protocol with the session notes. Use the same fixture and placements between repetitions. No medically safe or harmful exposure thresholds are prescribed by these labels.
3. Start the session, then apply the agreed controlled load. Log exact step/change times and any interruptions. The prototype readings are not patient outcomes.
4. Submit each v2 packet to `POST /api/v1/devices/{deviceId}/telemetry?session_id={session_id}` or `POST /api/v1/sessions/{session_id}/samples`. Device, source and ADC must match the session. Explicit hardware source and hardware mode are mandatory for hardware sessions; v1 packets are never collected as hardware sessions.
5. Use `POST /api/v1/sessions/{session_id}/notes` with `{"notes":"load step, time, placement and observations"}`. Notes are appended with backend UTC times and may also be appended after stopping.
6. Watch acceptance responses and `GET /api/v1/sessions/{session_id}` for counts, unusable samples and sequence gaps. Malformed packets are rejected, not converted into measurements. A hardware source declaration is provenance supplied by the sender; it is not proof of physical operation.

| Condition | Controlled action to document |
| --- | --- |
| normal | Record the agreed baseline/reference load and stable dwell. |
| elevated | Apply the next agreed load above baseline using the same placement and dwell. |
| high | Apply the agreed higher bench load within the fixture's reviewed operating limits. |
| prolonged | Hold a specified bench load for the predeclared longer dwell; record its actual duration. |
| increasing | Apply the predeclared ascending steps or ramp, noting each time and magnitude. |
| recovery | Record an initial controlled load, then its release/reduction and the subsequent recovery trace. |

Repeat each condition according to the predeclared protocol. Start a separate session for each condition/repetition, reboot, ADC or normalization change. Include transition periods in notes and quality annotations rather than silently relabeling them.

## Faults, duplicates and missing packets

- Exactly four ordered sensor locations are required. A valid location needs native raw and finite normalized 0-1 values. A faulted location requires null normalization; raw may be null when unavailable or may retain a real native fault code within ADC bounds. The system must report the fault. Unconfigured acquisition requires four null fault readings and `adc_fault`.
- A `(session_id, sequence_number)` unique constraint and a serialized SQLite transaction prevent duplicate insertion. A retry must preserve the packet and sequence. Duplicate responses are HTTP 409; they never overwrite the original.
- Sequence is nonnegative and unique within one session/boot. Late packets are accepted with `out_of_order=true`. `gap_before` records the gap observed against the highest previously received sequence at arrival; it is historical and does not change when late packets fill it.
- `missing_sequence_ranges` is recalculated from the sorted accepted sequences between the lowest and highest observed numbers. Late arrivals remove filled gaps. The backend cannot infer packets before the first or after the last observed packet. Record firmware drop counts and collection interruptions in notes; no missing sample rows are synthesized.
- Device UTC timestamps must be explicit RFC3339 UTC. Unsynchronized clocks send null with `backend_receipt` and `clock_unsynced`. Both acquisition time (nullable) and backend receipt time are retained. Receipt time is not exact acquisition time. Device clock skew is not corrected or certified by this workflow.

## Mark unusable samples

Retrieve sample IDs using `GET /api/v1/sessions/{session_id}/samples?after_sequence=-1&limit=200`; paginate using the last returned sequence. Mark placement errors, fixture movement, interruptions or other unusable samples:

```http
PATCH /api/v1/sessions/{session_id}/samples/{sample_id}/quality
Content-Type: application/json

{"usable": false, "reason": "Load slipped at the recorded step time"}
```

Measurements are retained. Quality changes record a reason and update time; the latest annotation is exported. Sensor/ADC fault samples automatically start unusable and cannot be restored to usable. Other manual exclusions can be corrected with `usable:true` and a reason. Gap and out-of-order flags remain visible; they do not automatically discard an otherwise valid sample. Missing environment values remain blank and are never synthesized.

## Stop and export

Remove the bench load, record final observations, then `POST /api/v1/sessions/{session_id}/stop`. Stop is idempotent and records backend UTC end time; subsequent telemetry is rejected. Export requires a stopped session for a consistent result.

```powershell
$api = 'http://localhost:8000/api/v1'
$sessionId = 'PASTE-SESSION-ID'
Invoke-RestMethod -Method Post -Uri "$api/sessions/$sessionId/stop"
Invoke-WebRequest -Uri "$api/sessions/$sessionId/export.csv" -OutFile "$sessionId.csv"
# Optional: retain metadata but export only usable sample rows.
Invoke-WebRequest -Uri "$api/sessions/$sessionId/export.csv?usable_only=true" -OutFile "$sessionId-usable.csv"
```

CSV uses ordinary UTF-8 CSV quoting. The first `record_type=session_metadata` row preserves metadata even for empty sessions. Remaining `record_type=sample` rows are sorted by sequence. When analyzing samples, filter on `record_type`; do not treat the metadata row as a measurement.

Each sample row repeats session/device/source/condition, start/end times, nominal acquisition/telemetry rates, sensor configuration JSON, normalization description, notes and boot ID. It includes schema version, sample ID, effective/receipt/acquisition times and provenance, sequence, out-of-order/gap flags, quality fields, P1-P4 native raw/normalized/status fields, optional temperature/humidity/RSSI, system faults, current missing ranges and the original validated packet JSON. Null values are blank. Free text starting with spreadsheet formula characters is prefixed with an apostrophe; numerical raw values are not transformed.

Hardware and simulation sessions have distinct source metadata, list filters and download filenames. Every packet is revalidated before export, and mismatched source/device/ADC/boot or inconsistent stored columns cause refusal. This does not authenticate a physical sender or turn unavailable diagnostics into measurements.

Collection tables and CSVs are not automatically added to ML training, features, saved datasets, calibration, dashboard history or the heatmap. V1 detection remains available at the existing telemetry endpoint without `session_id`.

## Phase 4 preparation after export

Keep the full export with `usable_only=false` as the archival input. The [Phase 4 preparation policy](dataset_preparation_phase4.md) creates separate candidate/excluded CSVs and a provenance manifest while retaining all original columns. It excludes invalid packets and quality/timing/arrival/fault flags that the usability-only export does not screen. Candidate rows still require verified hardware and independently recorded ground truth before future ML use.

For the actual four sensors, follow the [prospective calibration/repeatability protocol](calibration_procedure_p1_p4.md) after hardware selection and acquisition. The [historical audit](calibration_audit_phase4.md) does not authorize a live kPa mapping.
