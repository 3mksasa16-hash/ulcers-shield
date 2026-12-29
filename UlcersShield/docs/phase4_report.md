# Phase 4 report: calibration evidence and traceable datasets

Completed in the original `C:/Users/moham/Desktop/UlcersShield` working folder. **Phase 4 only. Phase 5 has not begun and requires the owner's approval.**

## Inspection and preserved work

Before editing, Git status, applicable instruction locations, Phase 3 report, collection schema/service/procedure, current calibration JSON/backend/legacy firmware, current ML status and existing tests were inspected. No applicable project or ancestor `AGENTS.md` was found. The original poster was located under `C:/Users/moham/Desktop/LOs/Ulcers Shield Poster English.pdf`; its full page and table/caption were visually inspected. The existing working tree already contained modified `.gitignore`, README and requirements plus many untracked project files. Proposed offline audit, quality-screening, public-data transformation and documentation changes were communicated before editing. No reset, checkout, unrelated cleanup, commit, branch change or migration of the real database was performed.

Original datasets, SQLite databases, calibration JSON and saved model/evaluation were preserved. SHA-256 before/after comparison matched all **12 protected files**: existing simulation dataset, model and evaluation; five existing SQLite databases; calibration JSON; and ML feature, training and inference modules. The poster SHA-256 also remains `4f5d3b0db17a367fdaee3330b4c6f4da6d394fffd6fd5e24c825a0eb24ddf2ca`. No new own-hardware measurements were collected or invented.

## Calibration evidence and calculations

The poster Table X caption explicitly states **25 cm² for one handmade pressure sensor**. This is a documented assumption; no area measurement trace or uncertainty survives in the inspected records. Its table says `0,12` kPa at 0.3 kg while its caption says approximately `1.2`. Existing JSON and historical source retain `0.12` unchanged.

| Mass | Preserved ADC trials | Preserved mean | Recorded reference | Calculated reference assuming 25 cm² and g=9.81 |
| --- | --- | --- | --- | --- |
| 0.1 kg | 908, 943, 938 | 929.7 | 0.4 kPa | 0.3924 kPa |
| 0.2 kg | 1059, 1094, 1089 | 1080.7 | 0.8 kPa | 0.7848 kPa |
| 0.3 kg | 1709, 1744, 1739 | 1730.7 | 0.12 in table/JSON; 1.2 in caption | 1.1772 kPa |

`1 cm²=10^-4 m²`, so `25 cm²=0.0025 m²`. `F=mg` gives 0.981, 1.962 and 2.943 N. `P=F/A` gives 392.4, 784.8 and 1177.2 Pa; dividing by 1000 gives the values above. They round to 0.4/0.8/1.2 kPa. Rough `g=10` gives those rounded references exactly.

At 0.3 kg, `0.12 kPa=120 Pa` implies `A=2.943/120=0.024525 m²=245.25 cm²`, approximately ten times the stated area. The written 0.12/1.2 entries differ by a factor of ten. A misplaced decimal or different area could explain this, but neither is established. **Calculated from a documented assumption is distinct from experimentally verified.** No recorded value was silently rewritten, calibration fitted or live kPa enabled.

The table identifies one handmade sensor but no physical serial/build or P1–P4 assignment. The caption says “ESP32/ADS module” and the table says “Mean ADS”; retained ESP32 firmware uses 12-bit analog reads. These historical ESP32-era records do not establish the exact converter used for these particular trials, its model/gain/attenuation/reference/channel, or an ADS1115. Values below 4095 alone cannot resolve that ambiguity. They calibrate neither all four Velostat sensors nor a future Pico W/external-ADC path.

Full evidence, calculations and unresolved items: [calibration audit](calibration_audit_phase4.md). Future testing: [P1–P4 calibration/repeatability procedure](calibration_procedure_p1_p4.md). It specifies measured contact footprint, total known mass/tare, native ADC identity/configuration, timestamps and sensor serials, baselines, at least five independent load applications, plateau intervals, ascending/descending hysteresis, remount/day repeats and uncertainty propagation. The proposed engineering repeatability target is `100 × (max(x_i)−min(x_i))/|mean(x_i)| ≤5%`, where each `x_i` is an independently applied plateau mean minus its preceding baseline, with consistent response polarity. SD/CV and absolute baseline noise/drift are also recorded. This target is prospective and no physical test is marked passed.

## Session dataset preparation

Phase 3 full exports already contain the required raw readings, normalized values, identifiers, timing, condition, sensor/ADC configuration, notes and quality flags. Its `usable_only` filter alone does not screen all collection flags. The new **offline** `phase4.strict.v1` policy revalidates packets and their repeated metadata/columns and excludes invalid, duplicate, quality-annotated, unavailable/faulted, out-of-order, gap-flagged and unsynchronized/non-increasing-time samples. Current missing ranges or interior missing sequences exclude the whole session under this conservative initial policy. A high reading status alone is retained. Spreadsheet-safe identifier escaping is handled for comparisons while original cells are preserved.

Outputs are separate `candidates.csv`, `excluded.csv` and `manifest.json` in a new directory. Every original sample column remains intact; added fields specify dataset source, policy, selection and reasons. The manifest preserves the original metadata row, input/output hashes and counts. Originals are never overwritten, rows are not deleted from SQLite, and excluded values remain recoverable. Candidate data require independent ground truth and physical validity review before any future ML use; no temporal windows are created. Details and commands: [dataset preparation](dataset_preparation_phase4.md).

Hardware source declarations are validated against the session and packet; they are not authentication or physical verification. Simulation remains explicitly simulation. Public mat data use a separate schema, directory and source. No source is relabeled as another.

## Public pressure data suitability and actual inspection

Reviewed [PhysioNet Pressure Map Dataset v1.0.0](https://physionet.org/content/pmd/1.0.0/), its original description, experiment guide, official checksum list and [ODC Attribution v1.0 license](https://physionet.org/content/pmd/view-license/1.0.0/). Source/attribution/license links are retained with downloads and derived data. Original publication: Pouyan et al., BHI 2017, DOI `10.1109/BHI.2017.7897206`; dataset DOI `10.13026/C2W09K`.

Experiment I has 13 participants and 17 posture/state codes; nominal 1 Hz text frames with 2048 tab-separated values, described as 32 × 64, approximately two minutes per position. Experiment II has eight participants and 29 states; its 27 × 64 files average approximately 20 frames, limiting temporal use. These posture labels are not risk classes.

The small real public record `experiment-i/S1/1.txt` was safely downloaded and matched its published SHA-256 `9b67bd23c0e07c4fba2100dff137dfe9045d18aa508f61a25ec6ef02433adf29`. Actual shape is **82 × 2048**, not an assumed 120 frames. Observed range is **0–3841**; **915 cells in 81 frames** exceed the published Experiment I maximum of 1000. This unresolved discrepancy is retained and flagged without clipping or normalization.

The separate demonstration produces four means over fixed 512-cell index quadrants, assuming C-order 32-row/64-column layout and including zeros. It preserves participant `S1`, source file identity, original code `1`/label `Supine`, source URL/hash/version, frame index and nominal elapsed time. Independent session ID and absolute timestamp remain null because the source supplies neither. Anatomical orientation, flattening order and physical units are not independently established; all outputs remain flagged and **all 82 are excluded from ML preparation**. No values are presented as Pico W/Velostat measurements, ADC counts, normalized sensor pressure or kPa.

Actual outputs: `data/derived/phase4_pmd_four_regions/four_regions.csv`, `four_regions.jsonl`, `manifest.json`, `ATTRIBUTION.md`. Public originals and derived outputs are new, separate, Git-ignored local artifacts; the existing datasets are untouched. The [preparation document](dataset_preparation_phase4.md) gives repeatable download/transformation commands, full provenance and limitations.

PMD is suitable for studying pressure-mat posture data and demonstrating a traceable spatial aggregation. It does not establish Velostat/Pico W domain equivalence or LOW/MEDIUM/HIGH/EMERGENCY ground truth. Range, units and orientation need resolution before any ML proposal.

## Prospective evaluation and AI semantics

The documented plan reserves complete public participants and all their files/frames in one partition, and complete independently repeated own-hardware sessions/protocols in one partition, with stronger device/build/day or participant grouping where required. Approximately 70/15/15 group proportions are an illustrative future target, not assignments. No final split, accuracy or model performance claim is produced.

Own sessions need independently logged known loads, measured areas and uncertainties, load-change/release times, dwell durations, sensor/ADC configuration, repeats and protocol adherence for `normal`, `elevated`, `high`, `prolonged`, `increasing`, `recovery`. None currently has verified multichannel measurements. None of the existing four ML classes has verified four-sensor hardware support. Public postures are not renamed; rule-engine predictions are not used as circular ground truth.

**Feature semantics, names/order, temporal features, labels, training code and saved models remain unchanged.** Collection APIs, live normalized 0–1 output, heatmap, dashboard design, cloud deployment and firmware are unchanged. No training, fitting of live calibration, feature extraction through the current ML pipeline, inference experiment, final splitting or model evaluation was performed. Offline region means are a distinct public-data demonstration, not a modification of the model's features.

No retraining is required by these offline Phase 4 additions. Suitability of the existing simulation-trained model for future real hardware is unestablished. Any future training with prepared measurements requires separate approval and disjoint validation; whether hardware evidence permits retaining the model or requires retraining is a later evidence-based decision.

## Tests and results

| Check | Result |
| --- | --- |
| Combined Phase 4 + existing calibration/collection/v2/migration regression command below, before three final edge/schema additions | **124 passed, 6 warnings, 41.88 s** |
| Final focused Phase 4 unit/schema/provenance/quality/public transformation suite | **57 passed, 1 warning, 2.61 s; no skips** |
| Published record and experiment-guide download SHA-256 verification | Passed |
| Public CLI extraction on the actual verified record | Passed; 82 separate derived rows |
| Existing v1 detection-only API and v2 collection regression | Passed within combined suite |
| Populated temporary migration upgrade/constraints/downgrade | Passed within combined suite; no Phase 4 schema changes |
| Ruff on all 10 new Python files; generated JSON Schemas match models and validate as Draft 2020-12 | Passed |
| `git diff --check` | Passed; existing Windows LF/CRLF notices only |
| Protected-file SHA-256 and source poster comparison | 12/12 protected files unchanged; poster unchanged |

Combined command:

```powershell
.venv311/Scripts/python.exe -m pytest tests/backend/test_calibration_audit_phase4.py tests/backend/test_dataset_preparation_phase4.py tests/backend/test_public_pressure_phase4.py tests/backend/test_calibration.py tests/backend/test_collection.py tests/backend/test_planned_pico_contract.py tests/backend/test_collection_migration.py -q
```

Final focused command:

```powershell
.venv311/Scripts/python.exe -m pytest tests/backend/test_calibration_audit_phase4.py tests/backend/test_dataset_preparation_phase4.py tests/backend/test_public_pressure_phase4.py -q
```

There are **127 distinct passed checks across these runs**: 57 current Phase 4 checks and 70 unchanged regression checks. Public checks use the existing downloaded sample, with no test-time network calls; they explicitly skip on machines without it. Unit fixtures are software arithmetic; numeric telemetry fixtures are simulation. Tests create temporary databases/output directories. No training tests were run. Warnings are existing Starlette/TestClient and Alembic configuration deprecations. Source-PDF inspection used a host PyMuPDF install; project requirements were not changed by this phase.

No firmware build or physical test was attempted in Phase 4 because firmware is unchanged and the board/final ADC are unavailable. Actual contact-area/load verification, P1–P4 calibration, repeatability, acquisition timing, Pico W sensing and wireless transmission are **not physically verified**. No medical outcome is verified.

## Files changed in Phase 4

New source files:

- `backend/app/schemas/datasets.py`
- `backend/app/services/calibration_audit.py`
- `backend/app/services/dataset_preparation.py`
- `backend/app/services/public_pressure_dataset.py`
- `scripts/data/prepare_session_dataset.py`
- `scripts/data/fetch_pmd_sample.py`
- `scripts/data/derive_pmd_regions.py`
- `tests/backend/test_calibration_audit_phase4.py`
- `tests/backend/test_dataset_preparation_phase4.py`
- `tests/backend/test_public_pressure_phase4.py`
- `docs/calibration_audit_phase4.md`
- `docs/calibration_procedure_p1_p4.md`
- `docs/dataset_preparation_phase4.md`
- `docs/contracts/phase4_session_preparation.schema.json`
- `docs/contracts/phase4_public_regions.schema.json`
- `docs/phase4_report.md`

Updated documentation/configuration:

- `.gitignore` — ignores only new public/derived data directories in addition to pre-existing rules.
- `README.md` — Phase 4 links and scope.
- `docs/calibration.md` — evidence links and clarification that decimal resolution alone cannot enable final hardware calibration; original trial table unchanged.
- `docs/session_collection.md` — full-export preparation and calibration links.
- `docs/model_status.md` — unchanged semantics and hardware ground-truth limitation.
- `docs/testing.md` — focused commands and prospective physical gate.

New separate local public artifacts: `data/public/physionet_pmd_1_0_0_sample/` contains `experiment-i/S1/1.txt`, `SHA256SUMS.txt`, `experiment-info.docx`, `license.html`, `download_manifest.json`. New derived artifacts are the four files listed above. No database migration or existing dataset/model artifact was changed.

## Remaining decisions and stop point

The owner/team still needs to resolve the historical decimal/area/ADC evidence, obtain the Pico W, select the four-channel ADC (ADS1115 remains a recommendation), confirm electrical configuration/wiring, measure contact geometry and loads, and run per-sensor calibration/repeatability and real controlled sessions. No GPIO, purchase or wiring decision is made here. Public units/orientation/range and future independent ground-truth/class mapping also remain open.

**Phase 4 is complete. Stop here and await approval before Phase 5.**
