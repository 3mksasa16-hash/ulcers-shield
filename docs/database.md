# Database architecture and protection

SQLite/SQLAlchemy is the implemented local store. Alembic changes are software-tested on temporary data: [Phase 3](phase3_report.md), [Phase 7](phase7_report.md). No migration or SQLite connection was run during Phase 8.

## Preserve the historical working database

`data/sqlite/ulcers_shield.db` is an unversioned historical database with retired actuator records and the unresolved Phase 7 simulation-test incident. Keep it and incident backups untouched. No incident rows were removed/restored; previous values of eleven updated device metadata records remain unrecovered. The older project ZIP is not an exact restore point. Exact IDs, criteria, hashes and preserved-copy locations are in the unchanged [incident report](phase7_database_incident.md) and [JSON inventory](phase7_database_incident.json).

The backend default points to this historical file. Runtime startup can write/create tables; never use a bare backend launch as a documentation check or exhibition demo. [Future demo instructions](exhibition/demo_script.md) use an explicit new temporary database.

## Current schema versus actual history

| Tables | Role |
| --- | --- |
| users, patients, devices, patient_device_assignments | Local administration and identity context; names do not establish actual patient testing |
| sensor_readings, risk_history, ml_predictions | V1 detection observations, deterministic state and advisory status/history; no independent training ground truth |
| alerts, logs, reports | Monitoring, receipt/audit and report metadata |
| collection_sessions, collection_samples | Separate v2 session metadata and accepted packets/quality |

Revision `0004_collection_sessions` adds collection tables/constraints. `(session_id, sequence_number)` is unique; raw and normalized values, timestamps and quality remain traceable. Earlier `0002`/`0003` migrations remove legacy battery/pump/command records. Do not stamp or apply that chain to the preserved unversioned file. Empty collection tables created during the incident are not evidence of real collection or an approved migration.

Use reviewed migrations only for a separately chosen new collection database. Do not copy historical rows to manufacture sessions. [Collection/CSV](session_collection.md) documents start/stop, notes, late/missing packets and flags; [dataset preparation](dataset_preparation_phase4.md) retains originals/exclusions. Hosted storage/migration/backup work remains pending, not demonstrated cloud infrastructure.
