# Phase 7 local IoT path and system-test procedure

This is software preparation. Pico W sensing, calibration and wireless operation are **not physically verified**. ADS1115 remains an unconfirmed recommendation. Cloud transfer is **not tested**; nothing was published or deployed.

## Actual paths and local configuration

Working folder: `C:/Users/moham/Desktop/UlcersShield`.

- Current detection demo: explicitly simulated v1 packets or an existing v1 sender → HTTP `POST /api/v1/devices/{deviceId}/telemetry` → FastAPI RiskEngine/persistence/alerts → SQLite → browser polling `GET .../telemetry/latest` → React physical cards and bilinear estimates. Default simulation identity `SIM-ESP32-001` is an opaque historical identifier, not a Pico W claim.
- Prepared Pico W path: MicroPython acquisition interface (currently unavailable/null faults) → configured Wi-Fi HTTP transport → strict v2 telemetry with a session ID → Phase 3 collection tables/CSV. **V2 remains collection-only**, not a physically verified live detector or AI source. A reviewed normalized detection integration is still needed before claiming Pico W live risk display; signed ADC counts must not be forced into v1's 0–4095 raw domain.
- Browser polls every 1,000 ms by default. Requested grid resolution is calculated locally from the same four input values; changing it makes no telemetry request or database write.

Use a **new explicitly chosen development database**, never the unversioned historical `data/sqlite/ulcers_shield.db`, for a local demonstration. See [collection database setup](session_collection.md). The existing default database URL was not changed.

```powershell
# Original working folder; choose a new path, migrate explicitly, do not overwrite it.
# Use scripts/setup/setup_collection_db.ps1 for a new migrated Phase 3 DB.
$env:ULCS_DATABASE_URL = 'sqlite:///C:/Users/moham/Desktop/UlcersShield/data/sqlite/phase7_dev.db'
$env:ULCS_ENV = 'development'
$env:ULCS_CORS_ORIGINS = '["http://localhost:5173","http://127.0.0.1:5173"]'
# Set ULCS_JWT_SECRET privately; ULCS_SEED_ADMIN defaults false.
.venv311/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# Separate shell, dashboard folder. All VITE_* values are public build configuration.
$env:VITE_API_BASE_URL = 'http://localhost:8000/api/v1'
$env:VITE_DEVICE_ID = 'SIM-ESP32-001'
npm.cmd run dev -- --host 127.0.0.1
```

The local URLs are backend `http://127.0.0.1:8000`, API `/api/v1`, dashboard `http://localhost:5173`. Vite can load `dashboard/.env.local`; backend environment values must be set in its shell or supplied using Uvicorn's `--env-file`. A root `.env` is not automatically loaded by `Settings`. Do not put passwords, API keys or JWT signing secrets in `VITE_*`, URLs, source files or test results. Frontend errors show HTTP status without dumping backend error bodies. The API client rejects credentials embedded in its URL and rejects HTTP APIs when the dashboard uses HTTPS.

Optional LAN testing needs the real PC LAN address in `VITE_API_BASE_URL`, explicit `ULCS_CORS_ORIGINS` for the browser origin, and deliberate local bind/firewall configuration. The browser's `localhost` refers to the browser machine. Do not mistake LAN development for a demonstrated cloud service.

## Future hosted configuration — not deployed

[Backend template](env/cloud_backend.env.example) provides environment-based database URL, private JWT secret slot, simulation/admin-seeding switches and explicit HTTPS origins. Production settings reject placeholder/short signing secrets, automatic admin seeding and HTTP/empty CORS origins. CORS never accepts wildcard or credential-bearing origins. Configure frontend `VITE_API_BASE_URL=https://api.example.invalid/api/v1` and the actual hosted dashboard origin before building.

Use server secret storage/private environment injection, a persistent privately accessible database with backups, TLS termination with a valid certificate, and reviewed authentication for device ingestion/collection and dashboard operations. Current local telemetry/collection read/write routes do not constitute a complete authenticated public device gateway; CORS and JWT configuration alone are insufficient for public exposure. Test HTTPS/proxy behavior and clocks on an actually deployed endpoint before claiming transfer. Do not use permissive TLS verification or put credentials in URL query parameters. No provider, public URL or cloud architecture was deployed here.

The pinned frontend dependency tree reports npm advisories. These must be reviewed before any exposed deployment; this phase runs tests locally without a Vitest UI server. A production build is not a security or cloud-readiness certification.

## Freshness and display semantics

Latest v1 telemetry includes coherent stored reading IDs and matching RiskHistory from one accepted packet, backend receipt UTC, server-computed receipt age, packet sequence/source, and null collection session ID. An older packet without exact receipt evidence is historical, never live. Heartbeat `lastSeenAt` and unverified device acquisition clocks do not establish pressure freshness. The browser adds monotonic elapsed time to backend-reported age between polls, marks **STALE at 15 s**, **OFFLINE at 60 s**, and immediately marks endpoint failures offline. These are configurable engineering cutoffs (`VITE_STALE_AFTER_MS`, `VITE_OFFLINE_AFTER_MS`), not measured radio performance.

The deterministic state comes first; stale risk/temperature/pressure are explicitly last known. An active or last-known EMERGENCY remains prominent with stale/offline wording. P1–P4 are PHYSICAL **locations**; simulation values remain visibly synthetic, and a sender's hardware declaration is not physical verification. Interior grid cells are INTERPOLATED ESTIMATES. Bilinear formula for x,y∈[0,1]:

`v(x,y)=(1-x)(1-y)P1+x(1-y)P2+(1-x)yP3+xyP4`.

Supported displays: 3×3, 5×5, 7×7, 10×10, 15×15. There are always four physical corner anchors; extra cells are estimates. Missing/faulted/duplicate/out-of-domain/unknown-source corners produce no estimate grid. No kPa conversion is added. Trends keep four distinct series and preserve null faults; temperature is shown in °C without pressure normalization. AI is unavailable because the historical feature/label contract is incompatible and Phase 6 lacks eligible hardware training data. No RiskEngine score becomes AI class/confidence.

Sound defaults off and requires the user's enable click. Browser audio failure is shown; HIGH/EMERGENCY tones stop when muted. Sound is supplementary to persistent visual alerts. Pressure alerts retain existing v1 warning/critical severities but carry explicit HIGH/EMERGENCY context; cooldown escalation updates the same record without downgrading it. Fault alerts remain separate and never supply ML ground truth.

## Measurable requirements and physical protocol

All targets below remain targets until their stated physical/data/deployment method is measured. Software subchecks are recorded separately.

| ID | Target | Repeatable method and denominator |
| --- | --- | --- |
| R1 | AI accuracy ≥80% | Eligible independently labelled hardware data, frozen participant/session/window-disjoint split, one untouched grouped test under Phase 5/6; report all required metrics/support. Currently zero eligible sessions; not tested. |
| R2 | Physical sensor-to-dashboard response ≤2 s | Predeclare 40 load transitions; observe load event and dashboard presentation using the same external clock/video or verified synchronized capture. Report every interval, maximum, median and p95; pass only if every declared valid event ≤2 s. Do not subtract unverified device clocks. |
| R3 | Wireless telemetry success ≥95% | Predeclare ≥100 attempted packets and Wi-Fi/run conditions; unique validated accepted sequence numbers divided by firmware send attempts, including failures. Retries/duplicate acceptance do not inflate numerator. Retain missing ranges and reconnect logs. |
| R4 | Per-sensor repeatability ≤10% | After final sensor/ADC calibration, measure area/load/baseline; apply identical load at least five times per P1–P4. `100 × sample SD / mean baseline-corrected response`; document uncertainty, n, units, relaxation and near-zero-mean infeasibility. See Phase 4 procedure; test each sensor independently. |
| R5 | HIGH/EMERGENCY alert reliability 100% in declared controlled cases | Predeclare ≥20 valid cases per intended condition, including HIGH→EMERGENCY within 300 s cooldown. Compare expected controlled event to persisted alert, visible banner/panel, and user-enabled sound. Record misses/latency/fault interruptions; faults are separate diagnostics. |
| R6 | Correct dashboard display ≥95% of valid accepted packets | Predeclare ≥100 packets; match device, sequence, source, P1–P4 values, deterministic state, fault/unavailable state and freshness to recorded rendered snapshots. Denominator is all valid accepted packets in the declared run; under faster telemetry a latest-only polling UI may skip intermediate packets, which must count as missed if each-packet display is the target. Do not quietly redefine denominator as only fetched snapshots. |
| R7 | Authenticated HTTPS cloud transfer demonstrated | An actually deployed endpoint, verified TLS/authentication, original send/accept/render IDs and declared attempts. Currently not deployed and not tested. |

At nominal 1 s polling, ≤2 s response and per-packet display depend on acquisition/telemetry rates, network/server/browser scheduling and timing. If telemetry is faster than polling, a latest-only dashboard can miss packets; validate the agreed cadence or review streaming before signing off R6. Source, method and units are mandatory for every result.

## Software commands and evidence format

```powershell
# All backend tests select memory/temporary DBs in tests/conftest.py before app imports.
.venv311/Scripts/python.exe -m pytest tests/backend tests/firmware -q
# New output directory only; writes results, not measurements/datasets/models into data/.
.venv311/Scripts/python.exe -m scripts.test.measure_software_phase7 NEW_RESULTS --date 2026-10-07 --samples 40
# The command prints a temporary accepted simulation snapshot path.
cd dashboard
$env:ULCS_SOFTWARE_SNAPSHOTS_FILE = 'PATH_PRINTED_BY_THE_COMMAND'
$env:ULCS_SOFTWARE_DISPLAY_RESULT = 'NEW_SOFTWARE_DISPLAY_JSON_PATH'
$env:ULCS_ASSESSMENT_DATE = '2026-10-07'
npm.cmd test
npm.cmd run build -- --outDir NEW_TEMPORARY_BUILD_PATH
```

`SystemTestResult` writes matching CSV, JSON and Markdown with `requirement_id,target,measured_result,unit,status,date,method,source,notes`. Status is pass/fail/not-tested; untested measurements are null, never zero. It refuses old output directories and duplicate IDs. Hardware/AI/cloud rows remain not-tested while explicit software rows measure their own denominators and timing bounds. The ASGI benchmark measures POST acceptance plus snapshot GET with a monotonic software timer and temporary SQLite, excluding Wi-Fi/TCP/browser paint/physical sensing. DOM tests separately measure React commits in JSDOM, excluding actual browser paint. Their timing numbers are not summed into physical end-to-end latency.

See [Phase 7 report](phase7_report.md) and [combined result table](phase7_system_results/summary/results.md). The original API-run tables and individual timing intervals are retained alongside the combined summary. No final model is trained; Phase 6 remains pending. See the [working database incident and preserved audit](phase7_database_incident.md); no cleanup was applied after the user's preservation instruction.
