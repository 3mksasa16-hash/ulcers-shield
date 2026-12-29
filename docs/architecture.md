# Architecture: implemented and planned

Updated 2026-11-23 for the software Pico 2 W edge-inference path. Software-tested does not mean physically verified.

## Current local software

```mermaid
flowchart LR
  S[Explicit simulation or legacy v1 sender] --> A[FastAPI v1 detection]
  A --> R[Deterministic RiskEngine or supplied v1 risk]
  A --> D[SQLite readings and receipt logs]
  R --> D
  R --> L[Alert records]
  D --> U[React dashboard polling]
  L --> U
  U --> N[AI advisory]
```

[TelemetryService](../backend/app/services/telemetry_service.py) stores four location readings with receipt/risk identifiers. RiskEngine uses fixed rules; optional v1 sender risk is a deterministic payload, not AI. The backend uses FastAPI/Pydantic, SQLAlchemy/SQLite and Alembic; [React/TypeScript/Vite](../dashboard/src/pages/DashboardPage.tsx) displays separate outputs. The unresolved [database incident](phase7_database_incident.md) means future rehearsals must use an explicitly isolated database.

| Function | Input and output | Limit |
| --- | --- | --- |
| RiskEngine | Normalized pressure/environment/fault rules -> deterministic prototype state | Not AI, a diagnosis or calibrated kPa; its legacy duration score is a rule proxy, not the repaired ML elapsed-duration feature |
| Groningen/Pico edge model | Class-balanced Random Forest trained on 1 Hz Groningen posture/load proxy features; the Pico module computes 73 causal pressure features and runs the model locally | Host-tested with a participant-held-out split; the labels are not clinical ground truth and hardware-domain performance is not established |
| Pressure display | Four physical P1-P4 quadrant readings -> four labeled dashboard zones | No generated pressure points or inferred surface-pressure reconstruction |

## Physical pressure zones and freshness

P1 is Lower Back, P2 is Hip Region, P3 is Tailbone / Sacrum, and P4 is Upper Thighs. The dashboard displays only these four physical pressure readings, their normalized values, DHT11 temperature/humidity when available, and the Pico's attached AI advisory. Severity colors follow the latest risk class. It does not generate additional pressure points.

Polling defaults to **1 second**, not five seconds. Backend receipt age plus browser monotonic elapsed time determines freshness: stale at 15 seconds, offline at 60 seconds; failed endpoints mark offline. Heartbeats and unverified device timestamps do not establish recent pressure reception. Retained values are last known. Sound needs user enable. HIGH->EMERGENCY can escalate within the 300-second cooldown. Latest-only polling may skip intermediate packets: [recorded tests/limits](phase7_report.md).

## Pico 2 W edge path: source implemented; hardware not physically verified

```mermaid
flowchart LR
  P[Four Velostat locations] -. unverified .-> X[Configured ADS1115, wiring and calibration]
  X --> W[Pico 2 W MicroPython acquisition]
  W --> F[300 s ring and 73 causal features]
  F --> M[On-device Random Forest and local alerts]
  M -. unverified Wi-Fi .-> C[Strict v2 telemetry with AI result]
  C --> E[Collection tables and CSV]
  C --> U[Dashboard live Pico prediction]
```

[Pico 2 W firmware](../firmware/pico_w/README.md) includes an ADS1115 reader, local causal feature builder, generated compact RF tables, immediate local alert outputs, and bounded v2 telemetry. The deployment configuration still needs actual I2C and alert pins and per-channel calibration; no physical board or sensor behavior has been verified. V2 carries the optional `onDeviceAi` result to the latest-telemetry dashboard card. This separate inference does not invoke or replace the deterministic RiskEngine. The legacy `/esp32/*` bridge and ESP32 firmware are historical references.

Fault-triggered deterministic emergency behavior is retained; faults are separate diagnostics, never independent pressure ground truth. JWT/RBAC administration exists, but local routes are not a complete authenticated public gateway. No pump, actuator or redistribution is included. No physical acquisition, live kPa mapping, cloud transfer or clinical outcome is verified. See [hardware](hardware_status.md), [calibration](calibration.md), [ML status](model_status.md), [deployment](deployment.md) and [compliance](school_capstone_compliance.md).
