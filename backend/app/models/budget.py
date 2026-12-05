"""Budget domain model."""

from decimal import Decimal

from sqlalchemy import DECIMAL, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class Budget(Base, TimestampMixin):
    __tablename__ = "budgets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    daily_limit: Mapped[Decimal] = mapped_column(DECIMAL(12, 2), nullable=True)
    weekly_limit: Mapped[Decimal] = mapped_column(DECIMAL(12, 2), nullable=True)
    monthly_limit: Mapped[Decimal] = mapped_column(DECIMAL(12, 2), nullable=True)

    user: Mapped["User"] = relationship(back_populates="budgets")
