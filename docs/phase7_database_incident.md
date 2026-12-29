# Phase 7 database incident and preserved evidence

Date: 2026-10-07. **Unresolved; no cleanup or restoration applied.** The working database remains intact for review. Its pre-Phase 7 state has not been restored.

An initial focused pytest invocation imported a collection/backend module before the old API test module set its in-memory database environment. The cached SQLAlchemy engine selected `data/sqlite/ulcers_shield.db`. API simulation tests then committed records there. This violated the preservation requirement. The first run reported 15 passed / 1 failed; the failure concerned a historical NOT NULL device column. A subsequently attempted cleanup failed its guard before reaching any writes. Following the user's instruction, no deletion, replacement, downgrade, or assumed restoration was performed.

## Preserved copies and backup search

The database and any existing associated SQLite sidecars were inventoried and preserved. No WAL, SHM, or journal file was present at preservation. A hash-verified persistent copy is at:

`C:/Users/moham/Desktop/UlcersShieldRecovery/Phase7_20261007/ulcers_shield.db`

The original temporary preservation copy is also retained at `C:/Users/moham/AppData/Local/Temp/ulcs-phase7-preserved-kf2kgt0d/ulcers_shield.db`.

- Starting database SHA-256: `990590329dd38167d7deb2f4210bf5074ed02e97f6a4f96ae21cc90a4e898927`.
- Preserved/current database SHA-256: `96eaf40b4144f33eb3648012a6fc6d4795ede8eaf94497361a007eb64bf5e5b7`.
- Local project backup candidates and Windows shadow-copy inventory were checked. No matching pre-Phase 7 backup or snapshot was found.
- `C:/Users/moham/Desktop/UlcersShield.zip` contains an older, different database (SHA-256 `f332eaa77bb1a44ffa87abf54ae530b0703ce6f028ab75e68bb8e1e7bfd7782f`). It was **not used** to replace the working database. It is not an exact restore point.

## Affected tables and exact identification criteria

[Machine-readable audit](phase7_database_incident.json) contains every identified primary key and a per-packet inventory with actual device IDs, sequence numbers, sensor IDs/zones, acquisition timestamps, backend receipt timestamps, and related foreign keys. It is evidence for review, not a deletion script.

| Table | Current total | Identified test-associated rows | Identification |
| --- | ---: | ---: | --- |
| logs | 449 | 27 packet logs | `message='Telemetry ingested'`, `context.source='simulation'`, new Phase 7 `readingIds` (four IDs) and `riskHistoryId`, recorded receipt interval below, named devices below |
| sensor_readings | 1,712 | 108 | Exact primary keys in those logs' `readingIds`; source simulation; matching device, sequence and packet timestamp |
| risk_history | 428 | 27 | Exact primary keys in those logs' `riskHistoryId`; source simulation; matching device |
| ml_predictions | 428 | 27 | `risk_history_id` in the exact 27 risk IDs; source simulation; matching device |
| alerts | 44 | 9 linked pressure alerts | `risk_history_id` in those exact risk IDs, pressure type, recorded device/context; no time-only deletion criterion |
| devices | 13 | 11 existing rows updated | Exact device IDs resolved from the packet logs; `last_seen_at`, `updated_at` and registration metadata were updated; no committed new device row identified |
| collection_sessions | 0 | new empty table | Created by startup; no collection sessions were created by this run |
| collection_samples | 0 | new empty table | Created by startup; no collection samples were created by this run |

Before the run, sensor_readings/risk_history/ml_predictions counts were 1,604 / 401 / 401. The differences are exactly 108 / 27 / 27. Legacy pump_history (401) and battery_history (341) counts remain unchanged. All other current table totals are in the JSON audit; historical legacy tables were retained.

Packet receipt UTC interval: **2026-10-06 22:52:32.261369 through 22:52:33.462106** (2026-10-07 locally in Cairo). These are v1 detection-only simulation packets: **no collection session ID exists**.

| Device UID | Packet logs | Reading rows |
| --- | ---: | ---: |
| SIM-ESP32-001 | 7 | 28 |
| SIM-normal | 2 | 8 |
| SIM-elevated_pressure | 2 | 8 |
| SIM-high_pressure | 2 | 8 |
| SIM-prolonged_high_pressure | 2 | 8 |
| SIM-increasing_pressure | 2 | 8 |
| SIM-pressure_recovery | 2 | 8 |
| SIM-high_temperature | 2 | 8 |
| SIM-sensor_fault | 2 | 8 |
| SIM-communication_failure | 2 | 8 |
| SIM-emergency | 2 | 8 |

A broader UTC minute `[22:52:00,22:53:00)` contains 30 logs and 11 alerts. This includes the 27 logs / 9 pressure alerts above, plus **three login/authentication log candidates and two fault-alert candidates**. They lack the same exact packet foreign-key chain. Timestamp coincidence alone is insufficient to authorize deleting them. Their candidate IDs are retained separately in the audit.

The event-linked inserts can be distinguished using this combined evidence. Previous values of the 11 existing device metadata rows cannot be reconstructed exactly from the current database. Removing inserted records would not restore those overwritten values or reproduce the starting database hash. These limitations remain unresolved. All records and audit history are retained; no automatic cleanup is proposed or applied.

## Isolation fix and verification

`tests/conftest.py` selects `sqlite:///:memory:` before any backend imports, regardless of test order. Collection and migration tests use their own temporary databases. The software benchmark creates a new temporary database before imports and rejects a cached engine pointing elsewhere before any schema creation or request.

The previously problematic order (`test_system_phase7.py`, then result-format tests, then `test_api.py`) now passes: **25 tests**. Tests also assert the global pytest engine is in memory and that the benchmark refuses an already imported nonbenchmark engine. Subsequent verification has not changed the preserved working database hash. Further cleanup requires review of this evidence and an explicit recovery decision; it is outside the completed software changes.
