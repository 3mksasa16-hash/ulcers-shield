# Architecture Decisions

Current clarification (2026-10-18): Arduino/PlatformIO/FreeRTOS below belong to the retained **legacy ESP32 reference**, not the prepared Pico W MicroPython path. Historical stack approval is not current school-board compliance. ADS1115 remains proposed, AI serving is unavailable and v2 remains collection-only. See [hardware status](hardware_status.md), [current architecture](architecture.md) and [school compliance](school_capstone_compliance.md).

## ADR-001: Implement Approved Stack

Decision: implement FastAPI, SQLAlchemy, Pydantic, Uvicorn, Alembic, React, TypeScript, Vite, React Router, Recharts, Tailwind CSS, Arduino, PlatformIO, ArduinoJson, FreeRTOS, and SQLite.

Why: these technologies were approved and match the prototype scope.

## ADR-002: Current Hardware Only

Decision: plan four Velostat pressure inputs, optional DHT11, and Wi-Fi on Raspberry Pi Pico W. The ADC solution remains pending team confirmation; see [four-channel acquisition decision](decisions/adc_four_sensor_pico_w.md).

Why: this is the intended school prototype controller. It is not currently available, and no GPIO assignments or physical verification are claimed.

No other hardware is included in the active monitoring scope.

## ADR-003: Detection-Only Runtime

Decision: the runtime sends telemetry and heartbeats and presents risk and alerts without actuation commands.

Why: the current project phase covers detection and monitoring.

## ADR-004: Sensor Fault Reporting

Decision: firmware reports sensor and communication faults with telemetry.

Why: monitoring must remain observable when a sensor or connection fails.

## ADR-005: Deterministic Modular Risk Engine Plus ML Research Pipeline

Decision: keep deterministic pressure, duration, temperature, movement, trend, distribution, and overall risk scores, with a separate AI advisory pressure-risk classification pipeline.

Why: deterministic behavior is testable and remains available when ML is unavailable.

## ADR-006: Simulation Mode

Decision: backend simulation generates synthetic four-sensor telemetry and stores it as `source: simulation`.

Why: backend/dashboard development must be possible while the planned Pico W is unavailable.

## ADR-007: JWT Without External Runtime Dependency in Core Logic

Decision: implement HS256 JWT using standard Python cryptography primitives rather than relying directly on a framework-specific auth package.

Why: the implementation remains explicit and testable while still producing JWT-compatible tokens.

## ADR-008: Alembic Initial Migration

Decision: maintain a real Alembic initial migration based on the current SQLAlchemy models, including ML prediction storage.

Why: local development remains simple while the database schema can be validated against a clean SQLite database and later moved toward PostgreSQL.

## ADR-009: Local Browser-First Development

Decision: run the dashboard locally through Vite and the backend locally through Uvicorn before any public deployment.

Why: the prototype must be stable on localhost before LAN or hosted access is considered. Public deployment requires stronger secrets, HTTPS, CORS review, database hardening, and operational controls.
