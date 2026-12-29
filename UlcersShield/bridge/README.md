# Ulcers Shield Local Bridge

The bridge is an actual local transport adapter. Historical record: its current routes serve the legacy Arduino ESP32 reference sketch. It
does not run ML, the RiskEngine, or calibration. It preserves
the existing JSON packets and forwards them to the existing FastAPI device
routes.

## Local startup

From the repository root, with the existing Python environment active:

```powershell
.venv311\Scripts\pip install -r bridge\requirements.txt
$env:ULCS_BACKEND_BASE_URL="http://127.0.0.1:8001/api/v1"
.venv311\Scripts\python -m uvicorn bridge.main:app --host 0.0.0.0 --port 8765
```

Start the existing backend separately:

```powershell
.venv311\Scripts\python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

The dashboard remains a separate client of the backend. Start it with the
existing dashboard command (`npm.cmd run dev`); its local ignored
`dashboard/.env.local` can point at port `8001` when port `8000` is occupied.

## Historical record: implemented legacy transport contract

| Bridge route | Existing backend route |
| --- | --- |
| `POST /esp32/telemetry` | `POST /api/v1/devices/{device_id}/telemetry` |
| `POST /esp32/heartbeat` | `POST /api/v1/devices/{device_id}/heartbeat` |

The bridge requires the expected packet type and device ID, preserves payload
contents, and returns upstream errors. A backend connection failure returns
`502`. The bridge does not provide a public authentication bypass.

For the legacy ESP32 reference, `BRIDGE_SERVER_HOST` must be the development computer's LAN IP. Controllers cannot use the computer's `localhost` address.

The planned Raspberry Pi Pico W path prefers direct local FastAPI telemetry after version 2.0 integration in Phase 3. Reusing this bridge would require an agreed compatible adapter; no Pico W route or firmware integration is implemented. Local LAN forwarding is not a cloud deployment.

Not physically verified because the Raspberry Pi Pico W is not currently available.
