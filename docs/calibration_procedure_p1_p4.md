# P1–P4 calibration and repeatability procedure

This is a prospective bench protocol. No physical test has been performed or passed in Phase 4. Use it only after the Pico W, four physical sensors and agreed four-channel acquisition hardware are obtained. It does not select ADS1115, assign GPIOs, enable kPa output or change normalization constants.

## Record the setup before testing

Give each physical Velostat assembly a stable construction/serial identifier and record its P1–P4 location, active dimensions, layer stack, electrode geometry, batch and build date. Record board ID, actual ADC/module model and serial, channel mapping, native encoding/range, reference/gain, conversion rate, divider resistances, supplies, filter version/settings and firmware version. Record the actual sensor and packet sampling rates and acquisition skew; nominal targets are not measured rates.

Use a flat rigid support and a defined loading platen/footprint. Measure the actual contacting length/width or diameter, not just the outside of the sensor or weight. For a rectangle, `A=L×W`; for a circular platen, `A=πd²/4`. Record dimensions, instrument resolution/accuracy, multiple independent measurements, units, and an uncertainty estimate. Confirm that the platen is fully supported by the active area and is not bridging a frame or several sensors. Photographs and fixture IDs should identify orientation and placement. If contact changes or load is nonuniform, average `mg/A` is a model assumption, not measured local tissue pressure.

For each independently tested sensor, measure/weigh the total applied mass, including platen/carrier mass unless it is accounted for by a documented tare. Record load IDs, balance calibration/accuracy, displayed mass and uncertainty. The old 0.1/0.2/0.3 kg levels may be repeated as historical comparison loads if the fixture's operating range permits; do not assume they span the final use range. Agree additional known loads and loading/unloading steps before the run. Do not load a person for this calibration.

## Acquisition and repeated applications

1. Warm up the agreed electronics and sensor under a documented stabilization period. Record temperature/humidity when available; never substitute synthetic values. Record no-load raw counts for at least 30 seconds and assess noise, rail/saturation and drift.
2. Perform five conditioning load/unload cycles at a predeclared moderate bench load. Retain and flag these separately; do not include them in calibration fitting. This count is a proposed protocol choice, not a validated Velostat requirement.
3. For each load and each of P1–P4, perform at least five independent applications. Fully unload and check baseline before every application; reapply at the same documented contact area/position. Adjacent ADC frames are not five independent trials.
4. Use a predeclared settling period (proposed starting point 10 seconds), then retain a fixed plateau interval (proposed starting point 20 seconds). Record complete traces through application, hold and release. Adjust the protocol only between documented runs if settling is insufficient; do not retrospectively select the quietest frames.
5. Repeat the series in ascending and descending load order to expose hysteresis. Repeat at a second bench session/day after remounting to distinguish within-session repeatability from between-session reproducibility. Record all modifications rather than combining incomparable configurations.
6. Check no-load baseline after every release and at the end. Record baseline mean, sample SD, drift and recovery time. Near zero, use absolute count/noise/drift limits selected after the actual ADC is known; a relative percentage of zero is undefined.
7. Store original native counts, synchronized UTC acquisition timestamps or explicit receipt provenance, sequence, session/device/boot ID, sensor serial/location, actual load/area, load/release/plateau times, acquisition settings, optional environment and notes. Preserve available normalized 0-1 values with their method ID, but never use them to invent calibrated kPa. Record fault/unusable status and why, retaining original traces.

Phase 3 condition labels are collection annotations. Put calibration-specific load/application/platen metadata in notes and a linked bench worksheet; do not rename an ML class or pretend the current session schema has dedicated calibrated-pressure fields. A future schema extension needs separate review.

## Pressure and uncertainty calculation

For each documented application: `A_m²=A_cm²×10^-4`; `F_N=m_total,kg×g_m/s²`; `P_Pa=F/A`; `P_kPa=P_Pa/1000`. State the gravity convention (e.g. 9.81 m/s²) explicitly. Calculated pressure is a reference from load/contact assumptions, not direct proof of uniform pressure on the Velostat.

For independent standard uncertainties, a first-order propagation is:

`u(P)/P = sqrt[(u(m)/m)² + (u(g)/g)² + (u(A)/A)²]` for positive loads.

For a rectangle with independent dimensions: `u(A)/A = sqrt[(u(L)/L)²+(u(W)/W)²]`. An instrument half-width tolerance treated as rectangular gives standard uncertainty `a/sqrt(3)`; state that distribution assumption. Report platen/contact uniformity, alignment, support compliance, hysteresis and drift separately rather than hiding them inside optimistic numerical precision. Expanded uncertainty `U≈2u` is only a stated coverage convention under its assumptions. Keep raw ADC repeatability distinct from uncertainty in the mass/area reference.

## Repeatability target and calculation

For one sensor/load/configuration, let `x_i` be the mean native raw response in application i's predefined plateau **minus that application's preceding unloaded baseline mean**. Orient the sign consistently with the documented divider response; do not take absolute values that hide a reversed/inconsistent response. Record polarity if higher load reduces native counts. Let `x̄` be the mean response across independent applications.

Proposed engineering target: **range of independent baseline-adjusted plateau means ≤5% of |x̄|**, after the response polarity is consistently oriented positive:

`R% = 100 × [max(x_i) − min(x_i)] / |x̄|`.

Also report `s=sqrt[Σ(x_i−x̄)²/(n−1)]` and `CV%=100s/|x̄|`. The 5% range target is a proposal to agree before testing, not clinical accuracy, a source-derived standard or a passed test. Reject percentage interpretation near the baseline/noise floor; report absolute counts and signal/noise instead. For repeated sessions, report session offsets separately. If saturation or drift occurs, investigate and retain the failed run; do not replace readings.

The isolated `calibration_audit.py` functions test unit arithmetic, uncertainty and repeatability calculations. They do not fit a calibration or decide whether the apparatus passes. The old three raw trial values lack baseline/application trace metadata, so they cannot establish compliance with this baseline-adjusted protocol.

## Review before any live conversion

Review each sensor's curve, residuals, uncertainty, monotonicity, hysteresis, saturation and repeatability across the confirmed range. Preserve measured points and independent check loads, even if a fit is unsatisfactory. A documented final sensor/ADC mapping, versioned metadata and held-out check measurements are prerequisites for any later live kPa proposal. No such mapping is enabled in Phase 4. Runtime pressure stays normalized 0-1.

All P1–P4 calibration and repeatability tests remain **not physically verified**.
