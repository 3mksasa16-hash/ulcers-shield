# Calibration evidence audit

## Evidence and scope

The old poster is `C:/Users/moham/Desktop/LOs/Ulcers Shield Poster English.pdf`, page 1, the Table X caption beneath the calibration table in the lower middle. Its SHA-256 is `4f5d3b0db17a367fdaee3330b4c6f4da6d394fffd6fd5e24c825a0eb24ddf2ca`. The complete poster and table/caption were visually inspected. The caption explicitly states an effective contact area of **25 cm² for one handmade pressure sensor**. This is the source of the stated area, not a new area measurement.

The poster table records the high-load reference as `0,12` kPa, while its caption lists approximately `1.2` kPa. `config/calibration_data.json`, legacy `arduino/UlcersShield_ESP32/calibration.h`, and the earlier owner-provided attachment `C:/Users/moham/.codex/attachments/ccacdd62-304e-4fb7-885d-19d12a8fc1f4/pasted-text.txt` preserve `0.12`. Both references remain documented; no recorded value is replaced.

| Mass kg | Recorded ADC trials | Recorded mean | Recomputed mean before rounding | Recorded reference kPa |
| ---: | --- | ---: | ---: | --- |
| 0.1 | 908, 943, 938 | 929.7 | 929.666666… | 0.4 |
| 0.2 | 1059, 1094, 1089 | 1080.7 | 1080.666666… | 0.8 |
| 0.3 | 1709, 1744, 1739 | 1730.7 | 1730.666666… | 0.12 in table/JSON; 1.2 in caption |

All three trial means round to the recorded one-decimal means. This arithmetic agreement does not verify the applied pressure, contact geometry or ADC configuration.

## Independent force and pressure calculations

Use the documented area **as an assumption**, and explicitly assume `g = 9.81 m/s²`. The poster states `P = F/A = mg/A`; it does not document a measured local gravity value. These calculations are offline references, not an enabled live calibration.

`1 cm = 0.01 m`, so `1 cm² = (0.01)² m² = 0.0001 m²`.

`A = 25 cm² × 0.0001 = 0.0025 m²`.

`F = m × g` gives newtons; `P = F/A` gives `N/m² = Pa`; divide pascals by `1000` to obtain kilopascals.

| Mass kg | F = mg N | P = F/0.0025 Pa | P kPa | Rounded to one decimal kPa |
| ---: | ---: | ---: | ---: | ---: |
| 0.1 | 0.981 | 392.4 | 0.3924 | 0.4 |
| 0.2 | 1.962 | 784.8 | 0.7848 | 0.8 |
| 0.3 | 2.943 | 1177.2 | 1.1772 | 1.2 |

The caption's 0.4/0.8/1.2 values agree with this rounding. Using the rougher `g=10` gives exactly 0.4/0.8/1.2 for 25 cm². Neither calculation proves which gravity convention, mass accuracy or contact geometry was used in the experiment.

For the same 0.3 kg, `0.12 kPa = 120 Pa` would imply `A = 2.943/120 = 0.024525 m² = 245.25 cm²`, about ten times the stated area. Using 250 cm² gives 0.11772 kPa, which rounds to 0.12. The two written entries differ by a factor of ten; a decimal transcription error or different area could explain the discrepancy, but neither is established by the surviving records. Owner/lab-notebook confirmation is still needed.

The existing reference pressures decrease at the highest ADC response, so the stored points remain invalid for fitting. Even confirmation of 1.2 would only resolve one conflict; it would not establish a valid mapping for four sensors or another converter. The runtime calibration module and its rejection behavior are unchanged.

## Sensor and converter identity

The caption describes **one** handmade sensor; it supplies no serial number, construction/batch identifier or P1/P2/P3/P4 assignment. A nearby generic testing-plan sentence says each sensor was tested, but the one three-row table does not identify separate sensor results. It cannot establish four per-sensor calibrations.

The caption says “ESP32/ADS module”; the table heading is “Mean ADS”. Elsewhere the poster describes ESP32 analog inputs, and the retained Arduino reference uses 12-bit analog reads. These are historical ESP32-era records, but they do not resolve whether these exact trials used the onboard ADC or an unspecified external ADS converter, nor its model, gain, reference, attenuation, channel or normalization. Values below 4095 are compatible with a 12-bit path; that range alone is not proof of the converter used. No evidence establishes ADS1115 as the old ADC.

No timestamps, baseline readings, load/area uncertainties, divider resistance, acquisition settings, settling intervals, repeated unloading procedure or raw log links establish the original experiment's repeatability. Poster claims that a curve was used across experiments are historical assertions, not verified calibration evidence for the current implementation. Its model-accuracy and actuation claims are not adopted by this audit.

## Evidence status and next steps

- **Recorded historical observations:** the nine ADC values and three supplied means, preserved exactly.
- **Documented assumption:** 25 cm² in the poster caption; not independently measured in Phase 4.
- **Calculated from that assumption:** 0.3924/0.7848/1.1772 kPa using g=9.81; not experimentally verified pressure.
- **Unresolved:** 0.12 versus 1.2, effective area measurement, exact sensor/ADC identity and acquisition trace.
- **Current operation:** pressure remains normalized 0-1; no live kPa output or coefficients were added.

Use the [P1–P4 calibration and repeatability procedure](calibration_procedure_p1_p4.md) after the actual Pico W and agreed four-channel ADC are obtained. ADS1115 remains a recommendation. Final geometry, converter, driver, wiring and normalization are not selected by this audit.

Contact area, final P1–P4 calibration, repeatability, Pico W sensing and wireless transmission are **not physically verified**.
