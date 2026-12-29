"""Remove actuator persistence and hardware metadata.

Historical pump and command rows are discarded with their retired tables.
Existing sensor, risk, ML, alert, user, and device rows remain in place.
"""

from alembic import op

revision = "0003_detection_only"
down_revision = "0002_remove_battery_history"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("pump_history")
    op.drop_table("device_commands")
    with op.batch_alter_table("devices") as batch:
        batch.drop_column("pump_driver_type")


def downgrade() -> None:
    raise RuntimeError("Detection-only migration intentionally removes actuator records; restore from a legacy backup if required.")
