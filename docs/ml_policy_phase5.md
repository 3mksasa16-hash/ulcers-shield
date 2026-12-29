# Phase 5 ML label, feature and evaluation contract

This is methodology repair, not a final model release. No deployment accuracy, medical outcome or physical sensing performance is established. Phase 6 approval is required for full training, final test evaluation and a serving artifact.

## Versioned independent ground truth

- Feature schema: **`features.v3.causal-session-time`**, 30 ordered numeric inputs.
- Label policy: **`labels.v2.pressure-protocol-faults-excluded`**.
- Prepared dataset: **`pressure.dataset.v5.causal-protocol`**.
- Seeds: 42 for reservation/CV and the base simulation seed; each simulated protocol run records its own seed.

`LOW`, `MEDIUM`, `HIGH`, `EMERGENCY` describe intended controlled **prototype pressure conditions**, not diagnoses, observed tissue injury or ulcer outcomes. The intended simulator scenario/stage is the target, declared before observations; it is not obtained by scoring readings, looking at future readings, calling RiskEngine, copying a transmitted `risk` object or using an ML prediction. The following is a synthetic protocol policy, not a physically validated pressure or clinical threshold policy.

| Scenario | Exact target policy |
| --- | --- |
| `normal` | LOW throughout: intended baseline pressure |
| `elevated_pressure` | MEDIUM throughout: intended elevated pressure |
| `high_pressure` | HIGH throughout: intended high localized pressure |
| `prolonged_high_pressure` | HIGH throughout: intended sustained high pressure |
| `emergency` | EMERGENCY throughout: intended critical bench pressure, not a medical emergency |
| `high_temperature` | LOW throughout: baseline pressure with elevated temperature; temperature alone does not define pressure ground truth |
| `increasing_pressure` | Planned LOW → MEDIUM → HIGH stages |
| `pressure_recovery` | Planned HIGH → MEDIUM → LOW stages |
| `sensor_fault`, `communication_failure` | Null pressure target, explicit fault flags, excluded diagnostics |

For a ramp/recovery protocol of N planned observations with N≥3, observation i has `stage=min(2,floor(3i/N))`, with zero-based i. N comes from the predeclared request, even if the generated/observed trace is truncated. Stage membership uses that schedule, not generated pressure values, future measurements or the final observed trace length. N<3 has no target because the three stages cannot be represented fairly. Any sensor/system fault, including a fault injected into another scenario, removes its pressure target. These diagnostics remain in new synthetic exports, with faults and `quality_approved=false`.

The generator retains its existing normalized profiles and synthetic ten-second schedule, with optional explicit random seed/start time added for reproducibility. The noise is a simulator property; targets remain intended conditions and can differ from a numerical threshold crossing. New separately seeded runs share profile templates and are **not independent physical experiments**. Do not claim that session-disjoint simulation proves generalization to another sensor, person or data generator.

### Label creation routes audited

1. `MLDatasetBuilder.build_simulation_dataset`: uses only `ml_labels.intended_pressure_label`; fault rows are unlabelled. Scenario seed, planned index/count, source, session, packet, policy versions and quality are recorded. Existing datasets are never rebuilt implicitly.
2. `_read_dataset`/evaluation validation: requires the current hash-verified manifest/schema, quality approval and known provenance, and checks each synthetic target against the declared protocol. It does not generate a target from feature values. Historical v4 rows are not silently promoted.
3. Phase 3 session feature preparation: creates **no target** from `condition`, notes, RiskEngine or a posture. A future hardware target must have a separately reviewed bench protocol, reviewer and explicit bench/participant provenance. Existing own-hardware ground truth is unavailable.
4. Live telemetry: RiskEngine/transmitted scores remain the separate v1 detection/alert path. The rule-risk argument was removed from the ML call. Rule outputs, alerts and stored predictions are not training-label sources. Existing fault alert behavior is retained for v1 compatibility; alert severity is not pressure ground truth.
5. ML API: default dataset replacement and `/ml/train` return 409 in Phase 5. No route creates a final model or final test score. Admin authorization is retained.
6. Public PMD transformation: unchanged posture code/label and `source=public_pressure_mat`; all 82 records remain excluded. Evaluation rejects public-mat data and mixed sources, even if a caller supplies pressure-like labels.

## Causal timestamp features

The shared `TemporalFeatureStream` is used by the controlled dataset builder, offline Phase 3 feature preparation and `MLInferenceService`. There is no independent training-only temporal formula. A sample requires a quality-approved, fault-free four-sensor normalized observation with source/device/session/sample/sequence identity and a timezone-aware acquisition timestamp. Naive or missing times are not assigned UTC or replaced by an invented interval. Optional missing environmental values stay null. V1 raw-only values are not silently normalized by the ML extractor.

Let `t_i` be the actual timestamp in seconds, `v_ij` the normalized reading of sensor j, `m_i=(Σ_j v_ij)/4`, and `q_i=max_j(v_ij)`. Elevated threshold θe=**0.65**, high threshold θh=**0.80**, rolling horizon W=**300 seconds**. These are documented normalized prototype feature thresholds, not target-label definitions or kPa thresholds.

Continuity requires adjacent sequence numbers, strictly increasing timestamps, valid four-channel pressure and `0 < t_i−t_(i−1) ≤30 seconds`. The 30-second limit is a versioned engineering cutoff for accepting observation continuity, not a substitute sampling interval or a physically verified acquisition limit. A session start, sequence gap, fault/quality exclusion or longer gap starts new temporal evidence. Duplicate/late sequence or time is rejected by the feature stream without mutating accepted history. A retry of sequence zero does not reset a session. Different source/device/session keys never share history. Future history is ignored.

| Feature | Exact definition and edge behavior |
| --- | --- |
| `pressure_change_rate` | `(m_i−m_(i−1))/(t_i−t_(i−1))`, normalized units/second, using the immediately preceding contiguous valid observation; null at a start/reset |
| `temperature_change_rate` | `(T_i−T_(i−1))/(t_i−t_(i−1))`, °C/second, only when both adjacent observations have valid temperature; null otherwise, never bridges an unavailable temperature |
| `pressure_duration` | `t_i−t_onset` for the current uninterrupted observation-supported episode with q≥0.65; 0 when current q is below threshold or at the first above-threshold observation. Onset is retained across rolling-window expiry, so a supported 400-second episode is 400 seconds |
| `time_above_elevated`, `time_above_high` | Sum `max(0,t_b−max(t_a,t_i−W))` over contiguous adjacent pairs (a,b) with **both** endpoint q values ≥ the corresponding threshold. Only the interval inside the rolling horizon is counted |
| `rolling_mean` | Arithmetic mean of m over valid observations whose timestamps lie in `[t_i−W,t_i]` in the current contiguous segment |
| `rolling_max` | Maximum observed q in that rolling set |
| `rolling_variance` | Population variance `Σ(m−rolling_mean)²/n` over that set; 0 for one observation |
| `temporal_support_seconds` | Sum of supported adjacent elapsed intervals clipped to the rolling horizon; 0 at a start/reset |
| `window_sample_count` | Number of valid observations inside the rolling horizon |
| `temperature_available`, `humidity_available` | 1 for a present, finite in-range value; otherwise 0 |

Threshold crossing time between unlike endpoints is unknown; no crossing point or intermediate measurement is manufactured. Durations are evidence from observed endpoints and a documented continuity assumption, not proof that an unobserved pressure never dipped between samples. Rolling statistics are **sample-weighted**, not time-weighted; irregular acquisition density can influence them. This choice is explicit and identical offline/live. They use a timestamp horizon, not a fixed row count.

The stream keeps one predecessor around the rolling boundary to clip supported intervals and a scoped onset sample for longer episodes. `window_sample_ids`/exported `window_sample_ids_json` preserve contributing observation/onset identities for overlap checks. No pressure duration/rate is capped to an arbitrary scalar range and no missing value becomes zero in the extractor/vectorizer.

The spatial inputs remain normalized P1–P4; temperature/humidity use °C/% when available. Mean, min, max, range, population variance/SD, hotspot count, corner-average center estimate and horizontal/vertical gradient definitions are explicit in `ml_features.py`. Temperature and humidity are now null when absent, rather than fabricated zero. No kPa conversion is added. Missing temperature/humidity/rates become NaN in the model input only, with imputation and missingness indicators inside the training-fold pipeline; this does not create a recorded sensor value or invent an elapsed interval.

### Live compatibility

The v1 transport has no session ID. V1 detection, alerts, persistence and heatmap remain functional; new ML temporal advisory does not guess an independent session from sequence zero, uptime or a missing timestamp. A trusted caller must supply `session_id` to the ML service. The v2 service adapter accepts native four-channel sensor objects directly; it never rescales signed ADC counts into v1 counts. The existing v2 API remains **collection-only**. Its CSV preparer and the ML service use the same sample adapter and temporal engine when a valid session is supplied.

## Dataset preparation and source separation

Use the full original Phase 3 export and [Phase 4 quality policy](dataset_preparation_phase4.md): invalid/flagged records stay in originals/exclusion files. The new feature CLI preserves original accepted sample columns inside `original_csv_row_json`, with packet JSON, source/session/device/sequence, timestamps, original metadata/condition/configuration and input/output hashes. Labels remain blank until separately reviewed ground truth exists. A removed row leaves a sequence gap and resets evidence; the preparer does not smooth across it.

```powershell
# New output path only. No label creation, training, original-data modification or publication.
.venv311/Scripts/python.exe -m scripts.data.prepare_ml_session_features PATH_TO_FULL_SESSION.csv NEW_FEATURES.csv
# Current compatible labelled dataset only; writes a new reservation or explicit infeasibility.
.venv311/Scripts/python.exe -m scripts.data.plan_ml_evaluation NEW_LABELLED_DATASET.csv NEW_RESERVATION.json
```

The synthetic builder also requires an explicit new path and writes a `.manifest.json`; it refuses existing dataset/manifest paths. Production training does not auto-rebuild the historical dataset. Hash/version/provenance checks precede eligibility. Simulation, hardware and public mats cannot be mixed in one evaluation task. Missing/unreviewed targets, faults, flags and unknown sources are not training-ready.

The current historical simulation dataset has old features and label semantics and no current manifest. It is preserved and is **not eligible for current evaluation**. The 82 PMD frames remain excluded for unresolved range, units and orientation. There are no verified, independently labelled P1–P4 hardware sessions. A new compatible, independently reviewed dataset is needed; Phase 5 runs only software fixtures in temporary directories.

## Group-aware reservation and selection

1. Validate the complete source/quality/version/label/provenance contract. Use globally recorded session IDs, never fall back to device as an independent session. A hardware annotation must declare bench versus participant provenance. Applicable participant IDs require a cohort namespace and cannot be omitted.
2. Merge rows connected by the same source/session, source/cohort/participant, or contributing window observation identity. This conservatively joins related records; it does not manufacture new independent experiments. Frames/windows in a session stay together, including windows that share an onset outside the rolling horizon.
3. Use **one** `GroupShuffleSplit` draw with seed **42** and final-test fraction **0.25 of groups**. Sort input by stable sample ID for order invariance. Record/freeze the reservation before selection. Do not try alternative seeds/folds to improve test labels or scores. Test class coverage is checked only for feasibility; no test feature or outcome enters candidate selection.
4. Require all four target classes and at least four independent groups supporting each before reservation; after reservation require at least three supporting training groups/class and all classes in the holdout. Require all classes in every fit and validation fold of **three-fold `StratifiedGroupKFold`**, shuffle/seed 42. If the fixed plan lacks coverage, report **evaluation not feasible**. Do not clone sessions, merge classes, reinterpret labels, reduce to misleading partial-class metrics or quietly choose another split.
5. Pass **only reserved training records** to candidate selection. Exact ID membership and identity digest are checked before feature/label reads. Each training record is validated exactly once across the three validation folds. Assert session, participant and window disjointness within CV and against the reserved final test.
6. Each candidate/fold gets a new `Pipeline`: median `SimpleImputer` with explicit missingness indicators and retained empty columns, `StandardScaler`, classifier. Fit imputation/scaling/classifier only on that fold's fitting groups. Default candidate factories are logistic regression and random forest with fixed seeds. Choose by mean **training-CV macro F1**, using all four classes. No final-test score enters selection. No full-training refit, model dump or final-test evaluation exists in the Phase 5 selection routine.

This follows the installed scikit-learn 1.7.2 [group cross-validation and held-out-test guidance](https://scikit-learn.org/1.7/modules/cross_validation.html) and [Pipeline](https://scikit-learn.org/1.7/modules/generated/sklearn.pipeline.Pipeline.html) behavior. Entirely absent optional values may receive fold-local fallback imputation; these are model preprocessing, not measured environment or inferred timestamps.

`EvaluationPlan.write_new` and the plan CLI refuse overwriting a reservation. The plan records seed, source, both versions, train/test sample and component identities, fold membership and a training identity digest; the CLI also records input SHA-256. Future Phase 6 must preserve this reservation and approve the final test protocol before evaluation. No final split for the current historical/PMD/hardware data is claimed because none is eligible. Temporary independent software-session fixtures validate execution and separation only; no fixture metric is a project accuracy result.

## Historical model and Phase 6 boundary

The old model/evaluation files stay byte-for-byte unchanged as history. Loading checks both feature and label policy versions, exact ordered feature names, exactly the four pressure classes, allowed source and explicit serving approval. A matching unapproved candidate/fixture still cannot serve. `/ml/status` says **incompatible** for the old feature-v2/label-v1 artifact, with `retrainingRequired=true`; preserved evaluation data are clearly historical. Inference returns unavailable without a pressure prediction rather than applying new features to the old model. Old stored predictions remain recoverable but the latest-advisory endpoint suppresses incompatible risk/confidence as current output.

Retraining is **required** for a compatible serving model under the new definitions. None was published here. Phase 6 must separately approve eligible data, ground truth, reservation and full training/validation. No ≥80% accuracy claim is made.

No Pico W sensing or calibration has been physically verified. Final sensor/ADC normalization, real timing, wireless transport, controlled loads, repeatability and all clinical outcomes remain unverified. Phase 5 stops before Phase 6.
