# Exhibition evidence index and checklist

**Preparation draft, 2026-10-18. Documentation organized; project not exhibition-ready.** [School compliance](../school_capstone_compliance.md) and [results](../results.md) expose missing requirements. Phase 7 software is finished; Phase 6 final training remains pending. No new measurements are represented here.

## Evidence index

| Area | Open this evidence | Current status |
| --- | --- | --- |
| School brief/rubrics | [References, pages and source files](../references.md), [compliance matrix](../school_capstone_compliance.md) | Current brief found; 2023/24 rubric historical; current rubric/eligibility approval pending |
| Source/architecture | [Architecture](../architecture.md), [backend telemetry](../../backend/app/services/telemetry_service.py), [dashboard](../../dashboard/src/pages/DashboardPage.tsx) | Implemented/software-tested; keep source snapshot/version with presentation |
| Firmware/hardware | [Pico W source/host checks](../../firmware/pico_w/README.md), [hardware](../hardware_status.md) | Bytecode/host checks only; actual sensing/wireless not physically verified |
| Dataset provenance | [Preparation policy](../dataset_preparation_phase4.md), [public download manifest](../../data/public/physionet_pmd_1_0_0_sample/download_manifest.json), [derived manifest](../../data/derived/phase4_pmd_four_regions/manifest.json), [attribution](../../data/derived/phase4_pmd_four_regions/ATTRIBUTION.md) | Sources separate; 82 public frames excluded; no posture-to-risk relabelling |
| Collection records | [Session/CSV procedure](../session_collection.md), [exports status](../../data/exports/README.md), [readiness inventory](../phase6_readiness.json) | Workflow software-tested; zero eligible hardware sessions, no hardware CSV evidence |
| Model/evaluation | [AI status](../model_status.md), [exact ML policy](../ml_policy_phase5.md), [readiness](../phase6_readiness.json), [team ML rubric draft](ml_rubric_draft.md) | Old artifact historical/incompatible; no final hardware accuracy/confusion matrix |
| Calibration | [Unchanged trials](../../config/calibration_data.json), [audit](../calibration_audit_phase4.md), [future protocol](../calibration_procedure_p1_p4.md) | Assumption-based calculations; high-load/sensor/ADC conflicts unresolved |
| Requirements/results | [Single results table](../results.md), [raw machine results](../phase7_system_results/summary/results.json), [API intervals](../phase7_system_results/software_timing_details.json), [DOM evidence](../phase7_system_results/software_display_details.json) | Passes, failed first request and untested physical targets retained |
| Test evidence | [Phase 7 report](../phase7_report.md), [test guide](../testing.md), [frontend checks](../../dashboard/tests/monitoring.test.tsx), [backend checks](../../tests/backend/test_system_phase7.py) | Reported 295/27 plus 40-packet check/build; no new broad run |
| Dashboard/demo | [Demonstration draft](demo_script.md), [claims guide](claims.md), [presentation outline](presentation_outline.md) | Simulation explicitly labelled; real browser/speaker rehearsal still needed |
| Cloud | [Configuration/limits](../deployment.md), [hosted template](../env/cloud_backend.env.example) | Not deployed; cloud transfer not tested |
| Database/audit | [Incident report](../phase7_database_incident.md), [exact row inventory](../phase7_database_incident.json) | Unresolved; no deletion/restore; eleven prior metadata values unrecovered |
| Original poster/decks | [Source inventory](../references.md), [required poster changes](poster_changes.md) | Originals preserved; revisions/outline are drafts |
| Team logbooks | [Unfilled member template and print checklist](logbook_template.md) | Actual roster, member records and hard copies pending |
| Package traceability | [Evidence paths/hashes](evidence_manifest.json), [Phase 8 checks](../phase8_checks.json), [Phase 8 report](../phase8_report.md) | Documentation checks only; no physical verification implied |

## Checklist before any readiness claim

- [ ] Written school scope/eligibility decision, current-year marking rubric and teacher review of the draft ML rubric.
- [ ] Database recovery decision reviewed separately; protected originals/backups remain untouched by demonstrations.
- [ ] Failed first-request latency investigated with new isolated evidence; original failure retained.
- [ ] Actual controller, ADC, wiring, sensor identities, power and fixture confirmed; no assumed ADS1115 purchase or pin map.
- [ ] Measured P1-P4 calibration, repeatability/uncertainty and known-load collection logs, full exports and exclusion manifests.
- [ ] Eligible independent labels/groups and compatible Phase 6 final training/test evidence; no substitute synthetic accuracy claim.
- [ ] Physical sensing/Wi-Fi/latency/alerts/display and real cloud trace, plus school safety/portability review.
- [ ] Revised poster/deck created as new copies after approval, with software/physical scope on every result and image.
- [ ] Rehearsal on an isolated temporary DB; verify UI/sound/failure handling without calling it a physical test.
- [ ] Actual dated contributions and a printed logbook for each member, teacher-required signatures and source references.
- [ ] Portable handout folder contains approved source references, source snapshot, manifests, attribution and dated results. Many current links point to local/Git-ignored files; inspect access before copying. No credentials or historical working DB/backups belong in the handout.

No checkbox is filled merely because a template, host test or configuration exists. Stop at preparation until actual evidence is supplied and reviewed.
