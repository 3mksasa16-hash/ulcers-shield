# Pico 2 W on-device edge AI

The `edge_model.py` and `edge_features.py` modules run the Groningen random forest and its causal pressure feature builder in MicroPython. They use only MicroPython built-ins (`array`, `math`, `struct`, and `binascii`/`ubinascii`). The generated forest stores flat node and probability tables; no NumPy, SciPy, or scikit-learn code is deployed to the board.

## Model and feature export

Run the compact model search with the repository's Python environment:

```powershell
.venv311/Scripts/python.exe scripts/export_pico_edge_model.py
.venv311/Scripts/python.exe scripts/screen_pico_edge_holdout.py
.venv311/Scripts/python.exe -m pytest tests/test_pico2w_edge_ai.py -q
```

The search uses five-fold `GroupKFold` on the five training participants. The fixed held-out participants, `SB_C175D80` and `SB_C477R62`, are never used to fit trees or thresholds. The requested 80% compact-size screen uses their accuracy to choose among model sizes, so that selected score is selection-biased and is not a new independent estimate. `edge_features.py` expects normalized P1..P4 readings using the final training-only 99th-percentile ceiling. Its ring buffer retains 300 samples at 1 Hz and emits all 73 causal features in the benchmark's feature order. Temperature and humidity are not model inputs because they were missing in the Groningen training data; optional DHT11 readings are still sent in telemetry.

`docs/groningen_results/pico_edge_metrics.json` contains the selected CV model, split, export size and RAM estimate, and final held-out parity/accuracy after the parity test. `pico_edge_reference.joblib` is a host-only parity artifact and must not be copied to the Pico.

## Hardware configuration

Copy `config.example.py` to `config_local.py` on the Pico and edit `WIFI_SSID`, `WIFI_PASS`, `SERVER_HOST` (the laptop's LAN IPv4 address), `SERVER_PORT`, and `SESSION_ID`. The default bench mode uses `RAW_BASELINE = 10.0` and `RAW_MAX = 1400.0`; adjust those to measured sensor readings for your setup. Keep the backend and Pico on the same private LAN. GPIO is 3.3 V only; GP26 and I2C pins must never receive 5 V. Have a knowledgeable adult check the low-voltage sensor/ADC wiring before powering the board. Use a suitable driver for an active buzzer if its current is above the Pico GPIO rating.

`USE_ADS1115 = True` selects ADS1115 address `0x48` on I2C0 (SDA GP4, SCL GP5), AIN0..AIN3 for P1..P4. Set four native ADS1115 endpoint codes in `ADS1115_RAW_BASELINE` and `ADS1115_RAW_MAX`. `USE_ADS1115 = False` selects RP2040 ADC0 on GP26 for one-sensor bench checks and averages eight `read_u16() >> 4` samples. That one reading is mirrored in the four schema positions, so it does **not** represent four independent pressure measurements. The requested 10/1400 defaults are initial bench values; check normalization against measured sensor output before interpreting it as trained-model-equivalent input.

DHT11 uses GP15 and is sampled no more than once per 2 seconds, retaining its last valid value on a transient read error. The local alert LED and active-buzzer signal use GP16 and GP17. Each cycle times pressure plus DHT11 reads, computes the 73 causal features and prediction, then immediately updates local alerts before Wi-Fi or HTTP work. HIGH/EMERGENCY local alerts continue when Wi-Fi is down. The bounded sender retries one pending packet. Thonny prints per-cycle `sensor_ms`, `ai_ms`, `hw_edge_ms`, `wifi_api_ms`, and `total_hw_to_sw_ms`, plus Mean/p95/Max summaries every 50 cycles; software-response timings remain `n/a` until FastAPI acknowledges the packet.

The HTTP route is `POST /api/v1/devices/{DEVICE_ID}/telemetry?session_id={SESSION_ID}`. It receives the strict v2 hardware collection contract: P1..P4 ordered physical pressure entries, ADC metadata, hardware source/system status, optional temperature/humidity, and optional on-device AI class/confidence/probabilities. FastAPI returns HTTP 200 for accepted samples (or a duplicate-sequence 409 that the sender treats as accepted); schema or session mismatches return 422 and are reported as blocked rather than retried as new samples.

## Backend and dashboard run instructions

The backend's startup hook calls `create_all`. For a no-disk live bench run, use an in-memory SQLite database; telemetry and session records will last only until the server stops. This avoids opening any project database file. From the repository root:

```powershell
$env:ULCS_DATABASE_URL = "sqlite:///:memory:"
.\.venv311\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

If a later experiment needs saved collection data, configure a new, unused database path outside the existing database files and verify that path before starting FastAPI.

Create a hardware collection session with `POST http://127.0.0.1:8000/api/v1/sessions`. Use condition `normal`, source `hardware`, sampling rate `{ "acquisition_hz": 1.0, "telemetry_hz": 1.0 }`, and the canonical P1/P2/P3/P4 sensor list. For `USE_ADS1115 = False`, declare ADC `{ "model": "RP2040", "resolutionBits": 12, "encoding": "unsigned", "rawMin": 0, "rawMax": 4095 }`. For ADS1115, declare `{ "model": "ADS1115", "resolutionBits": 16, "encoding": "twos_complement", "rawMin": -32768, "rawMax": 32767 }`. Include a normalization ID/description that records the measured calibration and explicitly says whether the single-sensor mode mirrors one reading. Copy the returned `session_id` into `config_local.py`.

Set `SERVER_HOST` to the backend computer's LAN IPv4 address (the example is `192.168.137.1`) and `SERVER_PORT = 8000`. Do not use `localhost` on the Pico. Start the dashboard with `cd dashboard; npm.cmd run dev -- --host 0.0.0.0`; choose `pico2w-01` or your configured device ID from its device selector. Keep the API on a trusted LAN; do not expose this development server to the public internet.

## Pico root upload list

Upload these source files into the Pico filesystem root (`:/`): `main.py`, `acquisition.py`, `latency.py`, `edge_features.py`, `edge_model.py`, `telemetry.py`, and `transport.py`. Copy `config.example.py` to `config_local.py`, edit it privately, and upload that renamed file too. Do not upload host-only `pico_edge_reference.joblib` or install CPython ML packages on the board.

## Build and host checks

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test/build_pico_w.ps1
.venv311/Scripts/python.exe -m pytest tests/backend tests/firmware -q
```

The build runs `mpy-cross` for the application modules. It checks MicroPython syntax, but it is not a board run, an RP2350 firmware/UF2 build, or a hardware timing measurement. Host parity testing checks the exported feature vector and tree predictions against scikit-learn on the two unseen Groningen participants.

The Pico 2 W, ADS1115, mat wiring, analog calibration, and alert response have not been physically verified. Use the board-specific MicroPython firmware and confirm the configured calibration/pins on the actual hardware before deployment.
