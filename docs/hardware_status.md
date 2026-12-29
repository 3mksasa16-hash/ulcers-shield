# Hardware: implemented source and verification limits

Status updated 2026-11-23. No physical board/sensor test is recorded for the Pico 2 W path.

| Component | Implemented/prepared evidence | Current status / next evidence |
| --- | --- | --- |
| Pico 2 W / RP2350 | [MicroPython source](../firmware/pico_w/README.md) | Model, feature, acquisition, alert and telemetry code are host-tested; physical sensing and wireless remain unverified |
| Four Velostat locations | P1 upper-left, P2 upper-right, P3 lower-left, P4 lower-right in the [contract](telemetry_contract_pico_w.md) | Four physical sensor identities, construction, mounting and per-sensor calibration pending |
| Four-channel acquisition | ADS1115 I2C driver and four channel/calibration inputs are implemented | ADS1115 is not confirmed or wired; I2C and alert pins and per-channel raw calibration endpoints remain unset |
| Optional DHT11 | Optional environment fields | Physical temperature/humidity performance not tested |
| Wi-Fi/HTTP | Bounded socket/retry logic and host fixtures | Host serialization is not a radio test; board-to-backend transfer not physically verified |

The RP2350 path uses an ADS1115 interface for four readings because the controller's onboard ADC does not expose four independent sensor inputs. Supporting ADS1115 in software does not prove purchase or wiring. Native signed ADS1115 counts differ from legacy v1 unsigned 12-bit codes; never relabel counts to fit transport. Groningen normalization is a dataset transform, not yet a physical Velostat calibration. The local configuration must specify distinct per-channel zero and ceiling endpoints before inference starts.

## Firmware check versus board operation

The host toolchain uses MicroPython 1.29.0 `mpy-cross`. The build compiles six modules, including `edge_features.py` and generated `edge_model.py`. Parity tests compare the pure-MicroPython-source model against scikit-learn on the two held-out participants. This is **software-tested**, not a UF2 build, board flash, ADC measurement or Wi-Fi run.

The hardware entry point requires local I2C, ADS1115 calibration and alert-pin settings; it does not invent readings if acquisition fails. A sender's `hardware` source is a declaration, not physical verification. V2 latest telemetry can display the on-device class/probabilities independently of the deterministic RiskEngine.

Legacy ESP32/Arduino/PlatformIO and bridge files remain historical references. They do not satisfy the current school's no-Arduino-board constraint or prove an approved physical controller. Confirm the actual exhibition controller and school interpretation. No pumping hardware is included. See [calibration](calibration.md), [compliance](school_capstone_compliance.md) and [results](results.md).
