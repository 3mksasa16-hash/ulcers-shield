# Detection-only dashboard

The dashboard displays the four physical P1–P4 pressure zones and the live Pico 2 W AI advisory when the latest telemetry includes one. Simulation is explicit; sound is opt-in; stale/offline values are shown as last known.

Default polling is 1 s, stale 15 s and offline 60 s. Resolution changes are local mathematics. Use [isolated demo instructions](../docs/exhibition/demo_script.md) with public `VITE_API_BASE_URL` and `VITE_DEVICE_ID` configuration. Do not put secrets in `VITE_*`. [Results](../docs/results.md) are software-only; no cloud or Pico W physical verification is claimed. Nothing was launched/rebuilt for Phase 8.
