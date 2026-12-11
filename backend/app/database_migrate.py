"""Run Alembic migrations on application startup."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def run_migrations() -> bool:
    """Apply pending Alembic revisions. Returns True on success."""
    try:
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=str(BACKEND_DIR),
            capture_output=True,
            text=True,
            timeout=180,
        )
        if result.returncode != 0:
            logger.warning("Alembic upgrade failed: %s", result.stderr or result.stdout)
            return False
        logger.info("Alembic migrations applied successfully")
        return True
    except FileNotFoundError:
        logger.warning("Alembic CLI not found; skipping migrations")
        return False
    except Exception as exc:
        logger.warning("Could not run alembic migrations: %s", exc)
        return False
