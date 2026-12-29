# Allowed and unsupported claims

Preparation draft, 2026-10-18. Use [results](../results.md), [readiness](../phase6_readiness.json), [hardware](../hardware_status.md) and [incident evidence](../phase7_database_incident.md), not old promotional statements.

| Allowed wording | Evidence and boundary |
| --- | --- |
| "We implemented local detection-only monitoring and tested it in software." | [Phase 7](../phase7_report.md): not a working physical Pico W demonstration |
| "RiskEngine uses fixed rules for prototype pressure-condition monitoring." | [Rule code](../../backend/app/services/risk_engine.py); it is not learned AI or ground truth |
| "AI advisory is unavailable; final training needs real independent sessions." | [Phase 6](../phase6_report.md): zero eligible hardware sessions, incompatible old model |
| "Four PHYSICAL locations supply the map; interior cells are INTERPOLATED ESTIMATES." | [Interpolation](../../dashboard/src/services/monitoring.ts): simulation inputs stay synthetic; a dense grid is not additional measurement |
| "Recorded software p95 was 58.16 ms; the 2,429.48 ms first request failed the software maximum target." | [All intervals](../phase7_system_results/software_timing_details.json); excludes physical/network/cloud/browser-paint latency |
| "Forty temporary simulation snapshots displayed correctly in component checks." | [DOM evidence](../phase7_system_results/software_display_details.json); not physical display reliability or wireless success |
| "We prepared MicroPython packets/retries and compiled application bytecode on a host." | [Phase 3](../phase3_report.md); not flashing, running on a board or measuring sensors |
| "The 25 cm2 assumption calculates 0.3924/0.7848/1.1772 kPa for the recorded masses." | [Audit](../calibration_audit_phase4.md); not verified area, final calibration or live kPa |
| "Dataset provenance is retained and simulation/public/hardware categories are separate." | [Dataset guide](../dataset_preparation_phase4.md); public postures stay postures; 82 frames remain excluded |
| "Database recovery is unresolved and original device metadata is partly unrecovered." | [Incident](../phase7_database_incident.md); no rows removed/restored, no assumed ZIP restoration |

## Unsupported claims: remove from new materials

- Pumping, automatic adaptation, air redistribution or a 20-30% pressure-hotspot reduction: outside the current detection-only runtime; no supporting current measurement.
- "100% AI accuracy", "school >=80% achieved", a new final confusion matrix or fabricated confidence: no eligible hardware model/test exists. Preserved synthetic/historical metrics are not final pressure-risk evidence.
- "The AI generates virtual sensors": interpolation is mathematical, independent of classifier/RiskEngine. Corner agreement follows its formula and does not validate the unsensed surface.
- "Physical latency under one second", "all responses under two seconds", "no wireless drops", "cloud demonstrated": physical/network/cloud evidence is absent and the recorded software maximum failed.
- "ADS1115 confirmed/wired", "all four sensors calibrated", "live kPa", or "firmware build proves Pico W works": no board/ADC wiring/calibration verification; native counts are not interchangeable.
- "Ulcers predicted/prevented", "tissue injury detected", "safe repositioning proven", patient benefit, clinical accuracy or medical effectiveness: not established by controlled prototype rules or simulation.
- "User study passed", "low cost/low power measured", "portable/reliable for patients", or hospital-mat equivalence: no supporting current user-study, BOM/power, portability or comparative records were found.
- "Fully school-compliant" or "exhibition-ready": hardware/cloud/AI/calibration/logbooks and scope approval are missing. A historical rubric is not current approval.

System/sensor/network faults may trigger deterministic emergency diagnostics. They must be described as faults, not independently labelled EMERGENCY pressure ground truth. Collection labels also do not automatically become ML targets. No cosmetic wording change resolves the school's chronic-disease exclusion: seek the written scope decision in [compliance](../school_capstone_compliance.md).
