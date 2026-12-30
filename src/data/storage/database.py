"""Database engine and session management for SQLite/SQLAlchemy.

Uses NullPool to prevent background-thread blocking — each thread gets
its own SQLite connection instead of waiting for the shared pool.
"""

import os
import threading
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

_engine: Optional[Engine] = None
# 可重入锁：get_session() 会在持锁时调用 get_engine()（内部再次加锁），
# 用 RLock 避免同线程重入导致的死锁。
_engine_lock = threading.RLock()
_SessionLocal: Optional[sessionmaker] = None


def get_engine(db_path: Optional[str] = None, echo: bool = False) -> Engine:
    """Get or create the SQLAlchemy Engine (thread-safe, NullPool).

    Returns:
        SQLAlchemy Engine instance.
    """
    global _engine

    if _engine is not None:
        return _engine

    with _engine_lock:
        if _engine is not None:  # Double-check
            return _engine

        if db_path is None:
            db_path = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{db_path}"

        _engine = create_engine(
            db_url,
            echo=echo,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,  # One connection per thread — no blocking
        )

        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()

    return _engine


def get_session(retries: int = 3) -> Session:
    """Get a new SQLAlchemy session with connection retry.

    Returns session or raises after exhausting retries.
    """
    global _SessionLocal
    import time as _time

    if _SessionLocal is None:
        with _engine_lock:
            if _SessionLocal is None:
                engine = get_engine()
                _SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    last_err = None
    for attempt in range(retries):
        try:
            return _SessionLocal()
        except Exception as e:
            last_err = e
            if attempt < retries - 1:
                _time.sleep(5)
    raise last_err or RuntimeError("Failed to create session")


def get_db_stats() -> dict:
    """Return database statistics (per-table row counts).

    Callers (``data status`` / ``db status``) iterate the ``tables`` dict, so it
    must be populated here. Previously only ``table_count`` (an int) was returned,
    which made both commands render an empty "Table Row Counts" table.
    """
    import sqlite3
    try:
        path = get_engine().url.database
        if path and os.path.exists(path):
            size_mb = round(os.path.getsize(path) / (1024 * 1024), 2)
        else:
            size_mb = 0
        tables = {}
        if path and os.path.exists(path):
            conn = sqlite3.connect(path)
            try:
                names = [r[0] for r in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
                for name in names:
                    try:
                        tables[name] = conn.execute(
                            f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                    except Exception:
                        tables[name] = -1
            finally:
                conn.close()
        return {
            "file_size_mb": size_mb,
            "table_count": len(tables),
            "tables": tables,
            "database_path": path or "",
        }
    except Exception:
        return {"file_size_mb": 0, "table_count": 0, "tables": {}, "database_path": ""}
