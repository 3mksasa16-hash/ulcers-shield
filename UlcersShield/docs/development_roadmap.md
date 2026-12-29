# Remaining work in practical order

Documentation reviewed 2026-10-18. This list authorizes no later-phase work. Phase 7 software is finished; Phase 6 final training remains pending. [Evidence package](exhibition/README.md).

1. **School eligibility/references - pending.** Obtain written medical-scope review against the chronic-disease exclusion, current-year rubric and approval of the draft ML rubric. Confirm controller, safety, portability and logbook expectations: [compliance](school_capstone_compliance.md).
2. **Database recovery - unresolved.** Review the [exact incident inventory](phase7_database_incident.json). Eleven previous device metadata values remain unavailable. Keep originals/backups and audit history intact; the older ZIP is not an exact restore point.
3. **First-request latency - failed software maximum.** Retain 2,429.48 ms; diagnose separately in isolation and preserve later cold/warm runs alongside it. P95 58.16 ms does not pass an every-request or physical <=2-second target.
4. **ADC/wiring - pending.** Obtain Pico W and confirm converter, supplies, identities, divider, drivers, timing and normalization. ADS1115 remains proposed; no GPIOs are assigned here.
5. **Physical calibration/collection - not tested.** Measure area, known loads, baselines, repeatability, uncertainty and timestamps per P1-P4. Keep complete traces, faults, exclusions and independent annotations: [calibration](calibration_procedure_p1_p4.md), [collection](session_collection.md).
6. **Phase 6 training - pending.** Reassess genuine data under the [fixed policy](ml_policy_phase5.md). Four independent supporting groups/class is necessary, not sufficient. Compare three required candidates with training-only CV; evaluate the untouched grouped test once only if eligible. No >=80% result exists.
7. **Physical/cloud validation - not tested.** Review v2-to-detection integration; measure sensing, Wi-Fi, actual end-to-end timing, alerts/display, optional environment, portability and an authenticated HTTPS cloud trace.
8. **Exhibition materials - preparation drafts.** Apply [poster corrections](exhibition/poster_changes.md) to a new copy after review; rehearse labelled simulation, gather genuine member logbooks and confirm packaging. Required evidence remains missing.

Documentation completion is separate from overall project readiness. No recovery, model training, deployment or physical test occurs in Phase 8.
