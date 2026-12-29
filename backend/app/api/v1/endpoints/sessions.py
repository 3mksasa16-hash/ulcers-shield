from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models import CollectionSample, CollectionSession
from backend.app.schemas.collection import (
    SampleQuality,
    SessionCreate,
    SessionNote,
    V2TelemetryPacket,
)
from backend.app.services import collection_service as collection

router = APIRouter(prefix="/sessions", tags=["Controlled session collection"])
DbSession = Annotated[Session, Depends(get_db)]


def transact(db, action):
    try:
        result = action()
        db.commit()
        return result
    except collection.CollectionError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Collection conflict; sequenceNumber must be unique within a session",
        ) from exc


@router.post("", status_code=201)
def start(payload: SessionCreate, db: DbSession):
    return transact(
        db,
        lambda: collection.session_detail(db, collection.create_session(db, payload)),
    )


@router.get("")
def list_sessions(
    db: DbSession,
    source: str | None = Query(default=None, pattern="^(hardware|simulation)$"),
    device_id: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
):
    query = (
        select(CollectionSession)
        .order_by(CollectionSession.started_at.desc())
        .limit(limit)
    )
    if source:
        query = query.where(CollectionSession.source == source)
    if device_id:
        query = query.where(CollectionSession.device_id == device_id)
    return [collection.session_detail(db, session) for session in db.scalars(query)]


@router.get("/{session_id}")
def detail(session_id: str, db: DbSession):
    return transact(
        db,
        lambda: collection.session_detail(db, collection.get_session(db, session_id)),
    )


@router.post("/{session_id}/samples")
def collect(session_id: str, packet: V2TelemetryPacket, db: DbSession):
    return transact(db, lambda: collection.ingest_sample(db, session_id, packet))


@router.get("/{session_id}/samples")
def samples(
    session_id: str,
    db: DbSession,
    after_sequence: int = Query(-1, ge=-1),
    limit: int = Query(200, ge=1, le=1000),
):
    def read():
        collection.get_session(db, session_id)
        rows = db.scalars(
            select(CollectionSample)
            .where(
                CollectionSample.session_id == session_id,
                CollectionSample.sequence_number > after_sequence,
            )
            .order_by(CollectionSample.sequence_number)
            .limit(limit)
        ).all()
        return [
            {
                "sample_id": row.sample_id,
                "sequence_number": row.sequence_number,
                "timestamp": collection.utc_iso(row.timestamp),
                "received_at": collection.utc_iso(row.received_at),
                "out_of_order": row.out_of_order,
                "gap_before": row.gap_before,
                "usable": row.is_usable,
                "quality_reason": row.quality_reason,
                "packet": row.packet,
            }
            for row in rows
        ]

    return transact(db, read)


@router.post("/{session_id}/stop")
def stop(session_id: str, db: DbSession):
    return transact(
        db,
        lambda: collection.session_detail(db, collection.stop_session(db, session_id)),
    )


@router.post("/{session_id}/notes")
def note(session_id: str, payload: SessionNote, db: DbSession):
    return transact(
        db,
        lambda: collection.session_detail(
            db, collection.append_note(db, session_id, payload.notes)
        ),
    )


@router.patch("/{session_id}/samples/{sample_id}/quality")
def quality(session_id: str, sample_id: str, payload: SampleQuality, db: DbSession):
    return transact(
        db, lambda: collection.mark_quality(db, session_id, sample_id, payload)
    )


@router.get("/{session_id}/export.csv", response_class=Response)
def export(session_id: str, db: DbSession, usable_only: bool = False):
    content, source = transact(
        db, lambda: collection.export_csv(db, session_id, usable_only)
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{source}-session-{session_id}.csv"'
        },
    )
