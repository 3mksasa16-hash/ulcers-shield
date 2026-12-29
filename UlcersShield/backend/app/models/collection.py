"""Collection data are isolated from detection and saved ML datasets."""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.time import new_id, utcnow
from backend.app.db.session import Base


class CollectionSession(Base):
    __tablename__ = "collection_sessions"
    __table_args__ = (
        CheckConstraint(
            "source IN ('hardware', 'simulation')", name="ck_collection_session_source"
        ),
        CheckConstraint(
            "condition IN ('normal', 'elevated', 'high', 'prolonged', 'increasing', 'recovery')",
            name="ck_collection_condition",
        ),
        Index("ix_collection_sessions_device_started", "device_id", "started_at"),
    )
    session_id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=new_id
    )
    device_id: Mapped[str] = mapped_column(String(128), nullable=False)
    started_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    ended_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    condition: Mapped[str] = mapped_column(String(32), nullable=False)
    sampling_rate: Mapped[dict] = mapped_column(JSON, nullable=False)
    sensor_configuration: Mapped[dict] = mapped_column(JSON, nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    boot_id: Mapped[str | None] = mapped_column(String(128))
    highest_sequence: Mapped[int | None] = mapped_column(Integer)


class CollectionSample(Base):
    __tablename__ = "collection_samples"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "sequence_number", name="uq_collection_session_sequence"
        ),
        CheckConstraint("sequence_number >= 0", name="ck_collection_sequence"),
        CheckConstraint(
            "source IN ('hardware', 'simulation')", name="ck_collection_sample_source"
        ),
        *(
            CheckConstraint(
                f"p{i}_normalized IS NULL OR (p{i}_normalized >= 0 AND p{i}_normalized <= 1)",
                name=f"ck_collection_p{i}_normalized",
            )
            for i in range(1, 5)
        ),
        Index("ix_collection_samples_session_receipt", "session_id", "received_at"),
    )
    sample_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("collection_sessions.session_id"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[object] = mapped_column(DateTime(timezone=True), nullable=False)
    acquired_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[object] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    timestamp_source: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    out_of_order: Mapped[bool] = mapped_column(Boolean, nullable=False)
    gap_before: Mapped[int] = mapped_column(Integer, nullable=False)
    p1_raw: Mapped[int | None] = mapped_column(Integer)
    p2_raw: Mapped[int | None] = mapped_column(Integer)
    p3_raw: Mapped[int | None] = mapped_column(Integer)
    p4_raw: Mapped[int | None] = mapped_column(Integer)
    p1_normalized: Mapped[float | None] = mapped_column(Float)
    p2_normalized: Mapped[float | None] = mapped_column(Float)
    p3_normalized: Mapped[float | None] = mapped_column(Float)
    p4_normalized: Mapped[float | None] = mapped_column(Float)
    temperature_celsius: Mapped[float | None] = mapped_column(Float)
    humidity_percent: Mapped[float | None] = mapped_column(Float)
    is_usable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    quality_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    quality_updated_at: Mapped[object | None] = mapped_column(DateTime(timezone=True))
    packet: Mapped[dict] = mapped_column(JSON, nullable=False)
