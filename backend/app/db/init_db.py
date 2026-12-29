from __future__ import annotations

from backend.app.db.session import Base, engine
from backend.app.models import entities  # noqa: F401


def create_db() -> None:
    Base.metadata.create_all(bind=engine)
