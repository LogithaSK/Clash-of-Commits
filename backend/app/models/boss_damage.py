"""Boss damage record model.

Phase 7 needs idempotent boss damage. A dedicated record is the smallest safe
persistence addition: it stores exactly one row per quest that has dealt damage
and never modifies existing tables. The unique constraint on ``quest_id`` gives
database-level protection against repeated damage from the same quest.

This table stores game state only. It never contains or changes real financial
amounts, budgets, tokens, or XP.
"""

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class BossDamageRecord(Base, TimestampMixin):
    """A single, permanent record of damage dealt by a completed quest."""

    __tablename__ = "boss_damage_records"
    __table_args__ = (
        UniqueConstraint("quest_id", name="uq_boss_damage_quest"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    boss_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("spend_bosses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    quest_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("quests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    damage: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    remaining_hp: Mapped[int] = mapped_column(Integer, nullable=False)
    boss_status: Mapped[str] = mapped_column(String(20), nullable=False)
