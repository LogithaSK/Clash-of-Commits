"""SpendBoss domain model."""

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class BossStatus(str, __import__("enum").Enum):
    ACTIVE = "ACTIVE"
    DEFEATED = "DEFEATED"


class SpendBoss(Base, TimestampMixin):
    __tablename__ = "spend_bosses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    max_hp: Mapped[int] = mapped_column(Integer, nullable=False)
    current_hp: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=BossStatus.ACTIVE.value, nullable=False)

    user: Mapped["User"] = relationship(back_populates="bosses")
    quests: Mapped[list["Quest"]] = relationship(
        back_populates="boss", cascade="all, delete-orphan"
    )
