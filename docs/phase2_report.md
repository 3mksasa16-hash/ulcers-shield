# Phase 2 report

Completed in the original Ulcers Shield project folder. No applicable AGENTS.md was found. Existing modified/untracked work was preserved; no branches, database migration, backup changes, or final Pico W firmware were introduced.

## Description and output semantics

Ulcers Shield is an assistive monitoring prototype that uses pressure sensing, wireless communication, AI-based pressure-risk classification, virtual pressure estimates, and real-time alerts to identify potentially harmful sustained-pressure conditions.

LOW, MEDIUM, HIGH, and EMERGENCY describe controlled prototype pressure-risk conditions. They do not represent medical diagnoses or confirmed tissue injury.

Active prevention wording was replaced with sustained-pressure monitoring and pressure-risk classification. Dashboard text now distinguishes P1-P4 physical sensing locations (with synthetic values clearly marked in simulation), interpolated estimates, deterministic RiskEngine output, and AI advisory classification. Pressure readings and map values display on the normalized 0-1 scale. AI confidence is described as a model score, not measured accuracy. New reports and API/model messages use the same project semantics.

## Architecture and acquisition decision

The planned controller is Raspberry Pi Pico W. Both ESP32 firmware trees retain their detection-only logic as Historical record / legacy reference code. Their GPIOs and FreeRTOS/ADC assumptions remain confined to those references. Existing simulation IDs and bridge route names are explicitly historical compatibility identifiers; existing device records are not relabeled. New unspecified device profiles default to the planned controller, which is planning metadata rather than a verified board identity.

The actual Arduino reference uses a local Bridge Server; the PlatformIO reference uses direct HTTP to FastAPI. The proposed Pico W design prefers direct local LAN HTTP after Phase 3 integration, with an approved bridge adapter as an alternative. No Pico W adapter or completed cloud deployment is claimed.

Four independent analog channels are required. Pico W exposes three external ADC inputs. The [decision record](decisions/adc_four_sensor_pico_w.md) compares an external ADC, an analog multiplexer, and a revised sensing arrangement using Raspberry Pi and TI technical sources. ADS1115 is recommended pending team confirmation: it offers one consistent four-channel acquisition path through I2C and fits the existing scan interval on paper. Sequential conversion, divider source impedance, input range, gain, and timing still need hardware checks. No ADC was selected, purchased, or wired, and no Pico W GPIO or final channel assignments were made.

## Planned telemetry and compatibility

[Version 2.0 specification](telemetry_contract_pico_w.md), [JSON Schema](contracts/pico_w_telemetry.schema.json), and [synthetic example](contracts/pico_w_telemetry.example.json) define device and boot identity, UTC or backend-receipt timestamp handling, sequence, P1-P4 zones, native ADC metadata/codes, required normalized readings, optional environment/RSSI, mode, faults, uptime, and source provenance. No retired action telemetry fields are defined.

The implemented version 1.0 contract remains operational, with raw counts limited to 0-4095. Planned version 2.0 is rejected by the runtime. Phase 3 needs an adapter and native-code validation/persistence before external-ADC telemetry can be ingested; it must not disguise larger counts as legacy 12-bit measurements. Faulted planned readings may use null normalized values and require explicit handling in that future adapter. No current dataset or calibration values were converted.

## AI and preserved artifacts

AI feature names, order, calculations, numerical semantics, labels, training, and evaluation methods are unchanged. Only runtime wording and descriptive metadata were updated. Saved models and evaluations remain preliminary prototype artifacts; historical synthetic metrics are not a newly verified accuracy claim. No remaining unsupported positive medical or >=80% accuracy claim was found in active wording. See [model status](model_status.md).

Retraining is not required for Phase 2's wording/design changes. Later Pico W normalized inputs must be assessed for compatibility and distribution changes; a shared 0-1 range alone does not prove that hardware input is suitable for the saved synthetic-data model.

SHA-256 comparison confirmed ten protected files unchanged: saved model and evaluation, data files including the existing database, experimental calibration JSON, and the feature extractor. Backend tests train temporary fixture models only; they do not retrain or overwrite the saved model. Historical artifact metadata, migration identifiers, and compatibility API/database names remain intact.

## Verification

| Check | Result |
| --- | --- |
| Backend suite | 73 passed |
| Planned telemetry contract | 13 cases passed within the suite |
| Current detection-only telemetry and simulation | Existing ingestion, persistence, alert, and retired-route tests passed |
| Dashboard production build | Passed; output written under the system temporary directory |
| Inaccurate active wording search | No unsupported positive medical/prevention claims found |
| ESP32 assumption search | Remaining references classified as legacy trees, routes, or historical IDs; active planned controller is Pico W |
| Retired telemetry field search | No supported fields found; remaining mentions are rejection tests/guards, preserved migrations, or historical removal notes |
| Protected artifact hashes | 10 unchanged; no new protected data files |
| Pico W firmware compilation | Not run; final firmware belongs to Phase 3 |
| Physical ADC, sensors, Wi-Fi, and alerts | Not physically verified |

Warnings are existing FastAPI/TestClient deprecations, convergence warnings in temporary ML fixture tests, and Vite's bundle-size warning. They did not fail the checks.

Not physically verified because the Raspberry Pi Pico W is not currently available.

Before Phase 3 the team must confirm and obtain the Pico W and ADC hardware, review divider voltage/impedance and I2C levels, choose toolchain and conversion settings, agree final wiring, and verify native-count normalization. Physical acquisition, filtering, fault handling, timing, reconnect/telemetry, optional DHT11, and end-to-end alert behavior remain unverified.

## Files changed

- Project/configuration: `README.md`; `config/device_config.json`; `config/network.json`; `config/constants.py`; `config/README.md`.
- Backend: `backend/app/core/project.py` (new); `backend/app/main.py`; `backend/app/models/entities.py`; `backend/app/schemas/contracts.py`; `backend/app/services/report_service.py`; `backend/app/services/telemetry_service.py`; `backend/app/services/ml_inference.py`; `backend/app/services/ml_training.py` (descriptive metadata only); `backend/app/api/v1/endpoints/ml.py`.
- Dashboard: `dashboard/src/project.ts` (new); `dashboard/src/types.ts`; `dashboard/src/pages/DashboardPage.tsx`; `dashboard/src/pages/ReportsPage.tsx`; `dashboard/src/components/RiskBadge.tsx`; `dashboard/src/components/pressure/PressureMap.tsx` (labels and normalized display only).
- Bridge/reference status: `bridge/__init__.py`; `bridge/main.py`; `bridge/README.md`; `firmware/README.md`; `firmware/src/README.md`; `firmware/platformio.ini`; `firmware/src/config/SystemConfig.h`; `arduino/README.md`; `arduino/UlcersShield_ESP32/config.h`; `scripts/test/build_firmware.ps1`.
- Existing docs: `docs/architecture.md`; `docs/api.md`; `docs/requirements.md`; `docs/database.md`; `docs/decisions.md`; `docs/development_roadmap.md`; `docs/deployment.md`; `docs/coding_standards.md`; `docs/calibration.md` (description only); `docs/testing.md`.
- New design/report docs: `docs/decisions/adc_four_sensor_pico_w.md`; `docs/telemetry_contract_pico_w.md`; `docs/contracts/pico_w_telemetry.schema.json`; `docs/contracts/pico_w_telemetry.example.json`; `docs/model_status.md`; `docs/phase2_report.md`.
- Diagrams: `docs/diagrams/system_architecture.mmd`; `docs/diagrams/communication.mmd`; `docs/diagrams/data_flow.mmd`; `docs/diagrams/sequence_monitoring.mmd`; `docs/diagrams/state_esp32.mmd` removed and replaced by `docs/diagrams/state_monitoring.mmd`.
- Tests/dependencies: `requirements/dev.txt`; `tests/backend/test_planned_pico_contract.py` (new); `tests/backend/test_api.py` and `tests/backend/test_bridge.py` (historical-ID/route annotations); `tests/backend/README.md`.

Phase 2 stops at design, semantics, and software validation. Final firmware, wiring, data collection, calibration changes, ML repairs, training, heatmap development, cloud deployment, and exhibition materials remain outside this phase.
