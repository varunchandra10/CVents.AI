"""
connection.py — CVents.AI
SQLAlchemy Engine Factory with SQLite WAL Mode & Referential Integrity.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from backend.core.logging import get_logger

logger = get_logger("database")


def apply_pragmas(dbapi_connection: Any, connection_record: Any = None) -> None:
    """
    Enforces critical SQLite production PRAGMAs on every raw DBAPI connection.
    - WAL Mode: High-concurrency readers do not block writers.
    - Foreign Keys: Enforces relational integrity on DELETE / UPDATE.
    - Synchronous Normal: Balances durability with write performance.
    - Temp Store & Cache: Enhances memory throughput for FTS5 queries.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA foreign_keys = ON;")
    cursor.execute("PRAGMA synchronous = NORMAL;")
    cursor.execute("PRAGMA temp_store = MEMORY;")
    cursor.execute("PRAGMA cache_size = -32000;")  # ~32 MB page cache
    cursor.close()


def get_engine(db_path: Path | str | None = None) -> Engine:
    """
    Creates and configures an SQLAlchemy Engine bound to the SQLite database.
    """
    if db_path is None:
        settings = get_settings()
        db_path = settings.db_path

    path_obj = Path(db_path).resolve()
    # Ensure parent directory exists
    path_obj.parent.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{path_obj}"

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    event.listen(engine, "connect", apply_pragmas)
    return engine


def get_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Returns a thread-safe Session factory for the engine."""
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


@contextmanager
def get_session(engine: Engine | None = None) -> Generator[Session, None, None]:
    """
    Context manager that yields an SQLAlchemy Session with automatic commit/rollback.
    """
    if engine is None:
        engine = get_engine()

    factory = get_session_factory(engine)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(engine: Engine | None = None) -> None:
    """
    Initializes the database by running all pending migrations.
    """
    from backend.database.migrations.runner import MigrationRunner

    if engine is None:
        engine = get_engine()

    runner = MigrationRunner(engine)
    applied = runner.apply_all()
    if applied:
        logger.info("Database initialized. Applied migrations: %s", applied)
    else:
        logger.info("Database already initialized and up to date.")
