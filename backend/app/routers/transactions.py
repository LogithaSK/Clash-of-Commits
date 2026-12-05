"""Transaction API router."""

from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionSummaryResponse,
    TransactionUpdate,
)
from app.services.transaction_service import (
    create_transaction,
    delete_transaction,
    get_transaction_by_id,
    get_transaction_summary,
    get_user_transactions,
    update_transaction,
)

router = APIRouter(prefix="/api/v1/transactions", tags=["transactions"])


async def get_current_user_id(x_user_id: Annotated[Optional[str], Header()] = None) -> int:
    """Resolve the current user id from the X-User-Id request header.

    A full authentication system is out of scope for this phase; the header
    acts as the caller identity. Required for endpoints that mutate or read a
    specific user's transactions.
    """
    if x_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-User-Id header is required.",
        )
    try:
        return int(x_user_id)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-User-Id must be a valid integer.",
        )


@router.post(
    "/",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a transaction",
)
async def create_transaction_endpoint(
    transaction_in: TransactionCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Create a new transaction. The request body user_id must match the caller."""
    if transaction_in.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create transactions for another user.",
        )
    return await create_transaction(session, transaction_in)


@router.get(
    "/",
    response_model=TransactionListResponse,
    summary="List transactions with filtering and pagination",
)
async def list_transactions_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    user_id: Optional[int] = Query(
        None, description="Filter by user id (defaults to caller)."
    ),
    category: Optional[str] = Query(None, description="Filter by category."),
    transaction_type: Optional[str] = Query(
        None, description="Filter by INCOME or EXPENSE."
    ),
    start_date: Optional[datetime] = Query(
        None, description="Filter transactions on/after this datetime (ISO 8601)."
    ),
    end_date: Optional[datetime] = Query(
        None, description="Filter transactions on/before this datetime (ISO 8601)."
    ),
    page: int = Query(1, ge=1, description="Page number."),
    page_size: int = Query(20, ge=1, description="Items per page (max 100)."),
):
    """List the current user's transactions with optional filters and pagination."""
    target_user_id = user_id if user_id is not None else current_user_id
    if target_user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot list another user's transactions.",
        )

    transactions, total = await get_user_transactions(
        session,
        user_id=target_user_id,
        category=category,
        transaction_type=transaction_type,
        start_date=start_date,
        end_date=end_date,
        page=page,
        page_size=page_size,
    )

    return {
        "transactions": transactions,
        "total": total,
        "page": page,
        "page_size": min(page_size, 100),
    }


@router.get(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Get a transaction by id",
)
async def get_transaction_endpoint(
    transaction_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Get a single transaction if the caller owns it."""
    return await get_transaction_by_id(session, transaction_id, current_user_id)


@router.put(
    "/{transaction_id}",
    response_model=TransactionResponse,
    summary="Update a transaction",
)
async def update_transaction_endpoint(
    transaction_id: int,
    transaction_in: TransactionUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Update a transaction if the caller owns it."""
    return await update_transaction(
        session, transaction_id, transaction_in, current_user_id
    )


@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a transaction",
)
async def delete_transaction_endpoint(
    transaction_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Delete a transaction if the caller owns it."""
    await delete_transaction(session, transaction_id, current_user_id)
    return None


@router.get(
    "/summary/{user_id}",
    response_model=TransactionSummaryResponse,
    summary="Get transaction summary for a user",
)
async def get_transaction_summary_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Get income/expense summary and category-wise expense breakdown."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's summary.",
        )
    return await get_transaction_summary(session, user_id)
