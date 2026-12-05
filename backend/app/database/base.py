"""SQLAlchemy declarative base and shared mixins for all domain models."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, declared_attr, Mapped, mapped_column


class TimestampMixin:
    """Mixin that adds timezone-aware UTC created_at and updated_at columns."""

    @declared_attr
    def created_at(cls) -> Mapped[datetime]:
        return mapped_column(
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
        )

    @declared_attr
    def updated_at(cls) -> Mapped[datetime]:
        return mapped_column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
        )


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.0 ORM models."""

    type_annotation_map = {
        datetime: DateTime(timezone=True),
    }
