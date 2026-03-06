from __future__ import annotations
import os
import tempfile

import aiosqlite
import pytest

from db.models import init_db


@pytest.fixture
def tmp_db_path(tmp_path):
    """Return a path to a temporary SQLite database."""
    return str(tmp_path / "test.db")


@pytest.fixture
async def db(tmp_db_path):
    """Provide an initialized async SQLite connection for testing."""
    await init_db(tmp_db_path)
    conn = await aiosqlite.connect(tmp_db_path)
    yield conn
    await conn.close()
