# Phase 3 report: session collection and Pico W telemetry preparation

Implemented in the original `C:\Users\moham\Desktop\UlcersShield` folder. Phase 2 report, telemetry design, ADC decision and current backend/firmware/test code were read first. No applicable project or ancestor AGENTS.md was found. Git status contained existing modified/untracked work; no reset, checkout, commit, branch changes or unrelated cleanup was performed. Phase 3 stops at collection software and firmware preparation.

## Session workflow

The existing FastAPI/SQLAlchemy/SQLite architecture now supports start, list/detail, v2 sample submission, sample listing, append notes, mark quality, stop and CSV download. See [API routes](api.md) and the [repeatable collection procedure](session_collection.md).

Each session records a UUID `session_id`, external `device_id`, backend UTC start/end (end null while active), controlled condition, nominal acquisition/telemetry rates, sensor locations, ADC declaration, normalization identifier/description, optional firmware version, explicit source and notes. Conditions are exactly `normal`, `elevated`, `high`, `prolonged`, `increasing`, `recovery`. They are prototype bench annotations, not ML labels, patient outcomes or diagnoses.

One active session per device is permitted. Device/source/ADC configuration are fixed at start; the first accepted packet binds the boot ID. A restart or changed configuration/condition requires a new session. Samples retain original validated packet JSON, native raw and normalized P1-P4, sequence, effective/acquisition/receipt times, provenance, optional temperature/humidity, order/gap flags and quality annotations. Fault packets remain explicit unusable diagnostics with null unavailable values; they are not fabricated complete physical readings.

SQLite `BEGIN IMMEDIATE` serializes collection writes, duplicate checks, boot binding and stop across connections. A database unique constraint independently prevents repeated `(session_id, sequence_number)`. Duplicates return 409 without overwriting. Late sequences are accepted with `out_of_order`; per-row `gap_before` describes the gap at arrival. Current missing ranges are recomputed from sorted accepted sequences, so late packets fill gaps. Nothing is inferred before the first or after the last observed sequence, and no placeholder measurements are inserted.

Stop is idempotent and prevents additional samples. Notes remain appendable. Quality changes preserve readings and record the latest reason/time. Sensor/ADC faults cannot be marked usable; operator exclusions can be corrected with a reason. CSV export requires a stopped session.

## CSV format and source separation

Exports are UTF-8 CSV, named `hardware-session-{id}.csv` or `simulation-session-{id}.csv`. The first row has `record_type=session_metadata`, including empty sessions. Sample rows have `record_type=sample` and are sorted by sequence. Analysis must filter by record type. `usable_only=true` filters sample rows while preserving metadata.

Each row repeats session/device/source/condition, start/end, nominal rates, sensor configuration JSON, normalization description, notes, boot ID and current missing ranges. Sample fields include schema version/ID, effective/acquisition/receipt UTC times and provenance, sequence, arrival flags, usability/reason/update time, P1-P4 raw/normalized/status, optional environment/RSSI, system faults and validated packet JSON. Null values are blank; CSV quoting handles commas/newlines, and formula-like free text is escaped for spreadsheets without transforming numeric raw codes.

Hardware collection requires explicit `source=hardware` and matching system mode, session source/device/ADC and boot. Simulation sessions stay separately identifiable and exportable. V1 data are not promoted into hardware collection. Export revalidates every stored packet and verifies provenance plus stored timing/sequence/sensor/environment columns; corruption or mixed sources cause refusal. Sender declarations are not physical authentication or proof of sensing.

## V1/v2 compatibility and validation

`POST /api/v1/devices/{deviceId}/telemetry` continues to accept v1 detection-only packets without a session ID and returns existing risk/AI/map responses. Raw v1 bounds and numerical detection semantics are unchanged.

V2 is implemented at that route with `?session_id=...`, and at `POST /api/v1/sessions/{session_id}/samples`. It requires exactly P1/upper_left, P2/upper_right, P3/lower_left and P4/lower_right in order; no duplicates, extra locations or interpolated inputs. Strict validation covers native ADC bounds/encoding/resolution, finite normalized 0-1, nullable faults, required timestamps/provenance, integer sequence/uptime, explicit source/mode, optional environment availability/ranges and RSSI. Unknown fields, incomplete packets, booleans/strings used as raw counts, and non-finite input are rejected with clear field errors.

Supported declarations are ADS1115 native signed-16, RP2040 native unsigned-12, simulation-only generic `SIMULATED_ADC`, and explicit null `unconfigured`. Supporting ADS1115 does not select or purchase it. Other ADCs require a reviewed profile. MicroPython scaled `read_u16()` values cannot be mislabeled as native RP2040 codes. V2 never rescales native counts into v1.

Phase 2 required integer raw values even for an unavailable sensor. Phase 3 corrects that ambiguity: a faulted location may have null raw and must have null normalization, with matching system faults. An unconfigured ADC requires four null fault locations and `adc_fault`. The JSON Schema/example and [contract documentation](telemetry_contract_pico_w.md) were updated; the example remains explicitly simulation.

V2 responses explicitly say `detectionStatus=not_run_collection_only`. Collection is isolated from detection history, the AI temporal window, the existing heatmap and final dashboard. This prevents unverified hardware normalization or fault/null values from silently entering the saved inference path. V1 detection and simulation remain operational.

## Migration and original database

Alembic revision `0004_collection_sessions` follows `0003_detection_only`. It adds `collection_sessions` and `collection_samples`, indexes, a session foreign key, sequence uniqueness, source/condition constraints and normalized-value checks. It does not alter or convert previous tables/rows. Downgrade discards only the two new collection tables and their rows.

Migration was tested on a populated temporary revision-0003 SQLite database containing users, patients, devices, assignments, readings, risks, predictions, alerts, logs and reports. All old rows matched before/after upgrade, ORM metadata matched the migrated schema, uniqueness/normalized checks worked, and downgrade/re-upgrade preserved old rows. The setup script was also tested against a fresh temporary database; it reached revision 0004 with zero sessions/samples and refuses existing files.

The actual original `data/sqlite/ulcers_shield.db` is unversioned and contains historical battery/pump/command tables and records. It was not migrated or stamped: applying earlier migrations would discard unrelated history. [Collection setup](session_collection.md) explicitly chooses a new empty migrated database using `scripts/setup/setup_collection_db.ps1`; the project's default URL and historical data remain unchanged. A reviewed versioned-0003 database can use the normal additive upgrade to head.

## Pico W firmware/toolchain

Prepared one path under `firmware/pico_w/`: **MicroPython 1.29.0 RPI_PICO_W**, matching `mpy-cross==1.29.0.post2` for optional host compilation. The repository left Pico W toolchain choice pending and the installed PlatformIO packages target ESP32. MicroPython's [official Pico W runtime](https://micropython.org/download/RPI_PICO_W/) and [WLAN/socket support](https://docs.micropython.org/en/v1.29.0/rp2/quickref.html) provide direct LAN HTTP while keeping acquisition independent of hardware decisions.

Acquisition is behind an interface. The default provider returns four null fault locations and an unconfigured ADC. No ADC driver, hardware normalization, GPIO, I2C or channel assignment is added. Environment is unavailable unless an actual provider is supplied. The hardware entry point has no numeric simulation provider. Numeric fixtures in tests/examples retain simulation source; hardware-labelled test packets contain only unavailable diagnostics, with no generated pressure values.

Transport handles bounded Wi-Fi attempts, socket timeout/closure, partial sends, same-packet retries, duplicate acknowledgement and observable drops. It stops on configuration/session rejection. Boot identity and sequence are retained within a run. UTC is explicitly unsynchronized with backend receipt provenance. Buffering is one RAM packet; persistent offline storage, a physical 500 ms scan/filter loop and RF behavior are not claimed.

The four application modules compiled successfully to MicroPython bytecode under the system temporary directory. This is not a Pico SDK/UF2 binary build. No board was flashed and no wireless or pressure measurements were made.

## Tests and verification

Final command: `.venv311/Scripts/python.exe -m pytest tests/backend tests/firmware/test_pico_w.py -q` — **128 passed, 40 warnings in 91.51 seconds**. This includes 122 backend checks (48 session/API/CSV checks, 13 schema checks and the populated migration check, plus existing coverage) and 6 firmware host checks.

- Backend/API checks include v1 detection/alerts, strict v2 validation, source/session/boot binding, out-of-order/gaps, concurrent duplicate retries, stopped-session rejection, notes and quality.
- CSV tests include metadata, empty sessions, native signed counts, environment, source separation, null faults, quoting/formula-safe notes, usable filtering and refusal of corrupt stored data.
- Populated temporary migration checks and fresh temporary setup passed.
- Firmware host tests cover null-fault/exception acquisition, real localhost HTTP serialization/response handling, same-packet retries and bounded drops. Host HTTP is not Pico W radio validation.
- MicroPython bytecode build: four modules passed using `scripts/test/build_pico_w.ps1`.
- Ruff on new backend/migration/test Python files passed after formatting; existing files were not broadly reformatted.
- `git diff --check` passed. No GPIO assignments were found in the Pico W path.
- SHA-256 comparison of all ten protected files confirmed no changes and no new protected data files: saved model/evaluation, datasets, all existing SQLite files, experimental calibration JSON and feature extractor.

Warnings are existing FastAPI/TestClient deprecations, Alembic configuration deprecation and convergence warnings from temporary ML fixture training. No saved model was retrained. Dashboard build was not repeated because no dashboard code/design changed. Legacy ESP32 build was not rerun; it would not verify this Pico W path.

## AI semantics and remaining hardware decisions

ML labels, temporal features, extraction, training code, saved artifacts and calibration values remain unchanged. Controlled condition annotations and CSV quality flags do not redefine AI labels or features. Collection does not trigger training. No retraining is required by Phase 3 software changes; suitability of later hardware data requires separate normalization/timing/distribution evidence.

The team still needs the Pico W and an agreed four-channel solution; ADS1115 remains a recommendation. ADC/module identity, divider voltage/impedance, bus levels/address, conversion gain/range/rate, wiring/channel order, normalization/filtering and optional environment sensing remain unconfirmed. Physical acquisition, scan timing/skew, Wi-Fi reconnect/transmission, timestamp behavior on the board and end-to-end measured-data performance cannot be checked here.

Pico W sensing and wireless transmission are **not physically verified**.

## Files changed in Phase 3

- Backend additions: `backend/app/schemas/collection.py`; `backend/app/models/collection.py`; `backend/app/services/collection_service.py`; `backend/app/api/v1/endpoints/sessions.py`; `backend/app/core/validation.py`; `backend/alembic/versions/0004_collection_sessions.py`.
- Backend integration: `backend/app/models/__init__.py`; `backend/app/schemas/contracts.py`; `backend/app/main.py`; `backend/app/api/v1/router.py`; `backend/app/api/v1/endpoints/telemetry.py`; `backend/alembic/README.md`.
- Firmware additions: `firmware/pico_w/acquisition.py`; `firmware/pico_w/telemetry.py`; `firmware/pico_w/transport.py`; `firmware/pico_w/main.py`; `firmware/pico_w/config.example.py`; `firmware/pico_w/README.md`. Legacy firmware source is unchanged; `firmware/README.md` links the new path.
- Tooling: `scripts/setup/setup_collection_db.ps1`; `scripts/test/build_pico_w.ps1`; `requirements/pico_w.txt`; `requirements/firmware.txt`; `.gitignore` for local firmware credentials.
- Tests: new `tests/backend/test_collection.py`, `tests/backend/test_collection_migration.py`, `tests/firmware/test_pico_w.py`; updated `tests/backend/test_planned_pico_contract.py`, `tests/backend/README.md`, `tests/firmware/README.md`.
- Contract/configuration: `docs/contracts/pico_w_telemetry.schema.json`; `docs/contracts/pico_w_telemetry.example.json`; `config/device_config.json`; `config/network.json`; `config/README.md`.
- Documentation: new `docs/session_collection.md` and this `docs/phase3_report.md`; updated `README.md`, `docs/telemetry_contract_pico_w.md`, `docs/api.md`, `docs/architecture.md`, `docs/requirements.md`, `docs/deployment.md`, `docs/database.md`, `docs/testing.md`, `docs/model_status.md`.

No real collection, ADS1115 purchase/wiring decision, ML/calibration repair, heatmap/dashboard redesign, cloud deployment or later-phase work was performed.
