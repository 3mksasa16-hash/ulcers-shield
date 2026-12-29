# Phase 6 readiness report — final hardware training pending

Assessed **2026-10-07** in the original `C:/Users/moham/Desktop/UlcersShield` folder. **Decision: NOT READY. Phase 6 final training is pending, not complete.** No final project classifier was trained, selected, refitted, finally tested or published. No hardware-based accuracy claim, including the school ≥80% target, is supported.

## Readiness decision first

| Controlled pressure class | Quality-approved real hardware samples | Independently labelled hardware sessions | Independent supporting groups | Additional supporting groups needed at minimum |
| --- | ---: | ---: | ---: | ---: |
| LOW | 0 | 0 | 0 | 4 |
| MEDIUM | 0 | 0 | 0 | 4 |
| HIGH | 0 | 0 | 0 | 4 |
| EMERGENCY | 0 | 0 | 0 | 4 |

There are no eligible device/session IDs, acquisition timestamp ranges, class annotations or groups to reserve. The [machine-readable evidence](phase6_readiness.json) records counts, source inventories, SHA-256 hashes, current model status and the fixed split policy. No final dataset manifest or train/test reservation was frozen, because no eligible hardware dataset exists. The readiness JSON is an audit snapshot, not a training dataset manifest.

The Phase 5 policy requires **four independent supporting groups per class** before reservation, at least **three training groups per class** afterward, and all four classes in the holdout and in every fitting/validation partition of three-fold CV. For the existing procedure's separate single-condition sessions, collect **at least four new independent sessions per class: 16 total**. That is a concrete missing floor, not a guarantee of feasible evaluation or a statistically justified sample-size estimate. Long sessions, more frames and repeated exports cannot replace independent groups. Participants or overlapping windows can connect several sessions into one group.

Separately reviewed mixed-condition sessions may support several classes, so summing per-class deficits is not a universal minimum number of sessions. They must preserve each condition's independently planned annotation and temporal provenance. No session should be invented, cloned or relabelled to meet coverage.

Even after meeting the count floor, the **single seed-42 GroupShuffleSplit draw, 25% of groups held out**, and **seed-42 three-fold StratifiedGroupKFold** can lack class coverage. Run the existing feasibility check on the genuine completed collection; report failure and collect additional independent evidence if necessary. Do not reroll seeds, inspect test metrics for selection, or reduce the required classes.

## Inspection and evidence

Read Git status, applicable instruction locations, `docs/phase5_report.md`, `docs/ml_policy_phase5.md`, collection schema/service/procedure, dataset/public manifests, current preparation/training/evaluation/inference/API code and tests before editing. No applicable `AGENTS.md` was found. Two parallel read-only reviews independently checked the data and split policy. Proposed changes were listed before editing. Existing modified/untracked work was preserved; no reset, cleanup, branch change or commit was performed.

| Existing evidence | Actual contents | Why it cannot support final hardware training |
| --- | --- | --- |
| `data/exports/` | README only; no session CSV export | No collected prototype session evidence |
| Five `data/sqlite/*.db` files | None has `collection_sessions` or `collection_samples` | No Phase 3 collection identities, timing, quality or reviewed labels |
| `data/sqlite/ulcers_shield.db` | 1,604 legacy sensor readings, 401 risk-history records, 401 saved ML predictions | Historical detection/prediction records lack independent controlled pressure ground truth; never promoted to labels |
| Four historical validation DBs | No sensor observations or collected sessions | Software/migration history only |
| `data/ml/simulation_dataset.csv` | 1,200 simulation rows, 40 simulated sessions; old `simulation.dataset.v4.no-battery.synthetic-ground-truth`; no current manifest | Simulation is not real prototype evidence and old semantics are incompatible |
| `data/derived/phase4_pmd_four_regions/` | 82 frames in CSV and JSONL, both representing the same 82 observations; all JSONL records unselected | Public mat source, Supine posture, unresolved range/units/orientation; no original acquisition time/session; excluded |
| Public download/derivation manifests | Original public IDs, attribution, hashes and exclusion evidence | Public posture labels remain posture labels, never pressure-risk classes |

The default backend points to the unchanged historical SQLite DB. No collection DB override or alternative hardware dataset was found in the inspected workspace. SQLite inspection used read-only URI connections with `query_only`; no schema migration or runtime initialization was run against originals.

## Files changed and readiness checks

- `backend/app/services/ml_readiness.py` — deterministic, read-only source inventory, current manifest/version/hash validation, hardware provenance/acquisition/quality checks, conservative session/participant/window group counts, per-class deficits and fixed-policy feasibility. It cannot train, select candidates, score the final test or publish a model.
- `scripts/data/check_training_readiness.py` — writes a **new** audit JSON and refuses an existing output path.
- `backend/app/services/ml_training.py` — training remains blocked; explanation now says Phase 6 final training is pending eligible independently labelled real hardware data.
- `backend/app/services/ml_inference.py` — incompatible-model explanation reflects the current pending-data decision.
- `backend/app/api/v1/endpoints/ml.py` — status and `/ml/train` explanations reflect pending final training; `/ml/train` remains HTTP 409.
- `tests/backend/test_ml_readiness_phase6.py` — focused readiness, exclusion, integrity, grouping, read-only inspection and fallback tests; fixtures are software identities or explicitly simulated/public data.
- `docs/phase6_readiness.json` and this report — evidence snapshot and next collection requirements.

The checker excludes simulations/public/unknown sources before counting hardware. A declared hardware CSV additionally needs the current hash-verified dataset manifest, current feature/label versions, independently reviewed bench annotation/reviewer/subject provenance, approved unflagged records, original strict v2 packet and original collection-row evidence. Device/time/sequence/normalized values must agree; unavailable/faulted acquisition cannot pass. Original unusable, late-arrival, gap or quality-annotation flags remain exclusions. Session-wide duplicates and combined-export duplication cannot inflate support. Missing/malformed evidence fails closed.

The checker examines original device acquisition time, never assigns an interval or upgrades backend receipt time to acquisition time. Sequence gaps in a quality-filtered feature sequence do not invent continuity; the unchanged Phase 5 stream resets temporal evidence. The preserved original arrival/gap evidence is also checked. Hardware source declarations and hashes alone **do not prove physical operation**. A future software-gate pass still needs human review of the actual bench evidence; it never automatically enables production training or serving.

Repeat the audit after genuine collection, using a new report name:

```powershell
.venv311/Scripts/python.exe -m scripts.data.check_training_readiness data docs/phase6_readiness_AFTER_COLLECTION.json
```

## What must be collected and reviewed

1. Obtain and confirm the Pico W, actual four-channel ADC, sensor construction/channel identities, fixture and normalization method. ADS1115 remains a recommendation, not a purchase/wiring decision. No GPIO, acquisition wiring or live kPa output is added here. The historical ESP32/single-sensor trials are not calibration of P1–P4 or a future ADC.
2. Follow [P1–P4 calibration/repeatability](calibration_procedure_p1_p4.md) and [controlled session collection](session_collection.md). Record measured contact area, known loads, placement, baselines, repetitions, actual timestamps, sampling configuration, raw counts and normalized values. Verify sensing and Wi-Fi physically and retain the observations, failures and uncertainty.
3. Before each bench trial, agree and record LOW baseline, MEDIUM elevated, HIGH high/sustained, and EMERGENCY critical **prototype bench pressure conditions**, with load magnitude, contact area, dwell and timing/stage schedule. No medically safe/harmful threshold is implied. Collection labels `normal/elevated/high/prolonged/increasing/recovery` do not automatically become ML labels. The existing schema has no `emergency` condition; record a separately reviewed critical bench protocol and independent EMERGENCY annotation explicitly rather than renaming a fault or silently changing collection enums.
4. Use new session IDs per independent condition/repetition; preserve source, device/boot/sensor/ADC configuration, start/end times, UTC acquisition/receipt times, sequences, quality flags and notes. Review controlled annotations independently of RiskEngine, features or predictions. Record `label_source=reviewed_bench_protocol`, `annotation_protocol_id`, `annotation_reviewer`, `annotation_subject_kind=bench` or `participant`, current label-policy version and the independently supported `target_label`. Applicable participants need both participant ID and cohort namespace.
5. Keep untouched full session CSV exports and their hashes. Prepare causal features with the shared Phase 5 engine into new paths. Preserve original row/packet/configuration/quality evidence and the source export hash; separately reviewed labels need a new current hash-verified manifest. Inspect exclusions rather than restoring flags to inflate data. Retain all originals and exclude sensor/network faults as diagnostics, not EMERGENCY targets.
6. Reassess the independent-group floor and fixed split. More repeats from one participant or overlapping temporal windows may require additional independent participants/sessions. No sample count or accuracy guarantee is established by the minimum group floor.

All four pressure classes currently lack eligible real measurements and independently reviewed physical ground truth. No class can currently support a final hardware-based classifier evaluation.

## Model behavior and conditional work not executed

The saved historical `latest_model.joblib` remains feature **`features.v2.temporal`**, label policy **`labels.v1.synthetic-scenario-ground-truth`**, random forest version **`20260930210235`**. Current `/ml/status` reports **incompatible**, `retrainingRequired=true`. Live AI advisory returns **unavailable** with no pressure prediction/confidence. The historical evaluation report and saved predictions remain recoverable, with incompatible old predictions suppressed as current advice.

Current schema remains **`features.v3.causal-session-time`**, **`labels.v2.pressure-protocol-faults-excluded`**, **`pressure.dataset.v5.causal-protocol`**. Feature equations, thresholds, temporal semantics, labels, preprocessing and seed were not changed. **Retraining is required**, after real data and evaluation become eligible.

No candidate selection was run on project data. The Phase 5 candidate factories currently include Logistic Regression and Random Forest; there is no documented technical reason to exclude Gradient Boosting. An eventual eligible final-training implementation must compare **all three** within training-only CV, fit preprocessing in every fitting fold, select on training-CV macro F1, refit all training groups, evaluate the untouched test once, then preserve history and save a new versioned artifact only after compatibility/evaluation checks. That conditional implementation is deferred because this readiness gate failed.

No accuracy, macro precision/recall/F1, balanced accuracy, class support metrics or confusion matrix from a new final test exists. Train/CV/test groups reserved or evaluated: **0/0/0**. No target score was chased and the ≥80% school target remains unsupported. Any eventual result must be described as classification accuracy on controlled prototype data, never clinical accuracy or ulcer prediction. AI advisory remains separate from operational RiskEngine and physical fault alerts. V1 detection and v2 collection behavior are retained.

## Verification

| Check | Result |
| --- | --- |
| `python -m pytest tests/backend/test_ml_readiness_phase6.py tests/backend/test_ml_pipeline.py tests/backend/test_ml_evaluation_phase5.py tests/backend/test_ml_session_phase5.py -q` | **109 passed**, 1 existing dependency deprecation warning, 5.99 s |
| `python -m pytest tests/backend tests/firmware -q` | **276 passed**, 20 existing dependency/lifecycle/Alembic deprecation warnings, 38.15 s |
| Ruff on the six changed Python files | **Passed** |
| Read-only inventory CLI and repeat audit | **Not ready**, 0 eligible hardware samples, old artifact **incompatible** |
| Before/after SHA-256 of every original `data/`, `docs/`, `config/` file | **62/62 unchanged**, including all five DBs, original datasets, public/derived manifests, historical model/evaluation, calibration records and prior reports |
| Final Git status | Existing modified/untracked structure retained; no reset/cleanup/commit |

The focused 109 tests are a subset of the 276 regression tests; they are not additional independent test totals. There are **37 new Phase 6 readiness tests**. Coverage includes reproducible/order-invariant reservations, session/participant/window separation, training-only selection, fold-local preprocessing, poisoned final-test rejection, current artifact contract/serving approval, historical inference fallback, source/quality/manifest exclusions, timestamp/sequence identity, malformed evidence, duplicate combined exports, fixed-plan failure despite sufficient counts, new-only audit output and populated temporary-DB preservation. Existing v1 detection-only API, v2 collection/CSV, quality filtering, populated temporary migration and firmware-host tests passed.

Tests use temporary paths/databases and software fixtures, including temporary test estimators/artifacts where the existing regression tests exercise compatibility or CV. They do not create project hardware measurements or project model metrics. No Pico W firmware build, physical acquisition, calibration or Wi-Fi test was performed in this phase; six firmware-host tests are software checks. No database migration was applied to originals. Feature/label semantics, historical calibration, all original datasets and saved models remain intact.

**Pico W sensing, calibration and wireless operation remain “not physically verified.”** No physical sensor test, real collection, hardware accuracy claim or physical pass result was created. Work stops at Phase 6 readiness assessment; final training remains pending. No dashboard, cloud or exhibition work was begun.
