"""
runner.py — CVents.AI
Lightweight SQLite Migration Runner.

Applies ordered *.sql migration scripts within database transactions
and tracks applied versions in a schema_migrations table.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Tuple

from sqlalchemy import Engine, text

from backend.core.exceptions import DBError
from backend.core.logging import get_logger

logger = get_logger("migrations")

MIGRATIONS_DIR = Path(__file__).resolve().parent

CREATE_MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    applied_at DATETIME NOT NULL,
    checksum TEXT NOT NULL
);
"""


class MigrationRunner:
    """
    Manages and applies ordered SQL migrations to the SQLite database.
    """

    def __init__(self, engine: Engine, migrations_dir: Path | None = None) -> None:
        self.engine = engine
        self.migrations_dir = migrations_dir or MIGRATIONS_DIR
        self._init_migrations_table()

    def _init_migrations_table(self) -> None:
        """Ensures the migration tracking table exists."""
        with self.engine.begin() as conn:
            conn.execute(text(CREATE_MIGRATIONS_TABLE_SQL))

    def get_applied_migrations(self) -> List[str]:
        """Returns list of already applied migration version strings."""
        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT version FROM schema_migrations ORDER BY version ASC;")
            ).fetchall()
            return [row[0] for row in rows]

    def get_pending_migrations(self) -> List[Path]:
        """Discovers unapplied *.sql files sorted alphabetically."""
        applied = set(self.get_applied_migrations())
        all_files = sorted(self.migrations_dir.glob("*.sql"))
        return [f for f in all_files if f.stem not in applied]

    def compute_checksum(self, file_path: Path) -> str:
        """Computes SHA-256 checksum of the migration file."""
        content = file_path.read_bytes()
        return hashlib.sha256(content).hexdigest()

    def apply_migration(self, file_path: Path) -> None:
        """Applies a single migration file within a single transaction."""
        version = file_path.stem
        checksum = self.compute_checksum(file_path)
        logger.info("Applying migration: %s", file_path.name)

        sql_content = file_path.read_text(encoding="utf-8")

        try:
            # Use raw connection executescript for multiple statements & DDL triggers
            raw_conn = self.engine.raw_connection()
            try:
                cursor = raw_conn.cursor()
                cursor.executescript(sql_content)
                cursor.execute(
                    """
                    INSERT INTO schema_migrations (version, filename, applied_at, checksum)
                    VALUES (?, ?, ?, ?);
                    """,
                    (version, file_path.name, datetime.now(timezone.utc).isoformat(), checksum),
                )
                raw_conn.commit()
                cursor.close()
            finally:
                raw_conn.close()

            logger.info("Successfully applied migration %s (%s)", version, file_path.name)
        except Exception as exc:
            logger.error("Failed to apply migration %s: %s", version, exc)
            raise DBError(
                f"Migration {file_path.name} failed: {exc}",
                code="MIGRATION_FAILED",
            ) from exc

    def apply_all(self) -> List[str]:
        """Applies all pending migrations in order. Returns list of applied versions."""
        pending = self.get_pending_migrations()
        if not pending:
            logger.info("Database is up to date. No pending migrations.")
            return []

        applied_versions: List[str] = []
        for migration_file in pending:
            self.apply_migration(migration_file)
            applied_versions.append(migration_file.stem)

        return applied_versions
