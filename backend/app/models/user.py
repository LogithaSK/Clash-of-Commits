"""User domain model."""

from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class FinancialMode(str, PyEnum):
    BALANCED = "BALANCED"
    SAVER = "SAVER"
    SPLURGE = "SPLURGE"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    flex_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_mode: Mapped[str] = mapped_column(
        String(20), default=FinancialMode.BALANCED.value, nullable=False
    )

    transactions: Mapped[list["Transaction"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    budgets: Mapped[list["Budget"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    bosses: Mapped[list["SpendBoss"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    quests: Mapped[list["Quest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    token_ledger_entries: Mapped[list["TokenLedger"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
