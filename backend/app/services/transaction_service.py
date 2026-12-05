"""Transaction business service layer.

All money handling uses Decimal (never float) to avoid floating-point errors.
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional, Sequence

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.transaction import TransactionCreate, TransactionUpdate


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found.",
        )
    return user


async def _get_transaction_or_404(
    session: AsyncSession, transaction_id: int
) -> Transaction:
    result = await session.execute(
        select(Transaction).where(Transaction.id == transaction_id)
    )
    transaction = result.scalars().first()
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction with id {transaction_id} not found.",
        )
    return transaction


async def create_transaction(
    session: AsyncSession, transaction_in: TransactionCreate
) -> Transaction:
    """Create a new transaction for the given user."""
    await _get_user_or_404(session, transaction_in.user_id)

    transaction = Transaction(
        user_id=transaction_in.user_id,
        amount=transaction_in.amount,
        category=transaction_in.category,
        merchant=transaction_in.merchant,
        description=transaction_in.description,
        transaction_type=transaction_in.transaction_type,
    )
    session.add(transaction)
    try:
        await session.commit()
        await session.refresh(transaction)
    except Exception:
        await session.rollback()
        raise
    return transaction


async def get_transaction_by_id(
    session: AsyncSession, transaction_id: int, current_user_id: int
) -> Transaction:
    """Get a transaction by id, ensuring the requesting user owns it."""
    transaction = await _get_transaction_or_404(session, transaction_id)
    if transaction.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this transaction.",
        )
    return transaction


async def get_user_transactions(
    session: AsyncSession,
    user_id: int,
    category: Optional[str] = None,
    transaction_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[Sequence[Transaction], int]:
    """Get paginated, filtered transactions for a user."""
    await _get_user_or_404(session, user_id)

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be on or before end_date.",
        )

    statement = select(Transaction).where(Transaction.user_id == user_id)
    count_statement = select(func.count()).select_from(Transaction).where(
        Transaction.user_id == user_id
    )

    if category:
        statement = statement.where(Transaction.category == category)
        count_statement = count_statement.where(Transaction.category == category)
    if transaction_type:
        statement = statement.where(
            Transaction.transaction_type == transaction_type.upper()
        )
        count_statement = count_statement.where(
            Transaction.transaction_type == transaction_type.upper()
        )
    if start_date:
        statement = statement.where(Transaction.created_at >= start_date)
        count_statement = count_statement.where(Transaction.created_at >= start_date)
    if end_date:
        statement = statement.where(Transaction.created_at <= end_date)
        count_statement = count_statement.where(Transaction.created_at <= end_date)

    # Deterministic ordering for stable pagination.
    statement = statement.order_by(Transaction.created_at.desc(), Transaction.id.desc())

    max_page_size = 100
    if page_size > max_page_size:
        page_size = max_page_size
    if page < 1:
        page = 1
    offset = (page - 1) * page_size
    statement = statement.offset(offset).limit(page_size)

    result = await session.execute(statement)
    transactions = result.scalars().all()

    count_result = await session.execute(count_statement)
    total = count_result.scalar_one()

    return transactions, total


async def update_transaction(
    session: AsyncSession,
    transaction_id: int,
    transaction_in: TransactionUpdate,
    current_user_id: int,
) -> Transaction:
    """Update an existing transaction, ensuring ownership."""
    transaction = await _get_transaction_or_404(session, transaction_id)
    if transaction.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this transaction.",
        )

    update_data = transaction_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(transaction, field, value)

    try:
        await session.commit()
        await session.refresh(transaction)
    except Exception:
        await session.rollback()
        raise
    return transaction


async def delete_transaction(
    session: AsyncSession, transaction_id: int, current_user_id: int
) -> None:
    """Delete a transaction, ensuring ownership."""
    transaction = await _get_transaction_or_404(session, transaction_id)
    if transaction.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this transaction.",
        )

    try:
        await session.delete(transaction)
        await session.commit()
    except Exception:
        await session.rollback()
        raise


async def get_transaction_summary(session: AsyncSession, user_id: int) -> dict:
    """Compute income/expense summary and category-wise expense totals."""
    await _get_user_or_404(session, user_id)

    income_result = await session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "INCOME",
        )
    )
    total_income: Decimal = income_result.scalar_one() or Decimal("0")

    expense_result = await session.execute(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "EXPENSE",
        )
    )
    total_expenses: Decimal = expense_result.scalar_one() or Decimal("0")

    count_result = await session.execute(
        select(func.count(Transaction.id)).where(Transaction.user_id == user_id)
    )
    transaction_count: int = count_result.scalar_one()

    # Category-wise expense totals.
    category_result = await session.execute(
        select(
            Transaction.category,
            func.coalesce(func.sum(Transaction.amount), 0),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_type == "EXPENSE",
        )
        .group_by(Transaction.category)
    )
    category_breakdown: dict[str, Decimal] = {
        category: (amount or Decimal("0"))
        for category, amount in category_result.all()
    }

    return {
        "user_id": user_id,
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_balance": total_income - total_expenses,
        "transaction_count": transaction_count,
        "category_breakdown": category_breakdown,
    }
