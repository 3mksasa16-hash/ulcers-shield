# Testing evidence and limits

Phase 8 reviewed evidence on **2026-10-18**. No broad application tests, benchmark, firmware build, migration or server was run. [Results](results.md) is the presentation table; [Phase 7](phase7_report.md) retains recorded runs from 2026-10-07.

## Recorded verification

- **295** backend/firmware-host tests passed, covering v1 detection, strict v2 session/CSV, quality/provenance, temporary migrations and ML safeguards. Firmware-host tests do not run a physical board.
- **27** dashboard checks passed: interpolation, resolutions, PHYSICAL/INTERPOLATED labels, unavailable AI, faults, freshness, escalation, collapse and opt-in sound.
- One additional snapshot test rendered **40/40** accepted simulation packets correctly. There were 28 frontend tests with the fixture supplied; the ordinary command skips the optional benchmark without its input. Do not add 40 packets to the test count.
- Production TypeScript/Vite build passed. The reported browser visual check was unavailable; JSDOM does not verify actual browser paint or speaker audibility.
- Software p95 **58.16 ms** and first-request maximum **2,429.48 ms** are retained together. The all-request <=2-second software check **failed**. Physical response is not tested.

Sources: [reported runs](phase7_report.md), [API intervals](phase7_system_results/software_timing_details.json), [DOM intervals](phase7_system_results/software_display_details.json), [machine results](phase7_system_results/summary/results.json). No standalone original console/JUnit transcript was found for the 295-test/build claims; their evidence is the dated report and source tests.

## Inspect rather than rerun

[Backend checks](../tests/backend/test_system_phase7.py), [frontend checks](../dashboard/tests/monitoring.test.tsx), [display benchmark](../dashboard/tests/accepted-display.test.tsx), [test isolation](../tests/conftest.py) and [benchmark](../scripts/test/measure_software_phase7.py) are traceable. Isolation selects memory/temporary DBs before imports; the benchmark rejects a cached engine aimed elsewhere. The [incident](phase7_database_incident.md) remains unresolved; documentation validation must not use the historical DB.

Documentation-only check:

```powershell
.venv311/Scripts/python.exe scripts/test/check_phase8_docs.py
```

This standard-library checker imports no backend and opens no SQLite connection. It checks local links, evidence hashes, terminology and recorded values. External URLs are not network-validated.

## Untested targets

AI >=80%, physical response <=2 seconds, Wi-Fi success >=95%, repeatability <=10%, controlled alerts and physical display >=95% remain targets. Use the [measurement procedures](iot_system_testing_phase7.md) in separately prepared tests, preserving all attempts and failures. In-process HTTP is not wireless evidence; unsynchronized device clocks cannot establish physical latency.

The [Phase 4 protocol](calibration_procedure_p1_p4.md) proposes **5% range/mean** repeatability; Phase 7 specifies **10% sample-SD/mean (CV)**. These are different statistics, not interchangeable pass limits. Neither has physical results. Agree/report the metric before testing without rewriting earlier records.

Earlier evidence remains in [Phase 3](phase3_report.md), [Phase 4](phase4_report.md), [Phase 5](phase5_report.md) and [Phase 6](phase6_report.md). MicroPython `.mpy` checks are bytecode compilation, not UF2 flashing, sensing, timing or Wi-Fi verification. Pico W operation is not physically verified; cloud transfer is not tested.
