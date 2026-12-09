"""
Pytest configuration that isolates all automated tests into a temporary SQLite
database so the live demo database (backend/campus_energy.db) is never modified.
"""

import os
import tempfile
from pathlib import Path

_TEST_DB_DIR = tempfile.mkdtemp(prefix="campus_energy_pytest_")
_TEST_DB_PATH = Path(_TEST_DB_DIR) / "test_campus_energy.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"
