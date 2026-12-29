# Phase 5 report: independent labels, causal features and evaluation methodology

Completed in the original `C:/Users/moham/Desktop/UlcersShield` folder on **2026-10-07**. **Phase 5 only. No final model was published; no ≥80% accuracy claim is made. Phase 6 has not begun.**

## Inspection and preservation

Read Git status, project/ancestor instruction locations, `docs/phase4_report.md`, public/derived dataset manifests, Phase 3 collection code/schema, simulation, feature, training, inference and ML API code, requirements and current tests before editing. No applicable `AGENTS.md` was found. The expected ML service/API/seed/preparation/test/documentation changes were listed before editing. Existing unrelated modified/untracked work was preserved; no reset, checkout, cleanup, branch change or commit was performed.

Before/after SHA-256 checks matched **26/26 protected files**: every existing file under `data/` (datasets, five SQLite databases, model/evaluation, public originals/derived sample and their manifests/notices), existing phase reports and experimental calibration JSON. No original dataset, database, report or model artifact was overwritten or relabelled. No migration, GPIO, hardware choice, calibration coefficient, heatmap, dashboard design or cloud deployment change was made.

The audit found an existing scenario-target builder rather than a current direct RiskEngine target generator. Its faults were incorrectly assigned EMERGENCY pressure targets; high temperature was assigned MEDIUM despite baseline pressure; recovery and increasing trajectories had one target for their entire trace. Temporal extraction lacked sample-level device/session scope, treated duration as cumulative threshold time, bridged long gaps, silently filled missing values and keyed live history only by device. The training path could automatically rebuild the historical dataset and overwrite the model/report, fitted candidates without fold-local preprocessing, tolerated unfair class coverage and chose a holdout among alternatives. `/ml/status` marked any existing artifact available without compatibility checking.

## Exact label definitions and creation routes

New policy: **`labels.v2.pressure-protocol-faults-excluded`**. Targets describe intended controlled **prototype pressure conditions**, not patient outcomes or medical diagnoses. They are assigned independently from the predeclared simulation protocol; no RiskEngine score, transmitted `risk`, feature threshold, future observation or prior prediction supplies ground truth.

| Simulation scenario | Target |
| --- | --- |
| `normal` | LOW |
| `elevated_pressure` | MEDIUM |
| `high_pressure`, `prolonged_high_pressure` | HIGH |
| `emergency` | EMERGENCY: intended critical bench pressure, not a medical emergency |
| `high_temperature` | LOW: baseline pressure with elevated environment |
| `increasing_pressure` | Planned LOW → MEDIUM → HIGH stages |
| `pressure_recovery` | Planned HIGH → MEDIUM → LOW stages |
| `sensor_fault`, `communication_failure` | Null pressure target; explicit excluded fault diagnostics |

For N≥3 planned ramp/recovery observations, stage at zero-based i is `min(2,floor(3i/N))`. N<3 has no target. A fault injected into any scenario removes the pressure target. Noise or a measured threshold crossing does not determine the intended label. The existing normalized simulator profiles remain; seeded runs now reproduce exact software inputs and record the synthetic ten-second schedule explicitly.

All label routes were audited: controlled simulation creation, dataset reading/validation, session feature preparation, live telemetry/prediction/alerts, ML API training/dataset routes and public derivation. Simulation targets are checked against the independent policy at evaluation boundaries. Phase 3 exported condition names create **no automatic ML target**. Future hardware labels require a separately reviewed bench protocol/reviewer and subject provenance. Public posture labels stay unchanged and excluded. The telemetry-to-ML rule-risk argument was removed; operational v1 RiskEngine/alert behavior remains separate and unchanged.

Fault rows stay recoverable in new simulation exports with packet/fault information and `quality_approved=false`; they do not train a pressure classifier. Stored historical labels remain untouched. Details: [Phase 5 ML contract](ml_policy_phase5.md).

## Feature schema and equations

New feature version: **`features.v3.causal-session-time`**; dataset version: **`pressure.dataset.v5.causal-protocol`**. There are 30 ordered numeric inputs: the prior 26 input names with corrected temporal/missingness definitions, plus `temperature_available`, `humidity_available`, `temporal_support_seconds`, `window_sample_count`.

The same `TemporalFeatureStream` and packet adapter serve controlled dataset creation, offline session preparation and inference. A valid pressure observation needs explicit source/device/session/sample/sequence, four valid normalized sensor readings and a timezone-aware acquisition timestamp. Missing/naive times are not assigned an invented interval, and raw-only data do not silently supply ML normalization. Optional missing temperature/humidity/rates remain null; model vectors use NaN with fold-local preprocessing.

Let `m_i` be the four-sensor mean, `q_i` their maximum, and `t_i` the actual timestamp in seconds. Continuity requires adjacent sequence numbers, valid observations, and `0<Δt≤30 s`. Elevated/high thresholds are normalized **0.65/0.80**; rolling horizon is **300 s**. These are feature parameters, not target-generation rules.

- Pressure rate: `(m_i−m_(i−1))/Δt`, normalized units/s, from the immediately preceding contiguous valid observation; null at start/reset.
- Temperature rate: `(T_i−T_(i−1))/Δt`, °C/s, only if both adjacent temperatures are present; no bridging a missing value.
- Pressure duration: `t_i−t_onset` for the current observation-supported q≥0.65 episode, otherwise 0. It is distinct from cumulative threshold time, starts at the first observed qualifying point and can exceed the rolling horizon.
- Time above each threshold: sum `max(0,t_b−max(t_a,t_i−300))` for contiguous pairs whose **two endpoints** are above that threshold. Crossing times/intermediate measurements are not invented.
- Rolling mean: arithmetic mean of observed m in `[t_i−300,t_i]` within the current contiguous segment; rolling max: largest observed q; rolling variance: population `Σ(m−mean)²/n`.
- Temporal support: actual supported adjacent intervals clipped to the rolling horizon; count: observed samples inside that horizon; availability flags: explicit environmental presence.

Duplicates/late sequences or timestamps do not mutate accepted history. Fault/quality exclusions, sequence gaps and gaps >30 s break evidence; new sessions never borrow another session/device/source history. The stream retains a scoped onset for long episodes and one rolling-boundary predecessor; contributing/onset sample identities are exported for window-overlap checks. Sample-weighted rolling statistics and endpoint continuity are documented assumptions; they do not verify unobserved physical behavior. No kPa output is added.

V1 transport has no collection-session identity. Its detection/alerts/heatmap continue working, but new temporal ML advisory requires an explicit trusted session and never guesses a run from sequence zero. The ML service supports v1/v2 packet objects with supplied session context; v2 native ADC values are not rescaled into v1 raw codes. The existing v2 API remains collection-only. Offline/live numeric definitions and results match in tests. This phase does not route unverified collection data into serving inference.

## Dataset provenance and limitations

New offline session feature exports preserve original sample columns in `original_csv_row_json`, packet JSON, identity/source/timing/condition/configuration, quality selection and input/output hashes. They use Phase 4 screening and leave labels blank. A removed observation produces a sequence gap and resets history. Original/excluded records remain recoverable. New dataset and manifest paths must not exist; historical defaults cannot be automatically rebuilt.

Evaluation accepts one known source at a time, only quality-approved, unflagged, currently versioned and independently labelled observations. It checks synthetic targets, manifest hash, four-pressure-class semantics and required pressure/time features. Hardware annotations require independent protocol/reviewer and bench/participant provenance; applicable participant/cohort identity cannot be omitted.

Current limitations:

- Historical simulation dataset: old feature/label contract and no current manifest; **not eligible**, preserved without changes.
- Own hardware: no verified P1–P4 pressure collection/ground truth or final sensor/ADC calibration; **evaluation is not currently feasible**.
- All **82 PMD derived frames remain excluded**. Range, physical units and orientation are unresolved. Posture codes/labels are never renamed as risk classes or mixed into this task.
- Separately seeded simulation runs still share templates. Group-disjoint simulation alone cannot establish cross-person, cross-sensor, cross-domain or clinical performance.

The preparer and reservation CLI are repeatable and documented. Only temporary software fixtures were generated/run here, not a new published training dataset or physical measurements.

## Split, selection and final-test separation

The planner merges rows connected by an independent source/session, applicable source/cohort/participant, or contributing window sample identity. It never falls back to device-only grouping. This conservatively joins related records rather than creating independent experiments.

Reservation uses **one fixed-seed GroupShuffleSplit**, seed **42**, holdout **25% of groups**; stable sample-ID ordering makes it reproducible. No seed/fold search uses final-test labels or metrics. A frozen/new reservation records IDs, source, versions, folds and a training identity digest; the CLI also records input SHA-256 and refuses overwrite.

Require all four classes, at least four independent supporting groups/class before reservation, at least three supporting training groups/class after reservation, complete holdout class coverage, and complete fitting/validation class coverage in each of **three StratifiedGroupKFold training-only folds**, shuffle/seed 42. If insufficient, report **not feasible**; do not manufacture groups, clone sessions, relabel, merge classes, select another seed or report misleading partial-class evaluation.

Candidate selection receives **only reserved training rows**. Membership is checked before reading a supplied test record's features/label. Every training sample is validated once across CV; session/participant/window disjointness is asserted for all partitions. Each fold fits a new median-imputation/missing-indicator → StandardScaler → classifier Pipeline using only fitting groups. Default logistic-regression/random-forest candidates use fixed seeds; mean training-CV macro F1 selects a candidate. The Phase 5 routine performs no full-training refit, final test prediction/score or artifact dump. [scikit-learn guidance](https://scikit-learn.org/1.7/modules/cross_validation.html) supports this separation and [Pipeline](https://scikit-learn.org/1.7/modules/generated/sklearn.pipeline.Pipeline.html) keeps learned preprocessing inside folds.

No final reservation/evaluation for the current historical/public/hardware data is claimed: none is eligible. Temporary software-session fixtures verify that reservation stays untouched by candidate selection, that participants/windows cannot cross boundaries and that insufficient independence is reported explicitly. They do not establish project accuracy.

## Old-model behavior and Phase 6 requirements

The saved feature-v2/label-v1 model and its evaluation stay byte-for-byte unchanged as history. `/ml/status` now reports **incompatible**, current/artifact versions and `retrainingRequired=true`. Historical evaluation data remain accessible with an explicit historical notice. The loader checks feature version, ordered names, label policy, exactly four pressure classes, allowed source and serving approval; compatible-but-unapproved fixtures/candidates cannot serve.

Inference returns unavailable without a pressure prediction from the old model. Historical stored predictions remain intact but the latest-advisory route suppresses incompatible risk/confidence as current output. Training and default dataset-replacement API routes return **409** in Phase 5; full `MLTrainingService.train` is explicitly blocked. Temporary dummy/pipeline fixtures exercise compatibility and fold execution only and write under temporary test directories.

**Retraining is required** to create a compatible model under the new feature/label definitions. Phase 6 must separately approve eligible data, reviewed targets, the frozen reservation, full training, independent validation and any serving artifact. No final model, final test metric or ≥80% accuracy claim exists from Phase 5.

## Verification

Full regression command:

```powershell
.venv311/Scripts/python.exe -m pytest tests/backend tests/firmware/test_pico_w.py -q
```

**238 passed, 20 warnings, 65.19 seconds.** This includes **71 Phase 5 ML checks**, Phase 4 unit/schema/provenance/filter/public transformation checks, v1/v2 API/CSV collection, source/boot/sequence enforcement, populated temporary migration and Pico W firmware-host regression. The earlier focused Phase 5 run passed 67 checks before four coverage additions; those additions passed in the full suite.

A subsequent robustness check ensures that a truncated generator trace cannot change labels by replacing the planned N with its observed length. After explicitly using the predeclared request count, the new truncation test and existing independent-label/reproducibility checks passed: **3 passed in 1.04 seconds**. There are **239 distinct passed checks across these runs**, including **72 Phase 5 checks**. No numerical fixture score is reported as project performance.

Focused ML checks include:

- Future/other-device/session/source history cannot change current features.
- Irregular rates, cumulative-versus-current-episode duration, rolling variance, exact 30 s boundary and 400 s ongoing episode with onset provenance.
- Missing time/pressure/environment, fault/quality/sequence/long-gap resets; duplicate/late rejection without state rewrite.
- RiskEngine patched to raise while building labels; independently checked static/staged targets; fault/posture exclusion; reproducible seeded CSV and hash guard.
- Session export feature parity with live v2, original-row preservation, no automatic condition labels, excluded-row gaps and unavailable connections.
- Participant/session/window overlap rejection and conservative component merging; small/unsupported groups/classes fail feasibility; fixed reservation remains order-invariant and non-overwritable.
- Final-test row guarded to raise if its features/label are inspected during selection; preprocessing spy confirms each imputer fits exactly its fitting-fold rows; tampered folds/reservations fail.
- Historical feature/label models, unapproved matching artifacts and posture-class artifacts fail compatibility; a small temporary pipeline fixture verifies missing-value execution without publication.
- Old stored predictions stay intact, current status is incompatible and default training/dataset replacement is blocked.

Warnings are existing Starlette/TestClient, FastAPI lifecycle and Alembic configuration deprecations. No convergence warnings or production training occurred. Ruff passed on all 13 changed Python files after local import fixes; `git diff --check` passed with existing Windows LF/CRLF notices. All 26 protected SHA-256 comparisons matched. No dashboard build or firmware bytecode build was repeated because those implementations are unchanged; host firmware tests are not radio verification.

## Files changed

New:

- `backend/app/services/ml_labels.py`
- `backend/app/services/ml_evaluation.py`
- `scripts/data/prepare_ml_session_features.py`
- `scripts/data/plan_ml_evaluation.py`
- `tests/backend/test_ml_evaluation_phase5.py`
- `tests/backend/test_ml_session_phase5.py`
- `docs/ml_policy_phase5.md`
- `docs/phase5_report.md`

Modified:

- `backend/app/services/ml_features.py` — shared causal session/time features and explicit missingness.
- `backend/app/services/ml_training.py` — versioned/non-overwriting preparation, source/manifest checks and Phase 5 training block.
- `backend/app/services/ml_inference.py` — scoped common stream, explicit-session requirement and artifact compatibility gate.
- `backend/app/services/simulation_service.py` — optional recorded seed/start time; existing profiles unchanged.
- `backend/app/services/telemetry_service.py` — removes rule risk from the ML call; import organization only otherwise.
- `backend/app/api/v1/endpoints/ml.py` — compatibility status, historical prediction handling and write-route blocks.
- `tests/backend/test_ml_pipeline.py` — replaces obsolete feature/training assumptions with focused causal/label/version checks.
- `docs/model_status.md`, `docs/api.md`, `docs/testing.md`, `README.md` — current behavior, contracts, test commands and phase boundary.

No existing dataset/database/report/model artifact, calibration record, Phase 3 collection implementation, firmware, dashboard or deployment file was changed.

## Physical status and stop point

**No Pico W sensing or calibration has been physically verified.** Final ADC selection/wiring, four-sensor normalization, contact/load calibration, repeatability, measured acquisition timing, wireless transport and all medical outcomes remain **not physically verified**.

**Stop after Phase 5. Await the owner's approval before Phase 6.**
