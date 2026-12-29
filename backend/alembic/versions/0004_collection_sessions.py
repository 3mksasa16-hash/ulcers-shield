"""Add isolated v2 collection sessions and packet samples; preserve all old rows."""

import sqlalchemy as sa
from alembic import op

revision = "0004_collection_sessions"
down_revision = "0003_detection_only"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "collection_sessions",
        sa.Column("session_id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("condition", sa.String(32), nullable=False),
        sa.Column("sampling_rate", sa.JSON(), nullable=False),
        sa.Column("sensor_configuration", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("boot_id", sa.String(128)),
        sa.Column("highest_sequence", sa.Integer()),
        sa.CheckConstraint(
            "source IN ('hardware', 'simulation')", name="ck_collection_session_source"
        ),
        sa.CheckConstraint(
            "condition IN ('normal', 'elevated', 'high', 'prolonged', 'increasing', 'recovery')",
            name="ck_collection_condition",
        ),
    )
    op.create_index(
        "ix_collection_sessions_device_started",
        "collection_sessions",
        ["device_id", "started_at"],
    )
    op.create_table(
        "collection_samples",
        sa.Column("sample_id", sa.String(36), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(36),
            sa.ForeignKey("collection_sessions.session_id"),
            nullable=False,
        ),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True)),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timestamp_source", sa.String(32), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("out_of_order", sa.Boolean(), nullable=False),
        sa.Column("gap_before", sa.Integer(), nullable=False),
        *(sa.Column(f"p{i}_raw", sa.Integer()) for i in range(1, 5)),
        *(sa.Column(f"p{i}_normalized", sa.Float()) for i in range(1, 5)),
        sa.Column("temperature_celsius", sa.Float()),
        sa.Column("humidity_percent", sa.Float()),
        sa.Column("is_usable", sa.Boolean(), nullable=False),
        sa.Column("quality_reason", sa.Text(), nullable=False),
        sa.Column("quality_updated_at", sa.DateTime(timezone=True)),
        sa.Column("packet", sa.JSON(), nullable=False),
        sa.UniqueConstraint(
            "session_id", "sequence_number", name="uq_collection_session_sequence"
        ),
        sa.CheckConstraint("sequence_number >= 0", name="ck_collection_sequence"),
        sa.CheckConstraint(
            "source IN ('hardware', 'simulation')", name="ck_collection_sample_source"
        ),
        *(
            sa.CheckConstraint(
                f"p{i}_normalized IS NULL OR (p{i}_normalized >= 0 AND p{i}_normalized <= 1)",
                name=f"ck_collection_p{i}_normalized",
            )
            for i in range(1, 5)
        ),
    )
    op.create_index(
        "ix_collection_samples_session_receipt",
        "collection_samples",
        ["session_id", "received_at"],
    )


def downgrade():
    # Explicit operator action discards only Phase 3 collection data.
    op.drop_table("collection_samples")
    op.drop_table("collection_sessions")
