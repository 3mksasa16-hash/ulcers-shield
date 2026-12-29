# Ulcers Shield API

Updated 2026-11-23. Implemented endpoints are under `/api/v1`; physical Pico 2 W operation is not verified. LOW/MEDIUM/HIGH/EMERGENCY are prototype conditions, not diagnoses. The dashboard can display an on-device Groningen proxy result attached to v2 telemetry; the separate historical backend model artifact remains incompatible.

## Authentication

- `POST /api/v1/auth/login`
- `POST /api/v1/auth/users`
- `GET /api/v1/auth/me`

Authentication uses hashed passwords and HS256 JWT tokens. Roles are `administrator`, `caregiver`, and `viewer`.

Authentication is disabled for the local research prototype dashboard. Dashboard read endpoints do not require a JWT; authentication remains available for protected administration. Some local telemetry/collection/simulation writes are also unprotected; this is not a complete authenticated public device gateway. Do not expose this local prototype as a production service.

## Health

- `GET /api/v1/health`
- `GET /api/v1/health/version`

## Patients

- `GET /api/v1/patients`
- `POST /api/v1/patients`
- `GET /api/v1/patients/{patient_id}`

## Devices

- `POST /api/v1/devices/register`
- `GET /api/v1/devices`
- `GET /api/v1/devices/{device_id}`
- `POST /api/v1/devices/{device_id}/heartbeat`

## Telemetry

- `POST /api/v1/devices/{device_id}/telemetry`
- `GET /api/v1/devices/{device_id}/telemetry/latest`
- `GET /api/v1/devices/{device_id}/telemetry`

Latest telemetry includes four pressure readings, optional temperature and humidity,
and no generated pressure grid. A v2 collection packet may include `onDeviceAi` with the
Pico's model/feature versions, class, confidence and four probabilities. The
backend validates/stores that result and returns it to the dashboard without
running inference or substituting RiskEngine output. Actuator and battery fields are not part of
the active telemetry contract. Latest telemetry has no grid-size controls or generated pressure points.

Latest telemetry also includes `pressureCalibration`. The current values are
`unit=normalized`, `calibrated=false`, and `calibrationStatus=unverified`.
Experimental reference data is available, but it is not a validated live kPa
conversion.

## Risk And ML

- `GET /api/v1/devices/{device_id}/risk/latest`
- `GET /api/v1/patients/{patient_id}/risk/history`
- `GET /api/v1/devices/{device_id}/risk/history`
- `GET /api/v1/ml/status`
- `GET /api/v1/ml/devices/{device_id}/latest`
- `POST /api/v1/ml/dataset/simulation`
- `POST /api/v1/ml/train`

The server-side AI API remains incompatible with its historical feature-v2/label-v1 artifact. The Pico edge model is a separate source-controlled MicroPython forest trained on external Groningen posture/load proxy labels; see [edge metrics](groningen_results/pico_edge_metrics.json). Historical backend predictions and synthetic evaluation are not current Pico inference or clinical accuracy evidence. [Model status](model_status.md) explains both paths.

`/ml/status` continues to report `incompatible` for the historical feature-v2/label-v1 server model. The latest-ML endpoint retains old records but does not present them as current Pico predictions. V1 detection remains operational; a v1 packet has no session ID and cannot supply a guessed temporal ML session. V2 telemetry stores the optional Pico result and the latest endpoint exposes it to the dashboard.

Telemetry schema `1.0` remains detection-only with raw counts 0-4095. [Schema 2.0](telemetry_contract_pico_w.md) stores native ADC codes and requires a session ID. The optional `onDeviceAi` value is produced by the Pico; the backend does not infer from the measurements.

## Controlled Session Collection

- `POST /api/v1/sessions`: start with device, controlled condition, nominal rates, ADC/sensor/normalization configuration, source and notes.
- `GET /api/v1/sessions`: list; optional `source`, `device_id`, `limit` filters.
- `GET /api/v1/sessions/{session_id}`: metadata, counts, arrival flags and current missing sequence ranges.
- `POST /api/v1/sessions/{session_id}/samples`: validated v2 packet collection.
- `POST /api/v1/devices/{device_id}/telemetry?session_id={session_id}`: alternative v2 route; v1 remains available without the session ID.
- `GET /api/v1/sessions/{session_id}/samples`: sample IDs, packets and quality; `after_sequence`/`limit` pagination.
- `POST /api/v1/sessions/{session_id}/notes`: append timestamped notes.
- `PATCH /api/v1/sessions/{session_id}/samples/{sample_id}/quality`: mark usable/unusable with a reason; fault samples cannot be restored to usable.
- `POST /api/v1/sessions/{session_id}/stop`: idempotent stop, rejecting later packets.
- `GET /api/v1/sessions/{session_id}/export.csv`: stopped-session CSV; optional `usable_only=true`.

Collection uses separate SQLite tables and explicit source matching. Hardware and simulation cannot share a session. Duplicate sequences return 409; late arrivals are retained and gaps are recalculated. See [procedure, metadata and CSV format](session_collection.md). No physical data were collected in Phase 3.

## Alerts, Reports, Simulation

- `GET /api/v1/alerts`
- `POST /api/v1/alerts/{alert_id}/acknowledge`
- `POST /api/v1/alerts/{alert_id}/resolve`
- `GET /api/v1/reports`
- `POST /api/v1/reports`
- `POST /api/v1/simulation/telemetry`

Simulation accepts `scenario` values including `normal`, `elevated_pressure`, `high_pressure`, `prolonged_high_pressure`, `increasing_pressure`, `pressure_recovery`, `high_temperature`, `sensor_fault`, `communication_failure`, and `emergency`.

## Phase 7 receipt and dashboard contract

Latest v1 telemetry includes `receivedAt`, `serverTime`, `receiptAgeSeconds`, `freshnessKnown`, sequence/source, system faults and a matching `risk` from the same receipt-linked packet. `sessionId` is null for v1; no collection identity is invented. Older records without exact reading-ID receipt evidence are historical, never live. Faulted values are null. [Endpoint code](../backend/app/api/v1/endpoints/telemetry.py) and [checks](../tests/backend/test_system_phase7.py) are the implementation evidence.

The dashboard displays only the four physical P1-P4 readings. Default polling is 1 s, stale 15 s, offline 60 s, with endpoint failures offline. Sound is opt-in. HIGH->EMERGENCY escalates during cooldown. See [architecture](architecture.md) and [results](results.md).

V2 does not invoke backend detection or AI and does not convert native raw counts to v1. It can return the sender's validated `onDeviceAi` result for a live dashboard card. This is not physical authentication or hardware verification. Preserve the historical DB/backups; all future rehearsals must use [isolated setup](exhibition/demo_script.md).
