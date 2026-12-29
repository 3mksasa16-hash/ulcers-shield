# Local operation and future deployment

Status: local software implemented/software-tested in earlier phases; **cloud transfer not tested**. No service is deployed by Phase 8. [Phase 7](phase7_report.md) and the [system procedure](iot_system_testing_phase7.md) separate software from physical/cloud evidence.

## Database protection

Do not launch with the backend's default DB URL, migrate, recover or delete records in `data/sqlite/ulcers_shield.db`. Keep incident copies untouched. Eleven former device metadata values remain unrecovered: [incident](phase7_database_incident.md).

For a future rehearsal use the [isolated simulation draft](exhibition/demo_script.md): a new temporary DB, explicit URL, dedicated ports and no copying of historical data. Instructions were statically reviewed, not executed in Phase 8. Do not assume an existing server uses the correct DB.

## Configuration

| Variable | Purpose |
| --- | --- |
| `ULCS_DATABASE_URL` | Explicit isolated local DB or a separately reviewed hosted private store |
| `ULCS_ENV` | Development locally; production activates checks |
| `ULCS_JWT_SECRET` | Private server secret; never browser configuration |
| `ULCS_SEED_ADMIN` | Defaults false; forbidden in production |
| `ULCS_CORS_ORIGINS` | JSON list of explicit browser scheme/host/port origins |
| `ULCS_SIMULATION_ENABLED` | Deliberate simulation setting; false in hosted example |
| `VITE_API_BASE_URL` | Public API URL including `/api/v1`; HTTPS for an HTTPS dashboard |
| `VITE_DEVICE_ID` | Monitored identity, not proof of a physical controller |
| `VITE_POLL_INTERVAL_MS` | Default 1,000 ms |
| `VITE_STALE_AFTER_MS`, `VITE_OFFLINE_AFTER_MS` | Default 15,000 / 60,000 ms |

Root `.env` is not loaded automatically by the backend. Set launch variables or explicitly load an environment file. Vite configuration is public at build/start. Keep credentials out of `VITE_*`, URLs, source, screenshots and handouts. See [local example](../.env.example), [hosted template](env/cloud_backend.env.example) and [configuration checks](../backend/app/core/config.py).

## Future hosted work: pending

A future approved deployment needs actual frontend/backend hosting, authenticated device access, valid HTTPS, restricted origins, private secrets, persistent storage/backups and send/accept/display traces. SQLite is the implemented local store; no hosted PostgreSQL migration is claimed or chosen here. Local routes are not a complete authenticated public gateway. A configured URL, production build, JWT helper or CORS rule is not evidence of cloud transfer.

The Phase 7 audit recorded 17 frontend advisories (4 moderate, 11 high, 2 critical); this is dated evidence, not a new audit. Review dependencies/access controls before exposure. School cloud requirements remain pending until demonstrated. No deployment, migration, pin assignment, flashing or cloud test occurred in Phase 8.
