from __future__ import annotations

import csv
import io
import json
from datetime import timezone
from itertools import pairwise

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from backend.app.core.time import utcnow
from backend.app.models import CollectionSample, CollectionSession
from backend.app.schemas.collection import (
    SampleQuality,
    SessionCreate,
    V2TelemetryPacket,
)


class CollectionError(ValueError):
    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def lock_collection(db: Session):
    # Serialize sequence checks, insertion and session stop in SQLite, including
    # separate server workers. The unique constraint is an additional safeguard.
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))


def utc_iso(value):
    if value is None:
        return None
    return (
        value.replace(tzinfo=value.tzinfo or timezone.utc)
        .astimezone(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def get_session(db, session_id):
    session = db.get(CollectionSession, session_id)
    if session is None:
        raise CollectionError("Collection session not found", 404)
    return session


def create_session(db: Session, payload: SessionCreate):
    lock_collection(db)
    active = db.scalar(
        select(CollectionSession).where(
            CollectionSession.device_id == payload.device_id,
            CollectionSession.ended_at.is_(None),
        )
    )
    if active:
        raise CollectionError(
            "Stop the active session for this device before starting another", 409
        )
    session = CollectionSession(
        device_id=payload.device_id,
        condition=payload.condition,
        sampling_rate=payload.sampling_rate.model_dump(),
        sensor_configuration=payload.sensor_configuration.model_dump(),
        source=payload.source,
        notes=payload.notes,
    )
    db.add(session)
    db.flush()
    return session


def missing_ranges(sequences):
    # No invented rows and no allocation proportional to the size of a gap.
    return [
        [left + 1, right - 1] for left, right in pairwise(sequences) if right > left + 1
    ]


def session_detail(db, session):
    samples = db.execute(
        select(
            CollectionSample.sequence_number,
            CollectionSample.is_usable,
            CollectionSample.out_of_order,
        )
        .where(CollectionSample.session_id == session.session_id)
        .order_by(CollectionSample.sequence_number)
    ).all()
    gaps = missing_ranges([sample.sequence_number for sample in samples])
    return {
        "session_id": session.session_id,
        "device_id": session.device_id,
        "started_at": utc_iso(session.started_at),
        "ended_at": utc_iso(session.ended_at),
        "condition": session.condition,
        "source": session.source,
        "sampling_rate": session.sampling_rate,
        "sensor_configuration": session.sensor_configuration,
        "notes": session.notes,
        "boot_id": session.boot_id,
        "highest_sequence": session.highest_sequence,
        "sample_count": len(samples),
        "usable_count": sum(sample.is_usable for sample in samples),
        "out_of_order_count": sum(sample.out_of_order for sample in samples),
        "missing_sequence_ranges": gaps,
        "missing_packet_count": sum(end - start + 1 for start, end in gaps),
        "collection_semantics": "Controlled prototype pressure conditions; not patient outcomes or ML labels",
    }


def ingest_sample(db: Session, session_id: str, packet: V2TelemetryPacket):
    lock_collection(db)
    session = get_session(db, session_id)
    if session.ended_at is not None:
        raise CollectionError(
            "Session is stopped; no more samples can be accepted", 409
        )
    if packet.deviceId != session.device_id or packet.source != session.source:
        raise CollectionError(
            "Packet deviceId and explicit source must match the session"
        )
    if packet.adc.model_dump() != session.sensor_configuration["adc"]:
        raise CollectionError(
            "Declared ADC must match the session sensor configuration"
        )
    if session.boot_id is not None and packet.bootId != session.boot_id:
        raise CollectionError(
            "bootId changed; stop this session and start a new one after reboot", 409
        )
    exists = db.scalar(
        select(CollectionSample.sample_id).where(
            CollectionSample.session_id == session_id,
            CollectionSample.sequence_number == packet.sequenceNumber,
        )
    )
    if exists:
        raise CollectionError(
            "Duplicate sequenceNumber within session; original sample is unchanged", 409
        )
    previous = session.highest_sequence
    out_of_order = previous is not None and packet.sequenceNumber < previous
    gap_before = (
        max(0, packet.sequenceNumber - previous - 1) if previous is not None else 0
    )
    received_at = utcnow()
    pressure_fault = any(sensor.status == "fault" for sensor in packet.pressureSensors)
    invalid_run = pressure_fault or bool(
        {"sensor_fault", "adc_fault"}.intersection(packet.system.faults)
    )
    values = {}
    for index, sensor in enumerate(packet.pressureSensors, 1):
        values[f"p{index}_raw"] = sensor.raw
        values[f"p{index}_normalized"] = sensor.normalized
    env = packet.temperature
    sample = CollectionSample(
        session_id=session_id,
        sequence_number=packet.sequenceNumber,
        acquired_at=packet.timestamp,
        received_at=received_at,
        timestamp=packet.timestamp or received_at,
        timestamp_source=packet.timestampSource,
        source=packet.source,
        out_of_order=out_of_order,
        gap_before=gap_before,
        temperature_celsius=env.celsius if env and env.available else None,
        humidity_percent=env.humidityPercent if env and env.available else None,
        is_usable=not invalid_run,
        quality_reason="sensor_or_adc_fault" if invalid_run else "",
        packet=packet.model_dump(mode="json"),
        **values,
    )
    db.add(sample)
    session.boot_id = packet.bootId
    session.highest_sequence = (
        max(previous, packet.sequenceNumber)
        if previous is not None
        else packet.sequenceNumber
    )
    db.flush()
    return {
        "status": "accepted",
        "schemaVersion": "2.0",
        "deviceId": packet.deviceId,
        "session_id": session_id,
        "sample_id": sample.sample_id,
        "sequenceNumber": sample.sequence_number,
        "source": sample.source,
        "timestamp": utc_iso(sample.timestamp),
        "received_at": utc_iso(sample.received_at),
        "out_of_order": out_of_order,
        "gap_before": gap_before,
        "usable": sample.is_usable,
        "detectionStatus": "not_run_collection_only",
    }


def stop_session(db, session_id):
    lock_collection(db)
    session = get_session(db, session_id)
    if session.ended_at is None:
        session.ended_at = utcnow()
    db.flush()
    return session


def append_note(db, session_id, notes):
    lock_collection(db)
    session = get_session(db, session_id)
    entry = f"[{utc_iso(utcnow())}] {notes}"
    session.notes = f"{session.notes}\n{entry}".strip()
    db.flush()
    return session


def mark_quality(db, session_id, sample_id, payload: SampleQuality):
    lock_collection(db)
    get_session(db, session_id)
    sample = db.scalar(
        select(CollectionSample).where(
            CollectionSample.session_id == session_id,
            CollectionSample.sample_id == sample_id,
        )
    )
    if sample is None:
        raise CollectionError("Sample not found in this session", 404)
    if payload.usable and (
        any(sensor["status"] == "fault" for sensor in sample.packet["pressureSensors"])
        or {"sensor_fault", "adc_fault"}.intersection(sample.packet["system"]["faults"])
    ):
        raise CollectionError("A sensor/ADC fault sample cannot be marked usable")
    sample.is_usable = payload.usable
    sample.quality_reason = payload.reason
    sample.quality_updated_at = utcnow()
    db.flush()
    return {
        "sample_id": sample_id,
        "usable": sample.is_usable,
        "reason": sample.quality_reason,
        "updated_at": utc_iso(sample.quality_updated_at),
    }


def csv_safe(value):
    # Notes and identifiers are free text; avoid spreadsheet formula execution.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_csv(db, session_id, usable_only=False):
    session = get_session(db, session_id)
    if session.ended_at is None:
        raise CollectionError("Stop the session before exporting a consistent CSV", 409)
    metadata = session_detail(db, session)
    samples = db.scalars(
        select(CollectionSample)
        .where(CollectionSample.session_id == session_id)
        .order_by(CollectionSample.sequence_number)
    ).all()
    # Defense against corrupted storage: revalidate every packet, including rows
    # omitted by usable_only, before producing a hardware-labelled export.
    for sample in samples:
        try:
            packet = V2TelemetryPacket.model_validate(sample.packet)
        except ValueError as exc:
            raise CollectionError(
                "Stored packet failed v2 validation; export refused", 409
            ) from exc
        if (
            packet.source != session.source
            or sample.source != session.source
            or packet.deviceId != session.device_id
            or packet.adc.model_dump() != session.sensor_configuration["adc"]
            or packet.bootId != session.boot_id
        ):
            raise CollectionError(
                "Stored packet provenance does not match session; export refused", 409
            )
        if (
            sample.sequence_number != packet.sequenceNumber
            or sample.timestamp_source != packet.timestampSource
            or utc_iso(sample.acquired_at) != utc_iso(packet.timestamp)
        ):
            raise CollectionError(
                "Stored packet timing/sequence does not match sample; export refused",
                409,
            )
        for index, sensor in enumerate(packet.pressureSensors, 1):
            if (
                getattr(sample, f"p{index}_raw") != sensor.raw
                or getattr(sample, f"p{index}_normalized") != sensor.normalized
            ):
                raise CollectionError(
                    "Stored sensor columns differ from validated packet; export refused",
                    409,
                )
        env = packet.temperature
        if (sample.temperature_celsius, sample.humidity_percent) != (
            env.celsius if env and env.available else None,
            env.humidityPercent if env and env.available else None,
        ):
            raise CollectionError(
                "Stored environment columns differ from validated packet; export refused",
                409,
            )
    columns = [
        "record_type",
        "session_id",
        "device_id",
        "source",
        "condition",
        "session_started_at",
        "session_ended_at",
        "acquisition_hz",
        "telemetry_hz",
        "sensor_configuration_json",
        "session_notes",
        "boot_id",
        "missing_sequence_ranges_json",
        "schema_version",
        "sample_id",
        "timestamp",
        "timestamp_source",
        "acquired_at",
        "received_at",
        "sequence_number",
        "out_of_order",
        "gap_before",
        "usable",
        "quality_reason",
        "quality_updated_at",
        *[
            f"p{i}_{field}"
            for i in range(1, 5)
            for field in ("raw", "normalized", "status")
        ],
        "temperature_celsius",
        "humidity_percent",
        "system_faults_json",
        "wifi_rssi",
        "packet_json",
    ]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    common = {
        "session_id": session_id,
        "device_id": session.device_id,
        "source": session.source,
        "condition": session.condition,
        "session_started_at": metadata["started_at"],
        "session_ended_at": metadata["ended_at"],
        **session.sampling_rate,
        "sensor_configuration_json": json.dumps(
            session.sensor_configuration, separators=(",", ":")
        ),
        "session_notes": session.notes,
        "boot_id": session.boot_id,
        "missing_sequence_ranges_json": json.dumps(metadata["missing_sequence_ranges"]),
        "schema_version": "2.0",
    }
    writer.writerow(
        {
            key: csv_safe(value)
            for key, value in {**common, "record_type": "session_metadata"}.items()
        }
    )
    for sample in samples:
        if usable_only and not sample.is_usable:
            continue
        row = {
            **common,
            "record_type": "sample",
            "sample_id": sample.sample_id,
            "timestamp": utc_iso(sample.timestamp),
            "timestamp_source": sample.timestamp_source,
            "acquired_at": utc_iso(sample.acquired_at),
            "received_at": utc_iso(sample.received_at),
            "sequence_number": sample.sequence_number,
            "out_of_order": sample.out_of_order,
            "gap_before": sample.gap_before,
            "usable": sample.is_usable,
            "quality_reason": sample.quality_reason,
            "quality_updated_at": utc_iso(sample.quality_updated_at),
            "temperature_celsius": sample.temperature_celsius,
            "humidity_percent": sample.humidity_percent,
            "system_faults_json": json.dumps(sample.packet["system"]["faults"]),
            "wifi_rssi": sample.packet["system"].get("wifiRssi"),
            "packet_json": json.dumps(sample.packet, separators=(",", ":")),
        }
        for index, sensor in enumerate(sample.packet["pressureSensors"], 1):
            row[f"p{index}_raw"] = getattr(sample, f"p{index}_raw")
            row[f"p{index}_normalized"] = getattr(sample, f"p{index}_normalized")
            row[f"p{index}_status"] = sensor["status"]
        writer.writerow({key: csv_safe(value) for key, value in row.items()})
    return output.getvalue(), session.source
