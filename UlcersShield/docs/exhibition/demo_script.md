# Short demonstration - labelled simulation only

Preparation draft, 2026-10-18. Suggested 3-5 minute rehearsal, not a school timing requirement. These instructions were **not executed in Phase 8**. They demonstrate software, not Pico W, Wi-Fi, cloud, medical benefit or measured physical latency. [Results](../results.md) and [claims](claims.md) remain visible.

## Preflight for a future rehearsal

Use the original project source with **a new temporary database**, never the preserved working DB or incident backups. Start from `C:/Users/moham/Desktop/UlcersShield`. Dedicated ports 8768/5178 must be free; if a command cannot bind, stop and identify the conflict rather than connecting to an unknown server. Check that the backend prints successful startup for this explicit configuration.

Backend shell (future use only; the setup script migrates only the new scratch file and refuses an existing file):

```powershell
$demoRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('ulcs-exhibition-sim-' + [guid]::NewGuid().ToString())
$demoDb = Join-Path $demoRoot 'demo.db'
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup/setup_collection_db.ps1 -DatabasePath $demoDb
if ($LASTEXITCODE -ne 0) { throw 'Stop: isolated database setup failed' }
$env:ULCS_DATABASE_URL = 'sqlite:///' + $demoDb.Replace('\', '/')
$env:ULCS_ENV = 'development'
$env:ULCS_SEED_ADMIN = 'false'
$env:ULCS_SIMULATION_ENABLED = 'true'
$env:ULCS_CORS_ORIGINS = '["http://127.0.0.1:5178"]'
# Set ULCS_JWT_SECRET privately if required; no secret belongs in the handout.
.venv311/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8768
```

Dashboard shell, also from the project root:

```powershell
Set-Location dashboard
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8768/api/v1'
$env:VITE_DEVICE_ID = 'SIM-EXHIBITION-DEMO'
$env:VITE_POLL_INTERVAL_MS = '1000'
$env:VITE_STALE_AFTER_MS = '15000'
$env:VITE_OFFLINE_AFTER_MS = '60000'
npm.cmd run dev -- --host 127.0.0.1 --port 5178 --strictPort
```

Open `http://127.0.0.1:5178`. An offline/empty display before the first packet is expected. No physical collection session exists; v1 session details must say none. Root `.env` is not assumed to load. The setup script temporarily changes its own environment, so the explicit backend URL assignment above is necessary.

## Repeatable software inputs

In a third shell define this optional helper. **All four values and raw counts are generated software fixtures**, with explicit simulation mode. It sends detection-only v1 packets solely to the new demo server. It creates no hardware session, training dataset or measurement claim. Initial normal status is a packet field; RiskEngine determines the displayed condition separately.

```powershell
$demoApi = 'http://127.0.0.1:8768/api/v1'
$script:demoSequence = 0
function Send-SimulationPressure([double]$value) {
    if ($value -lt 0 -or $value -gt 1) { throw 'Use a normalized simulation value in 0-1' }
    $zones = @('upper_left', 'upper_right', 'lower_left', 'lower_right')
    $sensors = for ($index = 0; $index -lt 4; $index++) {
        @{ sensorId=('P' + ($index + 1)); zone=$zones[$index]; raw=[int]($value * 4095);
           normalized=$value; status='normal'; isInterpolated=$false }
    }
    $packet = @{ schemaVersion='1.0'; packetType='telemetry'; deviceId='SIM-EXHIBITION-DEMO';
        timestamp=[DateTime]::UtcNow.ToString('o'); sequenceNumber=$script:demoSequence;
        pressureSensors=@($sensors); system=@{mode='SIMULATION'; deviceState='monitoring'; faults=@()} }
    Invoke-RestMethod -Method Post -Uri ($demoApi + '/devices/SIM-EXHIBITION-DEMO/telemetry') -ContentType 'application/json' -Body ($packet | ConvertTo-Json -Depth 8)
    $script:demoSequence++
}
```

## Presenter's sequence

| Step | Action | Say/show |
| --- | --- | --- |
| 1 | `Send-SimulationPressure 0.40` | "SIMULATION: no sensor is being read." Show source badge, four PHYSICAL locations with synthetic normalized values, deterministic LOW and unavailable AI. This is not a patient result. |
| 2 | Select 3x3, 5x5, 7x7, 10x10, 15x15 | "Same four inputs, more display estimates." Point to INTERPOLATED ESTIMATES and unchanged physical count. The example is uniform; optional dashboard simulation controls provide nonuniform patterns, on their separately named SIM device. |
| 3 | `Send-SimulationPressure 0.84` | Show HIGH deterministic state/pressure alert. Enable sound only if the presenter/user wants it; explain the mute control. Do not label sound audibility physically verified from host tests. |
| 4 | `Send-SimulationPressure 0.96` within 300 seconds | Show EMERGENCY banner and pressure alert escalation during cooldown. AI remains unavailable; no confidence appears. |
| 5 | Optional `Send-SimulationPressure 0.40` | Show current deterministic recovery to LOW. A previously active EMERGENCY alert can remain until reviewed/acknowledged; it is not automatically erased by recovery. |
| 6 | Send no more packets while leaving API running | After 15 seconds show STALE/last known; after 60 seconds OFFLINE. Simulation timestamps are software clock values, not synchronized physical acquisition evidence. |
| 7 | Stop only this demo backend using Ctrl+C in its own shell | The next failed monitoring request marks offline (request timeout/poll scheduling may add delay). "This is an endpoint-failure demonstration, not a tested radio dropout." Retained risk must not look live. |

The simulation controls use `SIM-ESP32-001`, an opaque historical identity, and switch the monitored device. They are synthetic v1 data even if the name contains ESP32. Scenario names are independent protocol intentions; their RiskEngine states need not equal ML target names. Do not use the `communication_failure` scenario as proof that packets actually stopped: it injects a fault while still submitting requests.

End by showing [the honest results table](../results.md): p95 58.16 ms, failed first request 2,429.48 ms, physical/cloud targets not tested, zero eligible hardware sessions. [Database recovery](../phase7_database_incident.md) remains unresolved. Stop only the local processes you started; keep scratch records separate for any rehearsal notes. No migrations, servers, packet submissions or broad tests were run during this documentation task.
