# Historical record: legacy Arduino ESP32 transport reference

Historical record. This folder retains the detection-only ESP32 Arduino sketch and its real local bridge transport. Useful sensing, filtering, normalized-pressure, and reconnect logic can guide Phase 3. The planned controller is Raspberry Pi Pico W; this sketch is not its final firmware.

## Legacy hardware and libraries

- Board: **ESP32 Dev Module**, matching the ESP32-WROOM-32 (`esp32dev` in the
  existing PlatformIO project)
- Four handmade Velostat sensors
- Optional DHT11
- Arduino Library Manager: `ArduinoJson` by Benoit Blanchon
- If `ULCS_ENABLE_DHT11` is set to `1`: `DHT sensor library` by Adafruit and
  its `Adafruit Unified Sensor` dependency

No kPa conversion is performed. Pressure remains the existing experimental
normalized `0..1` signal, and calibration is explicitly unverified. The
recorded experimental readings, including the existing high-load `0.12 kPa`
entry, are preserved as documentation only and are not treated as clinical
pressure calibration.

## Legacy configuration

Open `UlcersShield_ESP32/config.h` and set:

- `WIFI_SSID` and `WIFI_PASSWORD`
- `BRIDGE_SERVER_HOST` to the computer's LAN address, never `localhost`
- `BRIDGE_SERVER_PORT` (default `8765`)
- `DEVICE_ID`
- `ULCS_ENABLE_DHT11` if the optional sensor is installed

The bridge must be running on the same LAN and must be configured to forward
to the backend API. See `bridge/README.md`.

## Legacy Arduino IDE build

1. Install the Espressif ESP32 board package.
2. Open `UlcersShield_ESP32/UlcersShield_ESP32.ino`.
3. Select **ESP32 Dev Module** and the correct serial port.
4. Compile and upload only after checking the wiring and local configuration.
5. Open Serial Monitor at `115200` baud.

The serial output reports Wi-Fi, telemetry, heartbeat, and sensor status.

## Historical record: ESP32 pin map only

| Function | GPIO |
| --- | ---: |
| P1 / P2 / P3 / P4 | 34 / 35 / 32 / 33 |
| Optional DHT11 | 25 |

These pin numbers are retained solely for the legacy ESP32 reference. No Pico W GPIO or ADC-channel assignments are specified.

Not physically verified because the Raspberry Pi Pico W is not currently available.
