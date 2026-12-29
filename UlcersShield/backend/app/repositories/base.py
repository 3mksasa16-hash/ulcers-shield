from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


class Repository(Generic[ModelT]):
    def __init__(self, db: Session, model: type[ModelT]) -> None:
        self.db = db
        self.model = model

    def get(self, item_id: str) -> ModelT | None:
        return self.db.get(self.model, item_id)

    def add(self, item: ModelT) -> ModelT:
        self.db.add(item)
        return item
