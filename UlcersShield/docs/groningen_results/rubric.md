# Groningen external dataset and labeling rubric

## Source and limits

Ong, L. & Wilhelm, E. (2025), *Sitting Behaviors from Healthy Population Dataset: Raw data of sitting postures from pressure mats and bioradar*, DataverseNL, [DOI 10.34894/ubdhlz](https://doi.org/10.34894/ubdhlz). The source has 16 by 16 pressure mats and video-coded posture annotations. It contains no pressure-injury or clinical-emergency labels. These four classes are posture/load proxy labels, not clinical risk.

## Resampling and causal features

Each recording is resampled before hold durations and features are computed. Frames are grouped into exact integer-second bins. Within each bin, the 16 by 16 pressure readings are averaged cell by cell and the posture label is the modal carried-forward annotation state. Bins without annotation coverage are excluded. This creates a 1 Hz series, so 300 samples represent 300 seconds. Free-text comments are excluded.

The four physical quadrant inputs are P1 through P4. Each is the 90th-percentile pressure reading in one 8 by 8 mat quadrant: P1 rows 0:8/columns 0:8, P2 rows 0:8/columns 8:16, P3 rows 8:16/columns 0:8, and P4 rows 8:16/columns 8:16. The 73 causal features use only these four quadrant summaries and their causal history. No virtual grid or generated/intermediate pressure values are used. Pressure asymmetry is `(max(P1..P4)-min(P1..P4))/max(mean(P1..P4), 1e-9)`; concentration is `max(P1..P4)/max(sum(P1..P4), 1e-9)`. The global 99th-percentile normalization ceiling and median/75th-percentile pressure thresholds are fit only on training participants, and refit inside each CV fold using that fold's training subjects.

The feature schema is `features.v3.1.edge-immobility`: all 30 `features.v3.causal-session-time` features plus quadrant shares, instantaneous asymmetry/concentration, rolling means and standard deviations of asymmetry, concentration, and center-of-pressure x/y over 30, 60, 120, and 300 seconds, and pressure-only immobility features. `stillness_duration_seconds` counts consecutive seconds where the maximum absolute change in quadrant share is under 0.03 and center-of-pressure movement is under 0.05, capped at 300. `rolling_motion_30s`, `rolling_motion_120s`, and `rolling_motion_300s` are rolling mean L1 share changes. `sustained_localized_load_seconds` counts consecutive seconds meeting the train-median asymmetry OR concentration criterion, capped at 300. These causal features use only P1 through P4 and never posture labels. Temperature and humidity are unavailable in the Groningen training data.

## Biomechanical posture/load rubric

Neutral means sagittal `s` (straight), frontal `c` (centered), transverse `s` (straight), leg-cross `n` (no crossing), leg `s`, and left leg blank or `s`. A continuous non-neutral localized hold requires the same annotated non-neutral posture and localized pressure in consecutive 1 Hz seconds. Duration resets when posture changes, localized pressure stops, annotation coverage is missing, or a time gap occurs. Localized pressure means asymmetry at or above the training median OR concentration at or above the training median. Balanced pressure means both metrics are below their training medians.

- **LOW:** neutral posture; or balanced pressure; or non-neutral posture with localized loading for less than 45 continuous seconds.
- **MEDIUM:** non-neutral posture with localized loading for 45?119 continuous seconds.
- **HIGH:** non-neutral posture with localized loading for at least 120 continuous seconds, unless EMERGENCY criteria are met.
- **EMERGENCY:** non-neutral posture with localized loading for at least 210 continuous seconds and BOTH asymmetry and concentration at or above their training-only 75th percentiles.

All duration thresholds are observable within the trailing 300-second causal window. Pressure comparisons use relative training distributions, not RiskEngine thresholds. These rules create proxy targets and do not establish clinical risk.

## Evaluation

The untouched test participants are SB_C175D80 and SB_C477R62. The other five participants are used for five-fold GroupKFold, with fold-local normalization and pressure thresholds. Class-balanced Random Forest, Extra Trees, HistGradientBoosting, and Logistic Regression candidates are ranked by mean grouped macro-F1, with mean accuracy breaking ties. The selected model is evaluated once on the two fixed test participants.
