"""Temporary demo identity resolution.

WARNING: the ``X-User-Id`` header is a **demo-only stand-in for
authentication**. It is not secure: any caller can claim any user id. This
module isolates that temporary mechanism behind a single dependency so it can
later be replaced by demo authentication or JWT verification without rewriting
budget business logic. Do not describe endpoints using it as authenticated.
"""

from typing import Annotated, Optional

from fastapi import Header, HTTPException, status

DEMO_IDENTITY_HEADER = "X-User-Id"


async def get_current_user_id(
    x_user_id: Annotated[Optional[str], Header()] = None,
) -> int:
    """Resolve the demo caller identity from the ``X-User-Id`` header."""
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


def ensure_same_user(
    claimed_user_id: int,
    current_user_id: int,
    *,
    action: str = "access",
) -> None:
    """Reject requests that claim a different user than the demo identity.

    ``action`` is only used to build a readable error message, for example
    ``"create budgets for"`` produces "Cannot create budgets for another user."
    """
    if claimed_user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Cannot {action} another user.",
        )
