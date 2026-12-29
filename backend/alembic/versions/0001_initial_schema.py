"""Initial Ulcers Shield schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-20
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "patients",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("external_reference", sa.String(length=128), nullable=True),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("date_of_birth", sa.String(length=32), nullable=True),
        sa.Column("risk_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patients_external_reference", "patients", ["external_reference"], unique=False)

    op.create_table(
        "devices",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_uid", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=True),
        sa.Column("firmware_version", sa.String(length=64), nullable=True),
        sa.Column("hardware_board", sa.String(length=64), nullable=False),
        sa.Column("pressure_sensor_count", sa.Integer(), nullable=False),
        sa.Column("temperature_sensor_type", sa.String(length=64), nullable=True),
        sa.Column("pump_driver_type", sa.String(length=64), nullable=False),
        sa.Column("connection_status", sa.String(length=32), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_uid"),
    )
    op.create_index("ix_devices_connection_status", "devices", ["connection_status"], unique=False)
    op.create_index("ix_devices_device_uid", "devices", ["device_uid"], unique=True)

    op.create_table(
        "patient_device_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patient_device_assignments_device_id", "patient_device_assignments", ["device_id"], unique=False)
    op.create_index("ix_patient_device_assignments_patient_id", "patient_device_assignments", ["patient_id"], unique=False)
    op.create_index("ix_patient_device_assignments_status", "patient_device_assignments", ["status"], unique=False)

    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=True),
        sa.Column("sensor_id", sa.String(length=16), nullable=False),
        sa.Column("zone", sa.String(length=64), nullable=False),
        sa.Column("raw_value", sa.Integer(), nullable=False),
        sa.Column("filtered_value", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("temperature_celsius", sa.Float(), nullable=True),
        sa.Column("is_interpolated", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["patient_device_assignments.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sensor_readings_assignment_id", "sensor_readings", ["assignment_id"], unique=False)
    op.create_index("ix_sensor_readings_device_id", "sensor_readings", ["device_id"], unique=False)
    op.create_index("ix_sensor_readings_device_timestamp", "sensor_readings", ["device_id", "timestamp"], unique=False)
    op.create_index("ix_sensor_readings_patient_id", "sensor_readings", ["patient_id"], unique=False)
    op.create_index("ix_sensor_readings_timestamp", "sensor_readings", ["timestamp"], unique=False)

    op.create_table(
        "risk_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pressure_score", sa.Float(), nullable=False),
        sa.Column("pressure_duration_score", sa.Float(), nullable=False),
        sa.Column("temperature_score", sa.Float(), nullable=False),
        sa.Column("movement_score", sa.Float(), nullable=False),
        sa.Column("pressure_trend_score", sa.Float(), nullable=False),
        sa.Column("pressure_distribution_score", sa.Float(), nullable=False),
        sa.Column("overall_risk_score", sa.Float(), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["patient_device_assignments.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_history_assignment_id", "risk_history", ["assignment_id"], unique=False)
    op.create_index("ix_risk_history_device_id", "risk_history", ["device_id"], unique=False)
    op.create_index("ix_risk_history_device_timestamp", "risk_history", ["device_id", "timestamp"], unique=False)
    op.create_index("ix_risk_history_patient_id", "risk_history", ["patient_id"], unique=False)
    op.create_index("ix_risk_history_risk_level", "risk_history", ["risk_level"], unique=False)
    op.create_index("ix_risk_history_timestamp", "risk_history", ["timestamp"], unique=False)

    op.create_table(
        "alerts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("risk_history_id", sa.String(length=36), nullable=True),
        sa.Column("type", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("context", sa.JSON(), nullable=True),
        sa.Column("acknowledged_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["acknowledged_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["assignment_id"], ["patient_device_assignments.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["risk_history_id"], ["risk_history.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alerts_acknowledged_by_user_id", "alerts", ["acknowledged_by_user_id"], unique=False)
    op.create_index("ix_alerts_assignment_id", "alerts", ["assignment_id"], unique=False)
    op.create_index("ix_alerts_created_at", "alerts", ["created_at"], unique=False)
    op.create_index("ix_alerts_device_id", "alerts", ["device_id"], unique=False)
    op.create_index("ix_alerts_device_status_created", "alerts", ["device_id", "status", "created_at"], unique=False)
    op.create_index("ix_alerts_patient_id", "alerts", ["patient_id"], unique=False)
    op.create_index("ix_alerts_risk_history_id", "alerts", ["risk_history_id"], unique=False)
    op.create_index("ix_alerts_status", "alerts", ["status"], unique=False)

    op.create_table(
        "pump_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False),
        sa.Column("runtime_seconds", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("lockout", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["patient_device_assignments.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pump_history_assignment_id", "pump_history", ["assignment_id"], unique=False)
    op.create_index("ix_pump_history_device_id", "pump_history", ["device_id"], unique=False)
    op.create_index("ix_pump_history_device_timestamp", "pump_history", ["device_id", "timestamp"], unique=False)
    op.create_index("ix_pump_history_patient_id", "pump_history", ["patient_id"], unique=False)
    op.create_index("ix_pump_history_timestamp", "pump_history", ["timestamp"], unique=False)

    op.create_table(
        "battery_history",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voltage", sa.Float(), nullable=True),
        sa.Column("percentage", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_battery_history_device_id", "battery_history", ["device_id"], unique=False)
    op.create_index("ix_battery_history_device_timestamp", "battery_history", ["device_id", "timestamp"], unique=False)
    op.create_index("ix_battery_history_timestamp", "battery_history", ["timestamp"], unique=False)

    op.create_table(
        "device_commands",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_device_commands_device_id", "device_commands", ["device_id"], unique=False)
    op.create_index("ix_device_commands_device_status_expires", "device_commands", ["device_id", "status", "expires_at"], unique=False)
    op.create_index("ix_device_commands_expires_at", "device_commands", ["expires_at"], unique=False)
    op.create_index("ix_device_commands_status", "device_commands", ["status"], unique=False)

    op.create_table(
        "ml_predictions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("device_id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("risk_history_id", sa.String(length=36), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.Column("feature_version", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("predicted_risk_level", sa.String(length=32), nullable=True),
        sa.Column("probability", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("features", sa.JSON(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["risk_history_id"], ["risk_history.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ml_predictions_device_id", "ml_predictions", ["device_id"], unique=False)
    op.create_index("ix_ml_predictions_device_timestamp", "ml_predictions", ["device_id", "timestamp"], unique=False)
    op.create_index("ix_ml_predictions_patient_id", "ml_predictions", ["patient_id"], unique=False)
    op.create_index("ix_ml_predictions_predicted_risk_level", "ml_predictions", ["predicted_risk_level"], unique=False)
    op.create_index("ix_ml_predictions_risk_history_id", "ml_predictions", ["risk_history_id"], unique=False)
    op.create_index("ix_ml_predictions_status", "ml_predictions", ["status"], unique=False)
    op.create_index("ix_ml_predictions_timestamp", "ml_predictions", ["timestamp"], unique=False)

    op.create_table(
        "logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("context", sa.JSON(), nullable=True),
        sa.Column("device_id", sa.String(length=36), nullable=True),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_logs_created_at", "logs", ["created_at"], unique=False)
    op.create_index("ix_logs_device_id", "logs", ["device_id"], unique=False)
    op.create_index("ix_logs_patient_id", "logs", ["patient_id"], unique=False)
    op.create_index("ix_logs_source_level_created", "logs", ["source", "level", "created_at"], unique=False)
    op.create_index("ix_logs_user_id", "logs", ["user_id"], unique=False)

    op.create_table(
        "reports",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("patient_id", sa.String(length=36), nullable=True),
        sa.Column("device_id", sa.String(length=36), nullable=True),
        sa.Column("assignment_id", sa.String(length=36), nullable=True),
        sa.Column("generated_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("report_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("file_path", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["patient_device_assignments.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["generated_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reports_assignment_id", "reports", ["assignment_id"], unique=False)
    op.create_index("ix_reports_created_at", "reports", ["created_at"], unique=False)
    op.create_index("ix_reports_device_id", "reports", ["device_id"], unique=False)
    op.create_index("ix_reports_generated_by_user_id", "reports", ["generated_by_user_id"], unique=False)
    op.create_index("ix_reports_patient_id", "reports", ["patient_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ml_predictions_timestamp", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_status", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_risk_history_id", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_predicted_risk_level", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_patient_id", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_device_timestamp", table_name="ml_predictions")
    op.drop_index("ix_ml_predictions_device_id", table_name="ml_predictions")
    op.drop_table("ml_predictions")

    op.drop_index("ix_reports_patient_id", table_name="reports")
    op.drop_index("ix_reports_generated_by_user_id", table_name="reports")
    op.drop_index("ix_reports_device_id", table_name="reports")
    op.drop_index("ix_reports_created_at", table_name="reports")
    op.drop_index("ix_reports_assignment_id", table_name="reports")
    op.drop_table("reports")

    op.drop_index("ix_logs_user_id", table_name="logs")
    op.drop_index("ix_logs_source_level_created", table_name="logs")
    op.drop_index("ix_logs_patient_id", table_name="logs")
    op.drop_index("ix_logs_device_id", table_name="logs")
    op.drop_index("ix_logs_created_at", table_name="logs")
    op.drop_table("logs")

    op.drop_index("ix_device_commands_status", table_name="device_commands")
    op.drop_index("ix_device_commands_expires_at", table_name="device_commands")
    op.drop_index("ix_device_commands_device_status_expires", table_name="device_commands")
    op.drop_index("ix_device_commands_device_id", table_name="device_commands")
    op.drop_table("device_commands")

    op.drop_index("ix_battery_history_timestamp", table_name="battery_history")
    op.drop_index("ix_battery_history_device_timestamp", table_name="battery_history")
    op.drop_index("ix_battery_history_device_id", table_name="battery_history")
    op.drop_table("battery_history")

    op.drop_index("ix_pump_history_timestamp", table_name="pump_history")
    op.drop_index("ix_pump_history_patient_id", table_name="pump_history")
    op.drop_index("ix_pump_history_device_timestamp", table_name="pump_history")
    op.drop_index("ix_pump_history_device_id", table_name="pump_history")
    op.drop_index("ix_pump_history_assignment_id", table_name="pump_history")
    op.drop_table("pump_history")

    op.drop_index("ix_alerts_status", table_name="alerts")
    op.drop_index("ix_alerts_risk_history_id", table_name="alerts")
    op.drop_index("ix_alerts_patient_id", table_name="alerts")
    op.drop_index("ix_alerts_device_status_created", table_name="alerts")
    op.drop_index("ix_alerts_device_id", table_name="alerts")
    op.drop_index("ix_alerts_created_at", table_name="alerts")
    op.drop_index("ix_alerts_assignment_id", table_name="alerts")
    op.drop_index("ix_alerts_acknowledged_by_user_id", table_name="alerts")
    op.drop_table("alerts")

    op.drop_index("ix_risk_history_timestamp", table_name="risk_history")
    op.drop_index("ix_risk_history_risk_level", table_name="risk_history")
    op.drop_index("ix_risk_history_patient_id", table_name="risk_history")
    op.drop_index("ix_risk_history_device_timestamp", table_name="risk_history")
    op.drop_index("ix_risk_history_device_id", table_name="risk_history")
    op.drop_index("ix_risk_history_assignment_id", table_name="risk_history")
    op.drop_table("risk_history")

    op.drop_index("ix_sensor_readings_timestamp", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_patient_id", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_device_timestamp", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_device_id", table_name="sensor_readings")
    op.drop_index("ix_sensor_readings_assignment_id", table_name="sensor_readings")
    op.drop_table("sensor_readings")

    op.drop_index("ix_patient_device_assignments_status", table_name="patient_device_assignments")
    op.drop_index("ix_patient_device_assignments_patient_id", table_name="patient_device_assignments")
    op.drop_index("ix_patient_device_assignments_device_id", table_name="patient_device_assignments")
    op.drop_table("patient_device_assignments")

    op.drop_index("ix_devices_device_uid", table_name="devices")
    op.drop_index("ix_devices_connection_status", table_name="devices")
    op.drop_table("devices")

    op.drop_index("ix_patients_external_reference", table_name="patients")
    op.drop_table("patients")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
