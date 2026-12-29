# Phase 7 report — detection dashboard and software system tests

Date: 2026-10-07. Original working folder: `C:/Users/moham/Desktop/UlcersShield`.

**Phase 7 software changes and verification are finished. The database preservation incident remains unresolved.** No cleanup/restoration was applied. See the [incident report](phase7_database_incident.md) and exact [row/FK inventory](phase7_database_incident.json) before considering any recovery action. The current database is preserved, including a persistent copy outside the project.

**Phase 6 final training remains pending:** zero eligible independently labelled hardware sessions for LOW, MEDIUM, HIGH, or EMERGENCY. The historical model remains incompatible; no current AI prediction or confidence is served. Pico W sensing, calibration and wireless operation are **not physically verified**. Cloud transfer is **not tested**. No service was published/deployed and no project model was trained or replaced.

## Inspection and scope

Read Phase 6 report/readiness, earlier collection/dataset and ML policies, current dashboard/API/RiskEngine/alert/inference/configuration code and existing tests before editing. No applicable AGENTS.md was found in the working folder or ancestors. Proposed dashboard, telemetry/freshness, alert, configuration, test, benchmark and report files were listed before edits. Git remained on `master`, starting commit `7c33a9f`; the pre-existing modified/untracked project work was retained. No reset, commit or branch replacement was performed.

## Files changed or added

| Files | Changes |
| --- | --- |
| dashboard/src/pages/DashboardPage.tsx | Deterministic state first, coherent packet/risk, device/session details, source badges, receipt freshness, charts, emergency banner, simulation/sound controls |
| dashboard/src/components/pressure/PressureMap.tsx | Four PHYSICAL cards, normalized values, local bilinear estimates and five resolutions; invalid corners stay unavailable |
| dashboard/src/components/AIAdvisory.tsx (new) | Explicit unavailable advisory; no copied RiskEngine output or historical confidence |
| dashboard/src/components/RiskBadge.tsx | LIVE versus LAST KNOWN / NOT LIVE deterministic state |
| dashboard/src/components/charts/HistoryChart.tsx | Four pressure series, gaps retained, temperature in °C with its own scale |
| dashboard/src/components/alerts/AlertsPanel.tsx | Accessible collapse/expand, pressure severity context and persistent emergency notice |
| dashboard/src/services/monitoring.ts; alertSound.ts (new) | Interpolation, validation, freshness, grouped pressure trends and opt-in audio |
| dashboard/src/api.ts; types.ts | New receipt/coherent-risk contract, faults/null values, bounded requests, public environment URL checks |
| dashboard/package.json; package-lock.json; vitest.config.ts (new) | Pinned Vitest 3.2.6/JSDOM/React Testing Library, repeatable test command |
| dashboard/tests/setup.ts; monitoring.test.tsx; accepted-display.test.tsx (new) | Component, interpolation, freshness, alerts/audio and accepted-snapshot checks |
| backend/app/api/v1/endpoints/telemetry.py | Exact accepted packet snapshot, backend receipt age, matching risk; historical freshness unknown; fault values null in latest/history |
| backend/app/services/telemetry_service.py | Receipt log reading/risk IDs, canonical P1–P4 validation, explicit alert risk/source context |
| backend/app/services/alert_service.py | Escalate HIGH to EMERGENCY inside cooldown without downgrading the existing record |
| backend/app/core/config.py; main.py; .env.example | Configurable explicit origins; production secret/HTTPS/admin-seeding checks; development template selects a new DB |
| backend/app/schemas/system_testing.py (new) | Validated CSV/JSON/Markdown result format with null not-tested measurements and provenance |
| scripts/test/measure_software_phase7.py (new) | Temporary-DB software benchmark; rejects a mismatched cached engine before writes |
| tests/conftest.py; tests/backend/test_system_phase7.py; test_system_result_format.py (new) | Early test isolation, backend freshness/escalation/configuration and evidence checks |
| docs/env/cloud_backend.env.example; iot_system_testing_phase7.md (new) | Local/future hosted configuration and repeatable target/test procedure |
| docs/phase7_system_results/* (new) | Original API results, timing intervals, DOM evidence, hashes and combined CSV/JSON/Markdown summary |
| docs/phase7_database_incident.md/.json; phase7_preservation_audit.json; phase7_report.md (new) | Recovery evidence, original-file integrity and this report |
| data/sqlite/ulcers_shield.db (unintended) | Initial mis-isolated tests added simulation records, updated existing device metadata and created empty collection tables; left intact afterward |

Existing dashboard styles, calibration records, datasets/manifests, model artifacts and prior reports were retained. No Phase 7 migration was required: receipt identifiers/time use the existing log JSON and created_at columns. The initial test incident nevertheless created empty collection tables through startup; it must not be mistaken for an approved migration of the historical working database.

## Dashboard and backend behavior

- The deterministic RiskEngine state is prominent. An EMERGENCY banner remains visible for an active or last-known emergency, with explicit stale/offline wording when the current state is unknown.
- P1 upper-left, P2 upper-right, P3 lower-left and P4 lower-right remain exactly four PHYSICAL **locations**. Simulation values are visibly synthetic; a hardware-declared packet is visibly physically unverified. Values remain normalized 0–1, not kPa.
- Virtual map: **INTERPOLATED ESTIMATES**. With x,y in [0,1], `v=(1-x)(1-y)P1+x(1-y)P2+(1-x)yP3+xyP4`. At 3×3, 5×5, 7×7, 10×10 and 15×15 there are always four corner anchors and respectively 5, 21, 45, 96 and 221 estimated cells. Changing resolution causes no acquisition, fetch or write. Missing/faulted/duplicated/out-of-range/unknown-source corners produce no grid.
- Current risk and the four values come from the same receipt-linked packet. Receipt order, not a future/late device timestamp, selects the latest packet. Device heartbeat cannot keep pressure falsely live. Old records lacking exact receipt evidence are historical. The browser advances backend receipt age with a monotonic timer between polls: stale at 15 s, offline at 60 s; endpoint failure marks offline. Defaults are configurable, not measured Wi-Fi performance.
- Pressure, deterministic risk and optional temperature trends remain; temperature is not rescaled into pressure. Device timestamps are labelled clock-unverified. V1 has no collection session; the UI says so rather than inventing one.
- AI Advisory Pressure-Risk Classification is unavailable with the Phase 6 explanation. An old available-looking prediction cannot supply a displayed class/confidence. Deterministic scores are never presented as AI.
- Sound defaults off; the user's click enables browser audio, mute stops tones, and failed audio enable is visible. Visual/collapsed-panel emergency alerts persist. HIGH→EMERGENCY updates the same pressure alert during the existing 300 s cooldown. Legacy warning/critical API severities remain compatible, with explicit HIGH/EMERGENCY context. Audibility on a physical output device was not tested.
- Existing RiskEngine fault-triggered emergency behavior is retained. Operational faults are shown separately and are not independent pressure ground truth, AI output or evidence of a measured pressure condition.

**V1 detection-only compatibility is verified. V2 strict session collection/CSV remains collection-only and its regression tests pass.** No Pico W/ADC readings were fabricated. The prepared MicroPython v2 path still produces explicit unavailable faults until acquisition is implemented after hardware decisions. Native signed ADC counts must not be forced into v1's legacy raw range. A reviewed v2-to-detection integration remains future work.

## Targets versus evidence

The [procedure](iot_system_testing_phase7.md) defines seven measurable targets with methods/denominators. The [combined evidence](phase7_system_results/summary/results.md) is also available as [CSV](phase7_system_results/summary/results.csv) and [JSON](phase7_system_results/summary/results.json). Each row records target, measured result, units, pass/fail/not-tested, date, method, source and notes. Original API-run tables and every timing interval are retained. P95 uses sorted index floor(0.95×n), zero-based/capped, with the cold request included.

| Requirement | Target | Current evidence |
| --- | --- | --- |
| AI classifier accuracy | ≥80% on untouched grouped controlled hardware test | **Not tested**; zero eligible sessions, final training pending |
| Physical sensor-to-dashboard response | Every declared valid event ≤2 s | **Not tested**; no common-clock physical capture |
| Wireless telemetry success | ≥95% unique validated successes / attempts | **Not tested**; no Pico W Wi-Fi run |
| Sensor repeatability | ≤10% sample SD / mean baseline-corrected identical-load response, per sensor | **Not tested**; hardware/area/load/calibration pending |
| HIGH/EMERGENCY alert reliability | 100% of declared controlled valid cases, including escalation | Physical target **not tested**; software 40/40 correct persisted alert states (20 HIGH→EMERGENCY pairs) |
| Dashboard packet display | ≥95% of all valid accepted packets in a declared run | Physical target **not tested**; software API snapshots and component renders each 40/40 correct |
| Cloud transfer | Demonstrated authenticated HTTPS telemetry/display | **Not tested**, no deployment |

**Measured software timings, not physical latency:** n=40 in-process TestClient POST + snapshot GET with temporary SQLite: p95 **58.160 ms**, mean **102.893 ms**, maximum **2,429.479 ms** (the first request). The p95 software subcheck passes; the all-request ≤2,000 ms software maximum subcheck **fails**. This outlier is retained, not removed as warmup. React DOM commit in JSDOM: n=40, p95 **33.202 ms**, maximum **34.951 ms**, cycling all five resolutions. These timings exclude sensors, radio/TCP, cloud, actual browser paint and unverified device clocks; they are not summed or used to pass the physical ≤2 s target.

Latest-only polling can miss intermediate packets at rates faster than polling. R6's denominator remains **all valid accepted packets**, not only fetched snapshots. Actual cadence/streaming, complete physical display and network timing must be tested before signing off that target.

## Tests and results

| Check | Result |
| --- | --- |
| Focused backend order/isolation, receipt, escalation, configuration, result formats and v1 API tests | **25 passed** |
| Full backend + firmware regression (`pytest tests/backend tests/firmware -q`) | **295 passed**, 20 deprecation warnings |
| Dashboard monitoring suite | **27 passed**: all corner/interior/resolution/source/label/fault checks; AI unavailable; stopped/hung packets stale/offline; endpoint failure; collapse, escalation and sound enable/mute |
| Accepted simulation snapshot rendering | **1 passed**, 40/40 correct; 28 total frontend tests with fixture supplied |
| Plain repeat `npm.cmd test` | **27 passed / 1 optional benchmark skipped** when no snapshot file is supplied |
| Benchmark guard fresh-process smoke check | **4/4** temporary packets accepted/correct/alerts; temporary outputs only; not used to replace the 40-case measurement |
| Focused Ruff | **Passed** |
| Dashboard production build | **Passed**; TypeScript + Vite 5.4.21, 845 modules; JS 564.11 kB / gzip 165.33 kB; >500 kB chunk warning retained |
| Browser visual check | **Unavailable**: browser automation runtime failed to initialize with a kernel-assets path error; component tests are not a screenshot/physical-audio check |

The production build went to a new temporary directory, leaving existing dashboard/dist intact. The earlier generated `.phase7-build` directory remains: automatic approval review rejected its removal as **blocked by policy**; no removal occurred. No physical firmware build or hardware test result is claimed. Installed frontend `npm audit` reports 17 advisories (4 moderate, 11 high, 2 critical); no broad major-version upgrade was applied. Review dependency/authentication/TLS readiness before any future public deployment. Backend routes are still a local prototype, not a complete authenticated public device gateway.

## Preservation, limitations and next approval boundary

[Integrity audit](phase7_preservation_audit.json): **63 of 64 protected original data/docs/config files match** the starting SHA-256. The sole mismatch is the known historical SQLite incident. No dataset, model, calibration or prior report mismatch was found. The database has not changed after preservation and subsequent temporary verification.

The incident has 108 readings, 27 risk rows, 27 ML rows and 9 pressure alerts linked to 27 exact simulation packet logs. Eleven existing device metadata rows were updated. Three other login-log candidates and two fault-alert candidates have weaker time-window identity. Previous device metadata values cannot be reconstructed exactly without a matching backup. No rows or audit history were removed, no older ZIP was substituted, and exact restoration is not claimed.

Remaining blockers: obtain Pico W and confirm the four-channel ADC (ADS1115 is only a recommendation), decide wiring, calibrate/repeat P1–P4 under known loads/contact area, physically verify sensing/Wi-Fi/latency/alerts/display, collect independent quality-approved hardware sessions, and complete Phase 6 grouped training/evaluation. The Phase 5 floor is four independent supporting groups per class (at least 16 single-condition groups total), necessary but not sufficient for the fixed split. The 82 excluded PhysioNet frames and simulation records supply no real prototype ground truth.

**AI feature semantics and label policy did not change**: `features.v3.causal-session-time` and `labels.v2.pressure-protocol-faults-excluded` remain current. Retraining is still required when eligible real data exist; the historical artifact remains preserved/incompatible. Regression tests may exercise temporary training fixtures, but no project/final model or dataset was published or overwritten. There is no supported hardware-based ≥80% accuracy claim.

Stopped after Phase 7 software work. Database recovery remains for user review; no later phase, cloud, model publication or exhibition work has begun.
