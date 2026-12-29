"""Remove battery monitoring from the active schema."""

from __future__ import annotations

from alembic import op


revision = "0002_remove_battery_history"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_battery_history_timestamp", table_name="battery_history")
    op.drop_index("ix_battery_history_device_timestamp", table_name="battery_history")
    op.drop_index("ix_battery_history_device_id", table_name="battery_history")
    op.drop_table("battery_history")


def downgrade() -> None:
    raise RuntimeError("Battery monitoring was intentionally removed; restore from a legacy schema if required.")
