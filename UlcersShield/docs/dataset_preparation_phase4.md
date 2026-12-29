# Phase 4 dataset preparation and provenance

> Current status reviewed 2026-10-18: this document preserves the Phase 4 offline preparation method. Phase 5 later repaired ML features/labels and established the current [ML policy](ml_policy_phase5.md). Its fixed seed-42 grouped policy supersedes the illustrative Phase 4 split discussion below. [Phase 6](phase6_report.md) remains pending with zero eligible hardware sessions; all 82 public-mat frames stay excluded. No preparation command was run in Phase 8.

This phase creates traceability and conservative quality screening. It creates no ML features, risk labels, temporal windows, final split, training run, accuracy result or model artifact. Existing Phase 3 APIs, collection tables and raw records remain unchanged.

## Audit of the Phase 3 session export

The full stopped-session CSV contains one `session_metadata` row plus sequence-sorted `sample` rows. It preserves device/session/source, controlled condition, start/end, nominal acquisition and telemetry rates, sensor/ADC/normalization configuration, notes, boot identity, current missing ranges, sample identity, acquisition/effective/receipt UTC times, sequence and arrival flags, P1–P4 native raw and normalized 0–1 values/status, optional environment, quality annotations, faults and original validated packet JSON. Null unavailable values stay blank.

The existing `usable_only=true` option checks the stored usability flag. It does **not** constitute an ML preparation policy: a usable packet can still have a clock/communication flag, late arrival, prior quality annotation or inconsistent acquisition timing. Use a full export as archival input because filtered exports omit excluded records.

The new offline policy `phase4.strict.v1` validates the complete original export against the existing v2 packet and session contracts. It verifies fixed session metadata on every sample; device/source/boot/ADC agreement; exactly four identifiers/zones; raw/native ADC bounds; finite normalized ranges; timestamps, sequence, environment, faults and CSV values against packet JSON. Acquisition and receipt must fall inside the stopped session. Sequence numbers must use the canonical decimal representation written by Phase 3. A malformed header, missing metadata, bad session configuration or ragged CSV refuses the preparation run. Invalid sample rows are quarantined with a reason, retaining all original columns.

Rows are excluded for any of:

- `usable=False`; nonempty quality reason or quality update time, even if subsequently marked usable. This conservative rule needs a future reviewed policy to reinstate corrected rows.
- Duplicate sequence/sample identity (both copies), out-of-order arrival, arrival gap, missing or non-increasing acquisition time.
- Sensor unavailability/fault, any system fault, booting/fault/offline device state, or a connection state other than connected.
- Invalid/incomplete packet, mismatched provenance/columns, or out-of-session timestamps.

Any recorded current missing sequence range or interior gap among exported sequences excludes the **whole session** under this initial policy. This avoids presenting a broken stream as a complete temporal dataset. Nothing is inferred before the first or after the last sequence; no placeholders or interpolated readings are created. Excluding a row can itself leave a gap in `candidates.csv`: future approved window preparation must again enforce contiguous sequences, timing and group boundaries. A `high` sensor status alone is not a fault and is retained if otherwise valid.

### Repeatable preparation

1. Append experiment notes, flag unusable samples using the [Phase 3 API/procedure](session_collection.md), and stop the session.
2. Download the **full** `/api/v1/sessions/{session_id}/export.csv`, with `usable_only` omitted/false. Keep this original immutable alongside its experiment worksheet.
3. In the project root, run:

```powershell
.venv311/Scripts/python.exe -m scripts.data.prepare_session_dataset PATH_TO_ORIGINAL.csv data/derived/NEW_SESSION_DIRECTORY
```

The output directory must be new. `candidates.csv` and `excluded.csv` preserve every original sample column and add `dataset_source`, `quality_policy`, `selected_for_ml_preparation` and `exclusion_reasons_json`. `manifest.json` preserves the original metadata row, original path/SHA-256, policy, counts and output hashes. Empty sessions produce empty candidate/exclusion files with headers and preserved metadata. No SQLite file is read or written by this tool. Original exports and database readings remain recoverable.

`dataset_source` groups records by the validated session declaration: `simulation` or `own_hardware_declared`. A quarantined malformed row can contain a contradictory original source; this is retained verbatim and explained by its exclusion reason. Candidate rows must agree with their session and packet. A hardware declaration is not physical authentication, proof of sensor operation or proof of calibration. Quality-screened candidates are **not training-ready** until ground truth, hardware validity, timing and a prospective evaluation design are reviewed. Simulation cannot be relabeled hardware by preparation.

Machine-readable record schemas: [session preparation](contracts/phase4_session_preparation.schema.json) and [public regions](contracts/phase4_public_regions.schema.json).

## Real public dataset review: PhysioNet PMD v1.0.0

Primary sources: [dataset landing page](https://physionet.org/content/pmd/1.0.0/), [original description](https://archive.physionet.org/pn6/pmd/), [experiment guide](https://physionet.org/files/pmd/1.0.0/experiment-info.docx), [official checksums](https://physionet.org/files/pmd/1.0.0/SHA256SUMS.txt), [license](https://physionet.org/content/pmd/view-license/1.0.0/). The guide's embedded Experiment 1 posture table was inspected visually; paths and posture codes are retained separately from descriptive labels.

| Property | Experiment I | Experiment II |
| --- | --- | --- |
| Participants and states | 13 participants; 17 position codes, eight standard and nine additional states | Eight participants; 29 states organized around three standard postures |
| Instrument | Vista Medical FSA SoftFlex 2048 pressure mat | Vista Medical BodiTrak BT3510 pressure mat |
| File format | Text, tab-separated; each row is a flattened 2048-cell frame, described as 32 × 64 | Flattened 27 × 64 cells; each record averages approximately 20 frames |
| Sampling | Nominal 1 Hz, approximately two minutes per position | Nominal 1 Hz before averaging; sponge and air mattress conditions |
| Documented numerical range | 0–1000 | 0–500 |

Files provide no absolute acquisition timestamps or independent session IDs. Do not invent either. Nominal duration/range are documentation claims, not guarantees about every file. Experiment II averages cannot support recovery/duration/increasing trajectories. Same-looking participant identifiers across experiments are not proof of cross-experiment identity.

Experiment I guide codes and labels are: `1 Supine`; `2 Right`; `3 Left`; `4–5 Right` (30°/60° roll); `6–7 Left` (30°/60° roll); `8–12 Supine` (additional configurations); `13 Right Fetus`; `14 Left Fetus`; `15–17 Supine` (incline configurations, 30°/45°/60°). Additional state distinctions remain in the original code and guide, even where textual posture repeats. These are **posture labels**, never renamed `LOW`, `MEDIUM`, `HIGH` or `EMERGENCY`.

The dataset uses **Open Data Commons Attribution License v1.0**. Preserve notices and the license link; attribute PhysioNet PMD and the original publication, M. Baran Pouyan et al., “A pressure map dataset for posture and subject analytics,” BHI 2017, DOI [10.1109/BHI.2017.7897206](https://doi.org/10.1109/BHI.2017.7897206). Dataset DOI: [10.13026/C2W09K](https://doi.org/10.13026/C2W09K). Follow the landing page's standard PhysioNet citation when publishing. Downloaded license text and source links are retained; `ATTRIBUTION.md` accompanies the derived sample.

### Inspected sample and reproducible four-region demonstration

Only `experiment-i/S1/1.txt` plus its checksum file, guide and license were downloaded into the separate `data/public/physionet_pmd_1_0_0_sample/` directory. The bounded downloader caps each file at 2 MB and verifies the record and guide against the published SHA-256 list. Public and new derived files are ignored by Git to avoid accidental third-party data commits; preserve attribution when copying them.

```powershell
# Choose new directory names when repeating; prior originals/derivations are never overwritten.
.venv311/Scripts/python.exe -m scripts.data.fetch_pmd_sample data/public/NEW_PMD_SAMPLE
.venv311/Scripts/python.exe -m scripts.data.derive_pmd_regions data/public/NEW_PMD_SAMPLE/experiment-i/S1/1.txt experiment-i/S1/1.txt 9b67bd23c0e07c4fba2100dff137dfe9045d18aa508f61a25ec6ef02433adf29 data/derived/NEW_PMD_REGIONS
```

Record SHA-256: `9b67bd23c0e07c4fba2100dff137dfe9045d18aa508f61a25ec6ef02433adf29`. Actual inspected shape: **82 × 2048**; finite values, minimum 0, maximum **3841**. **915 cells in 81 frames exceed the published 1000 maximum**. This discrepancy is unresolved; no clipping, rescaling or correction was applied. Do not normalize using the documented maximum or infer physical pressure units from these counts.

The demonstration explicitly assumes C-order reshaping to **32 rows × 64 columns**. Each frame is partitioned into four fixed, disjoint 16 × 32 index quadrants `Q_UL`, `Q_UR`, `Q_LL`, `Q_LR`; each output is the arithmetic mean of **all 512 cells**, including zeros. This is reproducible index arithmetic. Flattening order and anatomical orientation are not independently established by the text file, so these are not confirmed body regions or mappings to P1–P4.

Outputs in `data/derived/phase4_pmd_four_regions/` are `four_regions.csv`, schema-validated `four_regions.jsonl`, `manifest.json` and `ATTRIBUTION.md`. Every frame preserves `source=public_pressure_mat`, PMD version, participant `S1`, file identity `experiment-i/S1/1.txt`, source URL/hash, posture code `1` and label `Supine`. Independent `session_id` and acquisition timestamp remain null. Frame index and nominal elapsed time `index / 1 Hz` are explicitly distinct from measured timestamps. Means use `source_mat_units_unverified`, with layout/unit flags and per-frame range flags. **All 82 records have `selected_for_ml_preparation=false`.**

These are **values derived from a public pressure mat**, never Pico W, ADC counts, Velostat measurements or calibrated kPa. They cannot be injected into v1/v2 telemetry, the live heatmap or the current ML extractor. Wider review must resolve units, flattening/orientation, range discrepancy, equipment/mattress effects and subject leakage before approved ML use.

## Prospective evaluation design — no split assigned

Keep three separately identified sources: simulation for software verification; public mats for possible posture/transfer research after review; our own hardware for the prototype's controlled pressure task. Do not pool them as interchangeable examples or use simulation/public posture as measured risk ground truth.

- For PMD, group **all frames and posture files of a participant** before splitting or windowing. Prospective train/validation/test proportions could target about 70%/15%/15% of participants, adjusted for small group counts and class coverage. No actual IDs are chosen now. If combining experiments, resolve identity linkage first or treat them as separate cohorts with a stated external-domain evaluation.
- For future bench collection, reserve whole sessions and independently repeated protocols; strengthen grouping by day, remount, sensor build/batch or device where the generalization claim requires it. If human participants are ever authorized, all sessions for each participant belong in one partition. Adjacent frames or overlapping windows must not cross partitions.
- Record grouping rules, eligibility policy and test set lock before future training. Fit approved normalization/preprocessing on training groups only; tune on validation groups; evaluate test groups after choices are fixed. Match claims to represented instruments, loads and cohort. No final split or accuracy is created now.

## Required ground truth from our collection

Each future `normal`, `elevated`, `high`, `prolonged`, `increasing`, `recovery` bench session needs an agreed prospective protocol: known total load and measured area with uncertainties; actual P1–P4/ADC identity/configuration; baseline/remount checks; UTC load-on/off/change events, dwell durations, unload/recovery observations; repetitions, operator notes, unusable intervals and protocol adherence. A condition name alone is not verified ground truth. These are prototype pressure conditions, not diagnoses, patient outcomes or proof of ulcer prevention.

`normal/elevated/high` need measured load/contact references; `prolonged` needs a documented sustained interval; `increasing` needs independently logged successive loads; `recovery` needs timed release and observed baseline return. Establish labels independently of rule engine or AI output to avoid circular ground truth. The old three one-sensor static trials establish none of the multichannel temporal classes. No present own-hardware session collection supports these six conditions with verified measurements.

**None of the existing ML classes `LOW`, `MEDIUM`, `HIGH`, `EMERGENCY` is currently supported by a verified four-sensor hardware dataset.** A future approved mapping from bench protocols to existing classes must be justified explicitly. PMD postures provide no such mapping; old load names do not define it. `EMERGENCY` has no measured patient-outcome ground truth here; fault or overload bench scenarios need their own scoped protocol and cannot imply a medical emergency.

Within Phase 4, feature meanings, labels, training code and saved models were unchanged; Phase 4 performed no retraining. Phase 5 subsequently repaired feature/label semantics, making the historical artifact incompatible. A compatible model now requires retraining when independently reviewed real data and disjoint evaluation become eligible. Four numbers or a shared normalized 0-1 range do not establish hardware/domain compatibility. The current policy and status are linked at the start of this document.

P1–P4 sensing, actual calibration/repeatability, area/load application, Pico W sensing and wireless transmission remain **not physically verified**.
