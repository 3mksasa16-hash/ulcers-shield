# Requirements and evidence status

The [2026/27 school challenge](references.md) requires hardware/sensing, ICT/IoT/AI, cloud transfer, datasets/ML rubric, >=80% AI accuracy evidence, calibration and an operational/testable/portable exhibition prototype with printed logbooks. [Compliance](school_capstone_compliance.md) records gaps and the pending chronic-disease/scope approval; compliance is not established.

## Project targets

Six measurable targets are AI accuracy >=80%, physical response <=2 seconds, Wi-Fi success >=95%, repeatability <=10% CV per sensor, controlled HIGH/EMERGENCY alerts 100%, and correct physical dashboard display >=95%. Cloud transfer adds another evidence requirement. Only the >=80% value is explicitly specified in the school brief; other numerical limits are project targets from the [Phase 7 procedure](iot_system_testing_phase7.md). See [results](results.md) for scope, failures and untested items.

## Scope

FastAPI/SQLite, strict v2 session/CSV collection, working v1 detection, deterministic RiskEngine, source/quality separation and React display are implemented/software-tested. AI is unavailable and not replaced by rule output. P1-P4 are four normalized physical locations; virtual cells are estimates. No pumping, adaptation or redistribution is included.

Planned hardware: Pico W, four Velostat locations, agreed four-channel acquisition, Wi-Fi and optional DHT11. ADS1115 is proposed; converter/wiring/normalization and GPIOs remain unset. Existing trials are not calibration of all four sensors. See [hardware](hardware_status.md) and [calibration](calibration.md). Sensing/calibration/wireless are not physically verified.

AI requires known provenance, independent reviewed labels, approved quality, identical causal definitions offline/live, session/participant/window separation, fold-local preprocessing and an untouched grouped final test: [ML policy](ml_policy_phase5.md). Faults and postures supply no pressure ground truth. Final training is pending. Historical synthetic metrics cannot pass the school accuracy requirement.

No current clinical accuracy, ulcer prediction or overall exhibition-readiness claim is supported. Phase 8 changes documentation, not labels, models or measurements.
