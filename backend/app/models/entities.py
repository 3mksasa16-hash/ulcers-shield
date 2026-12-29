from __future__ import annotations

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.time import new_id, utcnow
from backend.app.db.session import Base


class TimestampMixin:
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    acknowledged_alerts: Mapped[list["Alert"]] = relationship(back_populates="acknowledged_by")
    reports: Mapped[list["Report"]] = relationship(back_populates="generated_by")
    logs: Mapped[list["Log"]] = relationship(back_populates="user")


class Patient(TimestampMixin, Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    external_reference: Mapped[str | None] = mapped_column(String(128), index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_birth: Mapped[str | None] = mapped_column(String(32))
    risk_notes: Mapped[str | None] = mapped_column(Text)

    assignments: Mapped[list["PatientDeviceAssignment"]] = relationship(back_populates="patient")
    sensor_readings: Mapped[list["SensorReading"]] = relationship(back_populates="patient")
    risk_history: Mapped[list["RiskHistory"]] = relationship(back_populates="patient")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="patient")
    reports: Mapped[list["Report"]] = relationship(back_populates="patient")


class Device(TimestampMixin, Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_uid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    firmware_version: Mapped[str | None] = mapped_column(String(64))
    hardware_board: Mapped[str] = mapped_column(String(64), default="Raspberry Pi Pico 2 W", nullable=False)
    pressure_sensor_count: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    temperature_sensor_type: Mapped[str | None] = mapped_column(String(64), default="DHT11_OPTIONAL")
    connection_status: Mapped[str] = mapped_column(String(32), default="unknown", index=True, nullable=False)
    last_seen_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    assignments: Mapped[list["PatientDeviceAssignment"]] = relationship(back_populates="device")
    sensor_readings: Mapped[list["SensorReading"]] = relationship(back_populates="device")
    risk_history: Mapped[list["RiskHistory"]] = relationship(back_populates="device")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="device")
    ml_predictions: Mapped[list["MLPrediction"]] = relationship(back_populates="device")
    logs: Mapped[list["Log"]] = relationship(back_populates="device")


class PatientDeviceAssignment(Base):
    __tablename__ = "patient_device_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)

    patient: Mapped[Patient] = relationship(back_populates="assignments")
    device: Mapped[Device] = relationship(back_populates="assignments")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (Index("ix_sensor_readings_device_timestamp", "device_id", "timestamp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("patient_device_assignments.id"), index=True)
    timestamp: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    sequence_number: Mapped[int | None] = mapped_column(Integer)
    sensor_id: Mapped[str] = mapped_column(String(16), nullable=False)
    zone: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_value: Mapped[int] = mapped_column(Integer, nullable=False)
    filtered_value: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="normal", nullable=False)
    temperature_celsius: Mapped[float | None] = mapped_column(Float)
    is_interpolated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="hardware", nullable=False)

    device: Mapped[Device] = relationship(back_populates="sensor_readings")
    patient: Mapped[Patient | None] = relationship(back_populates="sensor_readings")


class RiskHistory(Base):
    __tablename__ = "risk_history"
    __table_args__ = (Index("ix_risk_history_device_timestamp", "device_id", "timestamp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("patient_device_assignments.id"), index=True)
    timestamp: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    pressure_score: Mapped[float] = mapped_column(Float, nullable=False)
    pressure_duration_score: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_score: Mapped[float] = mapped_column(Float, nullable=False)
    movement_score: Mapped[float] = mapped_column(Float, nullable=False)
    pressure_trend_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    pressure_distribution_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    overall_risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="hardware", nullable=False)

    device: Mapped[Device] = relationship(back_populates="risk_history")
    patient: Mapped[Patient | None] = relationship(back_populates="risk_history")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="risk_history")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (Index("ix_alerts_device_status_created", "device_id", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("patient_device_assignments.id"), index=True)
    risk_history_id: Mapped[str | None] = mapped_column(ForeignKey("risk_history.id"), index=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[dict | None] = mapped_column(JSON)
    acknowledged_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    acknowledged_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))

    device: Mapped[Device] = relationship(back_populates="alerts")
    patient: Mapped[Patient | None] = relationship(back_populates="alerts")
    risk_history: Mapped[RiskHistory | None] = relationship(back_populates="alerts")
    acknowledged_by: Mapped[User | None] = relationship(back_populates="acknowledged_alerts")


class MLPrediction(Base):
    __tablename__ = "ml_predictions"
    __table_args__ = (Index("ix_ml_predictions_device_timestamp", "device_id", "timestamp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    risk_history_id: Mapped[str | None] = mapped_column(ForeignKey("risk_history.id"), index=True)
    timestamp: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
    model_name: Mapped[str | None] = mapped_column(String(128))
    model_version: Mapped[str | None] = mapped_column(String(64))
    feature_version: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="unavailable", index=True, nullable=False)
    predicted_risk_level: Mapped[str | None] = mapped_column(String(32), index=True)
    probability: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float | None] = mapped_column(Float)
    features: Mapped[dict | None] = mapped_column(JSON)
    message: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32), default="hardware", nullable=False)

    device: Mapped[Device] = relationship(back_populates="ml_predictions")


class Log(Base):
    __tablename__ = "logs"
    __table_args__ = (Index("ix_logs_source_level_created", "source", "level", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[dict | None] = mapped_column(JSON)
    device_id: Mapped[str | None] = mapped_column(ForeignKey("devices.id"), index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    device: Mapped[Device | None] = relationship(back_populates="logs")
    user: Mapped[User | None] = relationship(back_populates="logs")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), index=True)
    device_id: Mapped[str | None] = mapped_column(ForeignKey("devices.id"), index=True)
    assignment_id: Mapped[str | None] = mapped_column(ForeignKey("patient_device_assignments.id"), index=True)
    generated_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    summary: Mapped[dict | None] = mapped_column(JSON)
    file_path: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    patient: Mapped[Patient | None] = relationship(back_populates="reports")
    generated_by: Mapped[User | None] = relationship(back_populates="reports")
