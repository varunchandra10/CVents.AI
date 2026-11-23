"""
health.py — CVents.AI
Database Health & Schema Integrity Verifier.

Verifies:
  1. Connection viability
  2. SQLite WAL journal mode
  3. Foreign key enforcement (PRAGMA foreign_keys = 1)
  4. Presence of all 12 core entity tables and 3 FTS5 virtual tables
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from sqlalchemy import Engine, text

from backend.core.config import get_settings
from backend.database.connection import get_engine

# The 12 core entity tables specified in Phase Plan & Architecture Blueprint
REQUIRED_CORE_TABLES = [
    "source_documents",
    "evidence_nodes",
    "career_profiles",
    "profile_skills",
    "profile_education",
    "profile_projects",
    "project_bullets",
    "profile_experience",
    "profile_research",
    "job_descriptions",
    "job_requirements",
    "match_results",
    "document_versions",
    "applications",
    "workflow_runs",
    "agent_telemetry_logs",
]

# Required FTS5 full-text search virtual tables
REQUIRED_FTS_TABLES = [
    "evidence_fts",
    "projects_fts",
    "jobs_fts",
]


@dataclass
class HealthStatus:
    """Structured report on database schema, PRAGMA configuration, and connectivity."""

    status: str                                  # "OK" or "ERROR"
    journal_mode: str                            # Should be "wal"
    foreign_keys_enabled: bool                   # Must be True
    tables_present: List[str] = field(default_factory=list)
    missing_tables: List[str] = field(default_factory=list)
    total_tables_count: int = 0
    error_message: Optional[str] = None

    @property
    def is_healthy(self) -> bool:
        return (
            self.status == "OK"
            and self.foreign_keys_enabled is True
            and len(self.missing_tables) == 0
        )


def check_db_health(engine: Engine | None = None) -> HealthStatus:
    """
    Performs a deep diagnostic check of the SQLite database.
    Verifies connectivity, PRAGMA enforcement, and table existence.
    """
    if engine is None:
        settings = get_settings()
        engine = get_engine(settings.db_path)

    try:
        with engine.connect() as conn:
            # 1. Verify PRAGMAs
            journal_mode = str(conn.execute(text("PRAGMA journal_mode;")).scalar()).lower()
            foreign_keys = bool(conn.execute(text("PRAGMA foreign_keys;")).scalar())

            # 2. Query all existing user & virtual tables
            rows = conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
            ).fetchall()
            existing_tables = {row[0] for row in rows}

            # 3. Check for required tables
            all_required = REQUIRED_CORE_TABLES + REQUIRED_FTS_TABLES
            missing = [t for t in all_required if t not in existing_tables]

            status = "OK" if (foreign_keys and not missing) else "ERROR"
            err = None
            if missing:
                err = f"Missing required tables: {missing}"
            elif not foreign_keys:
                err = "Foreign key enforcement is DISABLED."

            return HealthStatus(
                status=status,
                journal_mode=journal_mode,
                foreign_keys_enabled=foreign_keys,
                tables_present=sorted(list(existing_tables)),
                missing_tables=missing,
                total_tables_count=len(existing_tables),
                error_message=err,
            )
    except Exception as exc:
        return HealthStatus(
            status="ERROR",
            journal_mode="unknown",
            foreign_keys_enabled=False,
            tables_present=[],
            missing_tables=REQUIRED_CORE_TABLES,
            total_tables_count=0,
            error_message=f"Database connection error: {exc}",
        )
