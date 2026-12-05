"""Pytest configuration: separate test database.

Forces a test DATABASE_URL before any app module imports settings/connection,
so tests never touch the development database file.
"""

import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_aurarupee.db"
os.environ["ENVIRONMENT"] = "test"
