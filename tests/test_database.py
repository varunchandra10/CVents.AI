"""
test_database.py — CVents.AI
Unit and Integration Tests for Database Connection, Health Check, and Migrations.
Verifies Acceptance Gate 1.2 requirements.
"""

from pathlib import Path
from typing import Generator, Tuple
import uuid
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from backend.database.connection import get_engine, get_session, init_db
from backend.database.health import check_db_health, REQUIRED_CORE_TABLES
from backend.database.migrations.runner import MigrationRunner


@pytest.fixture
def test_db() -> Generator[Tuple[Engine, Path], None, None]:
    """Provides an isolated SQLite engine and database path inside the workspace."""
    unique_id = uuid.uuid4().hex[:8]
    db_file = Path(__file__).resolve().parent / f"_test_cvents_{unique_id}.db"

    engine = get_engine(db_file)
    yield engine, db_file

    # Dispose connection pool to release Windows file locks
    engine.dispose()

    # Clean up test database and temporary journal/WAL files
    for f in [db_file, db_file.with_name(db_file.name + "-wal"), db_file.with_name(db_file.name + "-shm")]:
        if f.exists():
            try:
                f.unlink()
            except OSError:
                pass


def test_migration_runner_applies_all(test_db: Tuple[Engine, Path]) -> None:
    """Verifies that MigrationRunner applies 001_initial.sql cleanly and records it."""
    engine, _ = test_db
    runner = MigrationRunner(engine)

    # Initial state: no applied migrations, 1 pending
    assert len(runner.get_applied_migrations()) == 0
    pending = runner.get_pending_migrations()
    assert len(pending) >= 1
    assert "001_initial" in [p.stem for p in pending]

    # Apply all migrations
    applied = runner.apply_all()
    assert "001_initial" in applied

    # Second run should be a no-op (idempotent)
    applied_again = runner.apply_all()
    assert len(applied_again) == 0


def test_check_db_health_returns_ok_with_all_tables(test_db: Tuple[Engine, Path]) -> None:
    """
    Acceptance Gate 1.2 Core Requirement:
    check_db_health() returns 'OK' with all 12 tables present.
    """
    engine, _ = test_db
    init_db(engine)

    health = check_db_health(engine)
    assert health.status == "OK"
    assert health.is_healthy is True
    assert health.foreign_keys_enabled is True
    assert health.journal_mode == "wal"
    assert len(health.missing_tables) == 0

    # Ensure all required tables are in tables_present
    for table_name in REQUIRED_CORE_TABLES:
        assert table_name in health.tables_present


def test_orphaned_evidence_node_raises_integrity_error(test_db: Tuple[Engine, Path]) -> None:
    """
    Acceptance Gate 1.2 Core Requirement:
    Attempting to insert an orphaned evidence_node with an invalid source_doc_id
    raises an IntegrityError (confirms FK enforcement).
    """
    engine, _ = test_db
    init_db(engine)

    with get_session(engine) as session:
        # Attempt to insert an evidence node pointing to a non-existent source document
        orphan_sql = text("""
            INSERT INTO evidence_nodes (
                id, source_doc_id, page_number, raw_excerpt, claim_type,
                confidence_score, verification_status
            ) VALUES (
                'EVI-2026-9999',
                'SRC-NONEXISTENT-9999',
                1,
                'Orphaned claim without source',
                'tool',
                0.90,
                'VERIFIED'
            );
        """)

        with pytest.raises(IntegrityError):
            session.execute(orphan_sql)
            session.commit()


def test_session_rollback_on_error(test_db: Tuple[Engine, Path]) -> None:
    """Verifies that get_session() rolls back transactions on unhandled exceptions."""
    engine, _ = test_db
    init_db(engine)

    try:
        with get_session(engine) as session:
            # Insert a valid source document
            session.execute(text("""
                INSERT INTO source_documents (
                    id, file_name, file_path, file_type, file_size_bytes, sha256_hash, ingestion_status
                ) VALUES (
                    'SRC-2026-0001', 'test.pdf', 'C:/test.pdf', 'pdf', 1024, 'dummyhash123', 'completed'
                );
            """))
            # Deliberately raise an exception before context manager exits
            raise RuntimeError("Deliberate failure to trigger rollback")
    except RuntimeError:
        pass

    # Verify that the insert was rolled back and table remains empty
    with get_session(engine) as session:
        count = session.execute(text("SELECT count(*) FROM source_documents;")).scalar()
        assert count == 0

