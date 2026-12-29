# config

`device_config.json` describes the planned Raspberry Pi Pico W and a four-channel ADC solution awaiting team confirmation. GPIO assignments are unset. These settings are design metadata, not proof of a working controller.

`network.json` distinguishes computer localhost URLs, the proposed controller LAN path, and the real legacy bridge. `thresholds.json` retains normalized prototype thresholds. `calibration_data.json` retains the experimental reference exactly; no Pico W normalization or live kPa calibration is added.

See `docs/decisions/adc_four_sensor_pico_w.md`, `docs/telemetry_contract_pico_w.md` and `docs/session_collection.md`. Phase 3 implements v2 session collection and prepares the Pico W MicroPython LAN path; hardware acquisition remains unavailable.

