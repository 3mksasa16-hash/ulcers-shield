# System test evidence

Software-only evidence is separate from physical targets.

| requirement_id | target | measured_result | unit | status | date | method | source | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R1_AI_ACCURACY | >=80% grouped final-test accuracy | not tested | percent | not-tested | 2026-10-19 | Untouched grouped test after eligible real-data training | controlled_hardware_dataset | Phase 6 pending; zero eligible hardware sessions; model incompatible |
| R2_END_TO_END | <=2000 ms physical sensor-to-dashboard | not tested | ms | not-tested | 2026-10-19 | Common-clock controlled load to dashboard presentation measurement | prototype_hardware | No synchronized physical endpoints; software timings are separate |
| R3_WIRELESS | >=95% telemetry success | not tested | percent | not-tested | 2026-10-19 | Unique accepted sequence numbers / attempts in a declared Wi-Fi run | prototype_hardware | Pico W wireless operation not physically verified; retries do not inflate successes |
| R4_REPEATABILITY | <=10% repeated identical-load variation | not tested | percent | not-tested | 2026-10-19 | Per P1-P4, sample SD / mean baseline-corrected response * 100; report n and uncertainty | prototype_hardware | Final ADC and normalization/calibration pending; near-zero mean is not assessable |
| R5_ALERT_RELIABILITY | 100% expected HIGH/EMERGENCY alerts in controlled valid cases | not tested | percent | not-tested | 2026-10-19 | Expected alerts observed / predeclared controlled cases, including cooldown escalation | prototype_hardware | Software checks cannot establish physical reliability; fault diagnostics are separate |
| R6_DASHBOARD_DISPLAY | >=95% correct display of valid accepted packets | not tested | percent | not-tested | 2026-10-19 | Matched device/sequence/corners/risk/source in displayed snapshots / valid accepted packets | prototype_hardware | Physical/cloud display run not tested; software rendering evidence is separate |
| R7_CLOUD_TRANSFER | Successful authenticated HTTPS telemetry and dashboard reception | not tested | percent | not-tested | 2026-10-19 | Controlled trace through actually deployed endpoint | deployed_cloud | No deployment or demonstrated cloud transfer |
| S2_ASGI_RESPONSE | <=2000 ms software POST + snapshot GET p95 | 42.37209999701008 | ms | pass | 2026-10-19 | perf_counter around TestClient POST plus GET, temporary SQLite | software_simulation | n=40; mean=27.063 ms; max=90.702 ms; no TCP/Wi-Fi/sensor/browser timing |
| S2_ASGI_MAXIMUM | <=2000 ms for every software POST + snapshot GET | 90.70160001283512 | ms | pass | 2026-10-19 | Maximum of all perf_counter intervals, including the first request | software_simulation | n=40; cold request retained; software only, not sensor-to-dashboard latency |
| S3_API_ACCEPTANCE | 100% declared valid software fixtures | 100.0 | percent | pass | 2026-10-19 | HTTP acceptance count / attempted software packets | software_simulation | 40/40; explicit simulation source; not wireless success |
| S5_ALERT_CASES | 100% software HIGH/EMERGENCY cases and cooldown pairs | 100.0 | percent | pass | 2026-10-19 | Read actual persisted alert state for each controlled software packet | software_simulation | 40/40; no physical load tests |
| S6_API_DISPLAY_CONTRACT | 100% correct software snapshot contracts | 100.0 | percent | pass | 2026-10-19 | Verify accepted packet identity, sequence, four values, source, risk and receipt metadata | software_simulation | 40/40; UI rendering measured separately; not physical display reliability |
