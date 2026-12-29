# Presentation outline - preparation draft

Markdown outline only, 2026-10-18; not a final deck or approval to exhibit. Original competition poster/decks remain unchanged: [source inventory](../references.md). Suggested order, not school-mandated timing. Assign actual speakers later; no member contribution is invented.

| Section | What to say/show | Evidence and explicit pending result |
| --- | --- | --- |
| 1. Problem and approved scope | Detection-only controlled pressure-condition monitoring; explain the motivation without claiming clinical effectiveness | [Requirements](../requirements.md), [school mapping](../school_capstone_compliance.md): medical-scope/chronic-disease eligibility and school approval pending |
| 2. System that actually exists | Local FastAPI/SQLite, four locations, React, simulation; distinguish historical ESP32 reference and planned Pico W | [Architecture](../architecture.md), [hardware](../hardware_status.md): acquisition/ADC/wiring not physically verified |
| 3. Three functions | Fixed-rule RiskEngine; unavailable learned AI advisory; bilinear virtual sensing | [Claims](claims.md), [model status](../model_status.md), [interpolation source](../../dashboard/src/services/monitoring.ts) |
| 4. Data/calibration method | Full session CSV, source/quality flags, original records, independent protocol labels; show recorded versus calculated columns | [Collection](../session_collection.md), [calibration audit](../calibration_audit_phase4.md), [dataset guide](../dataset_preparation_phase4.md): actual P1-P4 calibration/collection pending; 82 public frames excluded |
| 5. Honest results | Show the single results table, software p95 AND failed first request; show test scope/date | [Results](../results.md): 295 tests, 27 dashboard checks, 40/40 fixtures and build are recorded software evidence; no physical/cloud result |
| 6. Simulation demonstration | State SIMULATION before changing pressure; show risk, estimated map, alerts and offline state | [Short demo](demo_script.md): isolated temporary DB only; AI remains unavailable |
| 7. AI evaluation plan | Independent reviewed labels; session/participant/window separation; training-only CV; untouched test once | [ML policy](../ml_policy_phase5.md), [rubric draft](ml_rubric_draft.md), [readiness](../phase6_readiness.json): zero eligible sessions, no compatible final model or accuracy |
| 8. Limitations and next steps | Database incident/recovery, cold latency, hardware and calibration, collection/training, physical/cloud validation, real logbooks | [Roadmap](../development_roadmap.md), [incident](../phase7_database_incident.md), [checklist](README.md): project not exhibition-ready |

Keep "software-tested", "pending", "failed" or "not tested" next to the relevant figure. Do not show a historical confusion matrix as a current result. The heatmap caption must identify four locations and interpolated cells, with simulation source. State normalized units, no kPa. A repeated illustrative screenshot is not a new experiment.

The historical [rubric reference](../references.md) calls for positive/negative results, reasoning, evidence, readable figures, genuine sources and participation. Do not adopt its old grading weights, dimensions or a student guide's presentation timing as current rules. Bring real member logbooks; use [the blank template](logbook_template.md) only for truthful records.
