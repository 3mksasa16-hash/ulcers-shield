"""Real Alembic upgrade on populated temporary SQLite; never project data."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import MetaData, create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import Base
from backend.app.models import (
    Alert,
    CollectionSample,
    CollectionSession,
    Device,
    Log,
    MLPrediction,
    Patient,
    PatientDeviceAssignment,
    Report,
    RiskHistory,
    SensorReading,
    User,
)

ROOT = Path(__file__).resolve().parents[2]


def snapshot(engine):
    metadata = MetaData()
    metadata.reflect(engine)
    with engine.connect() as connection:
        return {
            name: [dict(row._mapping) for row in connection.execute(select(table))]
            for name, table in metadata.tables.items()
            if name
            not in {"alembic_version", "collection_sessions", "collection_samples"}
        }


def test_populated_upgrade_constraints_metadata_and_downgrade(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'populated-migration.db'}"
    monkeypatch.setenv("ULCS_DATABASE_URL", url)
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/alembic"))
    command.upgrade(config, "0003_detection_only")
    engine = create_engine(url)
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        user = User(
            id="user-test",
            email="migration@example.invalid",
            password_hash="test",
            role="viewer",
        )
        patient = Patient(id="patient-test", display_name="Prototype fixture")
        device = Device(
            id="device-test", device_uid="SIM-migration-only", is_simulated=True
        )
        db.add_all([user, patient, device])
        db.flush()
        db.add(
            PatientDeviceAssignment(
                id="assignment-test", patient_id=patient.id, device_id=device.id
            )
        )
        db.flush()
        db.add(
            SensorReading(
                id="reading-test",
                device_id=device.id,
                patient_id=patient.id,
                assignment_id="assignment-test",
                timestamp=now,
                sequence_number=2,
                sensor_id="P1",
                zone="upper_left",
                raw_value=1000,
                filtered_value=0.25,
                source="simulation",
            )
        )
        risk = RiskHistory(
            id="risk-test",
            device_id=device.id,
            patient_id=patient.id,
            timestamp=now,
            pressure_score=0.25,
            pressure_duration_score=0.0,
            temperature_score=0.0,
            movement_score=0.0,
            pressure_trend_score=0.0,
            pressure_distribution_score=0.0,
            overall_risk_score=0.25,
            risk_level="LOW",
            source="simulation",
        )
        db.add(risk)
        db.flush()
        db.add_all(
            [
                MLPrediction(
                    id="ml-test",
                    device_id=device.id,
                    risk_history_id=risk.id,
                    source="simulation",
                    status="unavailable",
                    message="fixture",
                ),
                Alert(
                    id="alert-test",
                    device_id=device.id,
                    type="system",
                    severity="warning",
                    title="fixture",
                    message="fixture",
                    context={"preserve": True},
                ),
                Log(
                    id="log-test",
                    source="simulation",
                    level="INFO",
                    message="preserve",
                    device_id=device.id,
                    context={"preserve": 1},
                ),
                Report(
                    id="report-test",
                    device_id=device.id,
                    generated_by_user_id=user.id,
                    report_type="prototype_summary",
                    summary={"preserve": 2},
                ),
            ]
        )
        db.commit()
    before = snapshot(engine)
    assert all(
        before[name]
        for name in (
            "devices",
            "sensor_readings",
            "risk_history",
            "ml_predictions",
            "alerts",
            "reports",
            "users",
            "patients",
            "patient_device_assignments",
            "logs",
        )
    )
    command.upgrade(config, "head")
    assert snapshot(engine) == before
    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            == "0004_collection_sessions"
        )
        changes = compare_metadata(
            MigrationContext.configure(connection), Base.metadata
        )
        assert changes == []
    with Session(engine) as db:
        session = CollectionSession(
            device_id="SIM-migration-only",
            source="simulation",
            condition="normal",
            sampling_rate={"acquisition_hz": 2.0, "telemetry_hz": 0.2},
            sensor_configuration={},
            notes="temporary",
        )
        db.add(session)
        db.flush()
        session_id = session.session_id
        db.commit()
    values = {
        "session_id": session_id,
        "sequence_number": 0,
        "timestamp": now,
        "received_at": now,
        "timestamp_source": "backend_receipt",
        "source": "simulation",
        "out_of_order": False,
        "gap_before": 0,
        "is_usable": False,
        "quality_reason": "temporary constraint check",
        "packet": {},
    }
    with Session(engine) as db:
        db.add(CollectionSample(**values))
        db.commit()
        db.add(CollectionSample(**values))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(
            CollectionSample(**{**values, "sequence_number": 1, "p1_normalized": 1.1})
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    # Upgrade is repeatable and downgrade does not alter any legacy rows.
    command.upgrade(config, "head")
    command.downgrade(config, "0003_detection_only")
    assert snapshot(engine) == before
    command.upgrade(config, "head")
    assert snapshot(engine) == before
    engine.dispose()
