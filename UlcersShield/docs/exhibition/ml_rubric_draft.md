# Team ML evidence rubric - draft for teacher review

Prepared 2026-10-18. This is a **team-proposed evidence checklist**, not an official school grading rubric, assigned score or completed evaluation. SCHOOL-01 asks for a dataset and ML rubric; a confirmed current rubric remains missing: [reference status](../references.md). Teacher review is pending. No weights or grades are invented.

| Criterion | Evidence needed before marking satisfied | Current status |
| --- | --- | --- |
| Correct task and independent labels | Controlled bench pressure protocol/reviewer, not RiskEngine, faults or public postures; four pressure classes | Pending: no eligible hardware labels |
| Dataset provenance and quality | Device/session/source, acquisition time/sequence, actual ADC/sensors, original CSV/packet, flags, exclusion and hash manifest | Tools software-tested; eligible hardware dataset pending |
| Adequate independent groups | Four supporting groups/class minimum, fixed plan has fair train/CV/test class coverage; participants/windows cannot cross | Pending: zero eligible groups in every class |
| Reproducible feature semantics | `features.v3.causal-session-time`, shared causal extraction, true timestamps, missing/gap handling and policy metadata | Infrastructure software-tested; final physical data pending |
| Fair candidate comparison | Logistic Regression, Random Forest, Gradient Boosting or documented exclusion; preprocessing fitted only inside training folds | Grouped infrastructure software-tested; full eligible-data comparison pending |
| Locked final test | Seed 42, 25% grouped holdout untouched during three-fold training CV selection; no retuning after test | No final reservation/evaluation exists |
| Complete performance report | Once-only accuracy, macro precision/recall/F1, balanced accuracy, per-class support and labelled confusion matrix, group/source/version details | Not tested; no final metrics |
| School accuracy target | >=80% classification accuracy on the controlled prototype grouped final test, with limitations | Not tested; unsupported as a current claim |
| Reproducible compatible artifact | New versioned artifact, current feature/label metadata, approval/compatibility checks; historical model retained | Current artifact incompatible; advisory unavailable |
| Honest scope | Simulation/public/hardware separate; no medical or ulcer-prediction accuracy inference | Required in all presentation materials |

Follow [Phase 5 policy](../ml_policy_phase5.md) and [Phase 6 readiness](../phase6_report.md). Missing/failed criteria remain visible; do not manufacture groups/measurements, change labels or use the final test to improve a score. This draft changes no algorithm, feature, model or evaluation result.
