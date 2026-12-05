"""Tests for database connectivity."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import AsyncSessionLocal, engine


@pytest.mark.asyncio
async def test_database_connectivity():
    """Verify a database session can be opened and a simple query executed."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1


@pytest.mark.asyncio
async def test_engine_created():
    """Verify the SQLAlchemy async engine is created."""
    assert engine is not None
    assert str(engine.url).startswith("sqlite+aiosqlite")
