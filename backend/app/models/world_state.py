"""Persisted AuraRupee world/game state domain model."""

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class UserWorldState(Base, TimestampMixin):
    """Stores the full RPG/UI state snapshot for a user in SQLite."""

    __tablename__ = "user_world_states"

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    state_json: Mapped[str] = mapped_column(Text, nullable=False)
