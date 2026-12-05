"""Tests for FastAPI initialization and the health endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app


@pytest.mark.asyncio
async def test_fastapi_initialization():
    """Verify the FastAPI app is initialized with correct title and version."""
    assert app.title == "AuraRupee API"
    assert app.version == "1.0.0"


@pytest.mark.asyncio
async def test_health_endpoint():
    """Verify GET /api/v1/health returns the expected payload."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["application"] == "AuraRupee"
    assert data["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_settings_loaded_from_env():
    """Verify centralized configuration loads expected defaults."""
    assert settings.APP_TITLE == "AuraRupee API"
    assert settings.APP_VERSION == "1.0.0"
