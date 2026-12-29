# Phase 8 - documentation preparation report

Prepared **2026-10-18** in `C:/Users/moham/Desktop/UlcersShield`. **Documentation preparation is separate from overall project readiness.** The evidence package is a draft; the project is not exhibition-ready while required evidence and approvals remain missing. Work stops after Phase 8.

## Inspection and evidence

Checked applicable instruction locations and Git status before editing. No applicable AGENTS.md was found. Existing modified/untracked work was retained; no reset, branch change, commit or cleanup was performed. Read Phase 4-7 reports, ML policy, calibration records/audit/procedure, readiness snapshot, database incident and raw/combined Phase 7 results, then inspected relevant implementation/contracts. Expected documentation areas were listed before edits.

Read the supplied five-page **Grade 12 Semester 1 2026/27 challenge** and historical **2023/24 exhibition rubric**; inspected the old poster's actual text and rendered layout. The file named `protofolio rubric.pdf` is a student-authored guide, and S'26 journal material is a tips/examples guide. Neither replaces a current official rubric or actual team logbooks. Current-year marking/ML rubric approval, written medical-scope eligibility and real logbooks remain missing: [references](references.md).

The challenge explicitly excludes chronic-disease projects and requires school-board approval for a relevant medical application. This creates an unresolved scope/eligibility question for the old ulcer framing. It is not waived by presenting a bench simulation or renaming the project. The [compliance matrix](school_capstone_compliance.md) reports this and hardware/cloud/AI/calibration gaps without inventing exemptions or grading weights.

## Documentation changed and evidence organized

- Updated `README.md`; `docs/architecture.md`, `api.md`, `requirements.md`, `deployment.md`, `testing.md`, `database.md`, `model_status.md`, `development_roadmap.md`, `decisions.md`, `calibration.md`, `dataset_preparation_phase4.md`, `session_collection.md`, `telemetry_contract_pico_w.md`.
- Updated component READMEs under `backend/`, `dashboard/`, `firmware/`, `firmware/pico_w/`, `data/`, `data/exports/`, `data/sqlite/`.
- Added [hardware status](hardware_status.md), [references](references.md), [school compliance](school_capstone_compliance.md) and the [single presentation results table](results.md).
- Added [exhibition index/checklist](exhibition/README.md), [claims guide](exhibition/claims.md), [presentation outline](exhibition/presentation_outline.md), [poster revision plan](exhibition/poster_changes.md), [short isolated simulation demo](exhibition/demo_script.md), [team ML rubric draft](exhibition/ml_rubric_draft.md) and [unfilled logbook template](exhibition/logbook_template.md).
- Added [evidence manifest](exhibition/evidence_manifest.json), [documentation checker](../scripts/test/check_phase8_docs.py), [validation output](phase8_checks.json) and this report. The checker is a standalone standard-library documentation utility, not an application behavior change.

Prior phase reports, ML policy, snapshots, numerical result artifacts, calibration JSON, datasets and saved model/evaluation remain original evidence. `docs/calibration.md` retains its entire original byte sequence as a prefix with an appended current explanation; trial values were not replaced. Original poster/deck/reference files and the preserved working database/recovery copy remain protected.

## Verified status against the reports

Phase 7 software work is finished. Its **recorded 2026-10-07** verification is 295 backend/firmware-host tests, 27 dashboard checks, one 40/40-packet display check and a production build. There was no broad rerun in Phase 8. These are software records, not board execution or physical-speaker/browser-paint proof. No standalone original test/build console transcript was found; the claims are traceable to the dated report and source tests.

The [results table](results.md) preserves software p95 **58.16 ms**, mean **102.89 ms** and the **2,429.48 ms first-request maximum**, which **failed** the every-request <=2-second software target. API and DOM timings are separate; neither is physical sensor-to-dashboard latency. All physical/AI/cloud targets remain not-tested. The measured JSON files were not rewritten.

Phase 6 final training remains **pending**, with zero eligible hardware sessions for every pressure class and no compatible final model. AI stays unavailable, distinct from deterministic RiskEngine and mathematical virtual sensing. Feature semantics remain `features.v3.causal-session-time` and labels remain `labels.v2.pressure-protocol-faults-excluded`; retraining is still required once eligible real data exist. No feature, label, model, split, training or inference code was changed.

Pico W acquisition/calibration/wireless remain **not physically verified**. ADS1115 is proposed, no wiring/pins are assigned. The existing MicroPython host build is application `.mpy` bytecode compilation, not UF2 flashing or running a physical board. V1 detection remains the current dashboard path; v2 remains collection-only, with future live integration pending. Cloud transfer is **not tested**; no service was launched or deployed.

## Calibration and unsupported claims

Recorded ADC trials/means and 0.4/0.8/0.12 references remain unchanged. At the poster's documented **25 cm2** assumption, `A=0.0025 m2`, `F=mg` with `g=9.81`, and `P=F/A/1000` calculate **0.3924/0.7848/1.1772 kPa** for 0.1/0.2/0.3 kg. These are assumption-based references, not experimentally verified pressure. The high-load 0.12/1.2 conflict and exact historical sensor/ADC identity remain unresolved. They calibrate neither P1-P4 nor a future ADC; runtime stays normalized 0-1.

The old 5% range/mean repeatability proposal and Phase 7 10% CV target are explicitly distinguished; neither is physically passed. The team must agree the metric before testing, not equate them or rewrite history.

Current documentation removes serving-AI implications, stale feature-v2/polling/fallback descriptions and a dangerous bare-server launch/training recipe. The poster/deck **preparation drafts** flag pumping, automatic adaptation, redistribution, 20-30% hotspot reduction, 100% AI accuracy, subsecond physical latency, reliable Wi-Fi/cloud, clinical/user-study benefits and unverified cost/power claims. Original competition files are unchanged, not silently corrected.

## Validation and database protection

[Machine validation](phase8_checks.json) **passed**: 97 Markdown files, 420 local links, 80 unchanged evidence/source hashes, result/terminology checks and 3 PowerShell example syntax checks. Of 662 original files inventoried, 641 are unchanged and exactly 21 authorized documentation files changed; none is missing or unexpectedly changed. There are 15 new documentation/checker files. The original calibration-document byte prefix is preserved; all data/model/code files, prior reports and original poster/deck/reference files match their starting hashes. `git diff --check` passed with existing LF/CRLF notices. External web links were not network-checked. Future demo commands were syntax-checked in temporary files using the PowerShell parser only, not executed. No backend was imported, SQLite connection opened, migration run, server started, packet submitted, application test rerun or model loaded/trained. External web URLs were not network-validated. Local/Git-ignored sources still need deliberate portable packaging and member review.

Database recovery remains unresolved. No incident rows were deleted/restored; the eleven prior device metadata values remain unrecovered. The historical working DB and persistent incident copy were byte-hash checked only and match their preserved hashes. No recovery, assumed ZIP replacement or migration occurred. The older temporary duplicate path recorded in Phase 7 was already unavailable at initial Phase 8 inspection; it was not deleted by this task. This is recorded in the manifest. The persistent copy at `C:/Users/moham/Desktop/UlcersShieldRecovery/Phase7_20261007/ulcers_shield.db` remains intact.

## Remaining blockers, in order

1. Written school scope/eligibility decision, current rubric/ML rubric approval and actual member logbooks.
2. Database recovery review preserving original/audit history and addressing the eleven unrecovered metadata values.
3. Investigate first-request latency separately in isolation; retain the original failed result alongside any later runs.
4. Confirm actual Pico W/ADC/wiring/normalization, then physically calibrate P1-P4 and collect independent quality-approved load/area/time-labelled sessions.
5. Complete Phase 6 only when data pass the fixed grouped policy; compare required candidates and report one untouched final test. Four independent supporting groups/class is a necessary floor, not a guarantee.
6. Validate physical sensing/Wi-Fi/latency/alerts/display, safe/portable operation and a real authenticated HTTPS cloud path.
7. Obtain approval for new poster/deck copies, perform an isolated rehearsal and finish truthful printed team evidence.

**Phase 8 documentation preparation only. Overall project readiness is not established. Stop and await the owner's next instruction.**
