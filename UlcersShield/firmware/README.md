# Historical record: legacy ESP32 firmware reference

Historical record. This ESP32-WROOM-32 detection-only implementation is retained as a reference for acquisition, filtering, normalized pressure, risk scoring, telemetry, diagnostics, and reconnection logic.

Legacy hardware assumptions only:

- Four Velostat pressure sensors
- Optional DHT11, disabled by default with `ULCS_ENABLE_DHT11=0`
- Wi-Fi communication

The planned school controller is Raspberry Pi Pico W. ESP32 GPIOs, ADC limits, Arduino libraries, and FreeRTOS task assumptions must not be copied into its configuration. Phase 3 prepares a separate [MicroPython collection path](pico_w/README.md), with unavailable acquisition behind an interface. Hardware and GPIO decisions remain unconfirmed.

Historical record: a successful ESP32 reference compile verifies only that legacy target.

Not physically verified because the Raspberry Pi Pico W is not currently available.

## Current documentation

[Hardware status](../docs/hardware_status.md) and [school compliance](../docs/school_capstone_compliance.md) separate legacy reference compilation from approved hardware operation. Pico W application bytecode checks do not verify a board. The active project is detection-only; no pumping or automatic adaptation is claimed. Phase 8 modifies documentation only.
