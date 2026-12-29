# Velostat Calibration

## Source Data

The project preserves the physical experiment exactly as supplied:

| Condition | Mass (kg) | Reference pressure (kPa) | Trial ADC values | Supplied mean ADC |
| --- | ---: | ---: | --- | ---: |
| Light load | 0.1 | 0.4 | 908, 943, 938 | 929.7 |
| Medium load | 0.2 | 0.8 | 1059, 1094, 1089 | 1080.7 |
| High load | 0.3 | 0.12 | 1709, 1744, 1739 | 1730.7 |

Each condition has `number_of_trials=3`. The calculated trial means round to
929.7, 1080.7, and 1730.7 respectively, matching the supplied values.

## Validation Status

Phase 4 located the original poster: its Table X caption states **25 cm² for one handmade sensor** and gives 1.2 kPa at 0.3 kg, while its table gives 0.12. The preserved JSON above is unchanged. See the [source audit and independent unit calculations](calibration_audit_phase4.md) and [prospective P1–P4 procedure](calibration_procedure_p1_p4.md). The stated area is a documented assumption, not a physically verified measurement in this phase.

The ADC means are strictly increasing, but the reference pressures are not:
the high-load ADC increases to 1730.7 while the stated pressure decreases to
`0.12 kPa`. The project therefore reports:

- physical kPa calibration: **unverified/invalid for fitting**
- runtime pressure unit: **normalized**
- runtime calibrated flag: **false**
- dataset scope: **shared/reference experimental calibration**, not sensor-specific

The original `0.12 kPa` value is not corrected or interpreted as `1.2 kPa`.
It must be confirmed by the project owner before a physical conversion is
enabled.

## Runtime Behavior

The firmware and backend continue using the existing normalized `0..1` pressure
domain. Risk thresholds remain normalized (`0.65`, `0.80`, and `0.90`). The
dashboard displays only the four normalized physical sensor readings and never
uses unverified kPa values. Experimental calibration remains marked unverified.

## Future Validated Mapping

The existing calibration service has a piecewise-linear fitting capability,
but rejects these historical points while validation fails. Resolving the
high-load reference alone would not authorize live conversion: the actual final
sensor, ADC and contact setup require per-sensor calibration and independent
checks under the linked procedure. No arbitrary gain, offset, slope or intercept
is used, and no mapping is enabled by Phase 4.

This is an unverified shared/reference experiment, not a per-sensor mapping for P1-P4. Separate experiments are required before a physical unit conversion can be enabled. The planned Pico W ADC solution also needs its own normalization review; existing raw counts must not be treated as equivalent across converters.

## Phase 8 presentation summary (2026-10-18)

The recorded table and calibration JSON above are unchanged. The poster documents 25 cm2 as an assumption, not an independently verified area: 25 cm2 = 0.0025 m2. With g=9.81, F=mg and P=F/A/1000 give 0.3924, 0.7848 and 1.1772 kPa at 0.1, 0.2 and 0.3 kg. These are calculated references, not physical verification. The high-load 0.12/1.2 conflict and exact sensor/ADC identity remain unresolved. No result calibrates all four sensors or a future Pico W/ADC path; runtime stays normalized 0-1.

The Phase 4 protocol proposes 5% range/mean repeatability; Phase 7 targets 10% sample-SD/mean CV. They are distinct untested measures. Agree the acceptance metric before physical tests. See [calibration audit](calibration_audit_phase4.md), [P1-P4 protocol](calibration_procedure_p1_p4.md), [results](results.md) and [poster corrections](exhibition/poster_changes.md). No calibration record, coefficient or measurement was changed by Phase 8.
