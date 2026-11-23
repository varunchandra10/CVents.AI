"""
connection.py — CVents.AI
SQLAlchemy Engine Factory with SQLite WAL Mode & Referential Integrity.
"""

from pathlib import Path
from typing import Any, Generator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from backend.core.logging import get_logger

logger = get_logger("database")


def apply_sqlite_pragmas(dbapi_connection: Any, connection_record: Any) -> None:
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


def get_engine(db_path: Path | None = None) -> Engine:
    """
    Creates and configures an SQLAlchemy Engine bound to the SQLite database.
    """
    if db_path is None:
        settings = get_settings()
        db_path = settings.db_path

    # Ensure parent directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite:///{db_path.resolve()}"

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    event.listen(engine, "connect", apply_sqlite_pragmas)
    return engine


def get_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Returns a thread-safe Session factory for the engine."""
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def check_db_health(engine: Engine) -> dict[str, Any]:
    """
    Validates database connectivity, WAL mode, foreign key enforcement, and table count.
    """
    with engine.connect() as conn:
        journal_mode = conn.execute(text("PRAGMA journal_mode;")).scalar()
        foreign_keys = conn.execute(text("PRAGMA foreign_keys;")).scalar()
        table_count = conn.execute(
            text("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        ).scalar()

        return {
            "status": "healthy",
            "journal_mode": journal_mode,
            "foreign_keys_enabled": bool(foreign_keys),
            "table_count": table_count,
        }
