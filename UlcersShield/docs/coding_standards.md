# Coding Standards

## General Standards

- Keep firmware, backend, and dashboard concerns separated.
- Do not hardcode thresholds, credentials, pins, URLs, or calibration values in business logic.
- Prefer small modules with single responsibilities.
- Document safety-related assumptions before implementing them.
- Keep generated data, exported reports, and local databases out of source control unless explicitly approved.

## Firmware Standards

- Historical record: PlatformIO/Arduino applies to the legacy ESP32 reference. Select the Pico W toolchain during Phase 3.
- Keep direct hardware access inside HAL modules.
- Keep sensor fault reporting and monitoring independent of network availability.
- Keep task communication explicit and documented.
- Treat DHT11 as optional.
- Log state transitions and faults with severity levels.

## Backend Standards

- Use FastAPI routes only as transport boundaries.
- Use Pydantic schemas for external contracts.
- Use services for domain logic.
- Use repositories for database access.
- Use SQLAlchemy models and Alembic migrations.
- Avoid SQLite-specific assumptions so PostgreSQL migration remains practical.

## Frontend Standards

- Use React with TypeScript.
- Keep API access inside service modules.
- Keep chart and pressure-map UI reusable.
- Use React Router for route boundaries.
- Use Tailwind CSS for styling consistency.

## Security Standards

- Passwords must be hashed, never stored directly.
- JWT authorization must include role checks.
- Administrator, Caregiver, and Viewer permissions must be explicit.
- Security-sensitive actions must produce audit logs.
- Production communication must be encrypted.

## Documentation Standards

- Architectural decisions belong in `docs/decisions.md`.
- Diagrams belong in `docs/diagrams/` as Mermaid files.
- API changes must update `docs/api.md`.
- Schema changes must update `docs/database.md`.
