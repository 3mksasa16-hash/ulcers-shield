# Alembic migrations

Revision 0004_collection_sessions adds isolated session/sample tables after revision 0003. It does not rewrite old rows. Its downgrade discards only the new collection tables and rows.

Use migrations for existing versioned databases. The original project database is unversioned and retains historical actuator rows; do not blindly stamp or apply the earlier destructive migrations to it. See docs/session_collection.md for an explicitly chosen new empty database through scripts/setup/setup_collection_db.ps1.

Tests upgrade a populated temporary revision-0003 database, compare old rows, enforce unique sequence and normalized bounds, compare ORM metadata, and exercise downgrade/re-upgrade. No project database is migrated during those checks.
