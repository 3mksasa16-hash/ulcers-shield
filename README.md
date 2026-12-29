# Ulcers Shield

A Grade 12 STEM **detection-only pressure-monitoring prototype**. The local software includes simulated pressure, deterministic risk, an estimated map and alerts. A compact Groningen posture/load proxy model and a pure-MicroPython Pico 2 W inference path are implemented and host-tested; physical sensing, calibration, board operation and wireless delivery remain unverified. No ulcer prediction or treatment result is established.

## Start here

- [Exhibition evidence index and checklist](docs/exhibition/README.md)
- [School compliance and missing approvals](docs/school_capstone_compliance.md)
- [Results: passes, failures and untested targets](docs/results.md)
- [Isolated simulation demonstration draft](docs/exhibition/demo_script.md)
- [Phase 8 documentation report](docs/phase8_report.md)
- [Detailed software implementation report](docs/software_detailed_report.md)

## Three different functions

| Function | Purpose | Current status |
| --- | --- | --- |
| RiskEngine | Fixed rules monitor normalized pressure/environment/fault inputs and report prototype LOW, MEDIUM, HIGH or EMERGENCY states | Implemented; software-tested |
| Groningen/Pico edge model | Compact class-balanced Random Forest trained and evaluated with fixed participant-held-out Groningen proxy labels; pure-MicroPython inference module | Software model available; see [edge results](docs/groningen_results/pico_edge_metrics.json); no clinical or real-hardware accuracy claim |
| Pressure display | Four direct physical P1-P4 pressure locations | Dashboard shows normalized readings and the latest risk severity; no generated pressure points |

There are four physical sensing locations: P1 Lower Back, P2 Hip Region, P3 Tailbone / Sacrum, and P4 Upper Thighs. Simulation values remain visibly synthetic. Runtime pressure is **normalized 0-1, not kPa**; states are not patient outcomes or diagnoses. See [architecture](docs/architecture.md) and [claims](docs/exhibition/claims.md).

## Evidence-based status

The Phase 7 results below are **historical**. The current Groningen model export and Pico software verification are recorded separately in [edge results](docs/groningen_results/pico_edge_metrics.json).

- 295 backend/firmware-host tests, 27 dashboard checks, a 40/40 software-packet display check and production build passed: [Phase 7 report](docs/phase7_report.md).
- Software POST + snapshot GET p95 **58.16 ms**; first-request maximum **2,429.48 ms**, **failed** against an every-request <=2-second software check. Neither is physical sensor-to-dashboard latency: [results](docs/results.md).
- Groningen posture/load proxy labels are not clinically annotated hardware risk labels. See [model status](docs/model_status.md) and the [label rubric](groningen_results/rubric.md).
- Pico 2 W sensing, calibration, alert pins and wireless operation are **not physically verified**. ADS1115 is supported in source but not confirmed/wired; local pins and calibration endpoints must be set: [hardware](docs/hardware_status.md).
- Cloud transfer is **not tested**: [deployment](docs/deployment.md).
- Database recovery is **pending/unresolved**. No incident rows were removed/restored; previous values of eleven device metadata records remain unrecovered: [incident](docs/phase7_database_incident.md).

School hardware/cloud/AI/calibration evidence is missing. The challenge's chronic-disease exclusion needs written school review of this project's scope. Documentation preparation does **not** make the project exhibition-ready.

## Actual and planned paths

Current software paths: simulation or legacy v1 sender -> FastAPI detection/SQLite -> React dashboard, RiskEngine and alerts; configured Pico 2 W firmware -> local 1 Hz causal features and Random Forest prediction -> v2 telemetry -> FastAPI collection persistence and dashboard display.

The Pico path requires confirmed hardware, per-channel calibration, local I2C/alert pins and a collection session. It does not send its prediction through the deterministic RiskEngine. See [firmware setup](firmware/pico_w/README.md), [telemetry](docs/telemetry_contract_pico_w.md) and [edge results](docs/groningen_results/pico_edge_metrics.json).

## Working safely

Original folder: `C:/Users/moham/Desktop/UlcersShield`. Use [deployment](docs/deployment.md) and the [isolated demo draft](docs/exhibition/demo_script.md) for a future rehearsal. Do not start a backend with its default database URL: it points to the preserved historical database. Do not migrate, recover, delete from or demonstrate against that file or its incident backups.

Backend variables must be set explicitly; root `.env` is not loaded automatically. `VITE_*` values are public browser configuration, never secret storage. Nothing was launched or migrated for Phase 8.

## Project guide

[Architecture](docs/architecture.md) | [API](docs/api.md) | [Collection/CSV](docs/session_collection.md) | [Calibration](docs/calibration.md) | [Datasets](docs/dataset_preparation_phase4.md) | [ML policy](docs/ml_policy_phase5.md) | [Testing](docs/testing.md) | [Database](docs/database.md) | [Remaining work](docs/development_roadmap.md) | [References](docs/references.md)

Historical records: [Phase 4](docs/phase4_report.md), [Phase 5](docs/phase5_report.md), [Phase 6](docs/phase6_report.md), [Phase 7](docs/phase7_report.md). Reports retain their original dates/scope. Legacy ESP32/Arduino/PlatformIO code is reference material, not Pico W verification or proof of school controller compliance. Pumping, automatic adaptation and redistribution are outside the current runtime.
