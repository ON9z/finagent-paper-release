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
_engine_path: Optional[str] = None
# 可重入锁：get_session() 会在持锁时调用 get_engine()（内部再次加锁），
# 用 RLock 避免同线程重入导致的死锁。
_engine_lock = threading.RLock()
_SessionLocal: Optional[sessionmaker] = None


def _default_db_path() -> str:
    """Default database path: ``<system.data_root>/database/market_data.db`` from config.

    Resolved through ``src.utils.config_loader.get_data_dir()`` (which reads
    ``system.data_root`` from config/default.yaml, then FINAGENT_DATA_DIR, then a
    project-relative ``data/``).  It must NOT be a hard-coded placeholder path —
    otherwise editing config/default.yaml has no effect on the DB location.
    """
    try:
        from src.utils.config_loader import get_data_dir
        base = Path(get_data_dir())
        if "<EXCLUDED_DATA_ROOT>" in str(base):
            # The shipped config keeps a redacted placeholder until the user edits
            # system.data_root; treat it as unset instead of creating a literal folder.
            env = os.environ.get("FINAGENT_DATA_DIR")
            base = Path(env) if env else (Path.cwd() / "data")
        return str(base / "database" / "market_data.db")
    except Exception:
        return str(Path.cwd() / "data" / "database" / "market_data.db")


def get_engine(db_path: Optional[str] = None, echo: bool = False) -> Engine:
    """Get or create the SQLAlchemy Engine (thread-safe, NullPool).

    If ``db_path`` is given and differs from the cached engine's path, the old
    engine is disposed and a new one created (so tests / callers can point at a
    temporary database without restarting the process).

    Returns:
        SQLAlchemy Engine instance.
    """
    global _engine, _engine_path, _SessionLocal

    if db_path is None:
        db_path = _default_db_path()
    db_path = str(db_path)

    with _engine_lock:
        if _engine is not None and _engine_path == db_path:
            return _engine
        if _engine is not None:
            try:
                _engine.dispose()
            except Exception:
                pass
            _engine = None
            _SessionLocal = None

        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{db_path}"

        _engine = create_engine(
            db_url,
            echo=echo,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,  # One connection per thread — no blocking
        )
        _engine_path = db_path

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
        path = _engine_path or _default_db_path()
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


# ── Schema init / drop / backup (used by `finagent db init|backup`) ─────────
def init_db(db_path: Optional[str] = None) -> Engine:
    """Create all tables from the SQLAlchemy models (schema only, no data)."""
    engine = get_engine(db_path)
    from .models import Base  # noqa: F401  (import registers all tables on Base.metadata)
    Base.metadata.create_all(bind=engine)
    return engine


def drop_db(db_path: Optional[str] = None) -> None:
    """Drop all tables for the database and (for SQLite) remove the file and sidecars."""
    global _engine, _engine_path, _SessionLocal

    with _engine_lock:
        target = str(db_path) if db_path is not None else (_engine_path or _default_db_path())
        if _engine is not None and (db_path is None or _engine_path == target):
            try:
                from .models import Base
                Base.metadata.drop_all(bind=_engine)
            except Exception:
                pass
            try:
                _engine.dispose()
            except Exception:
                pass
            _engine = None
            _engine_path = None
            _SessionLocal = None

    p = Path(target)
    for suffix in ("", "-wal", "-shm"):
        f = Path(str(p) + suffix)
        if f.exists():
            try:
                f.unlink()
            except OSError:
                pass


def backup_db(output: str, db_path: Optional[str] = None) -> str:
    """Consistent SQLite online backup of the active database to ``output``.

    Source: ``db_path`` if given, else the path of the currently active engine
    (e.g. one opened with ``--path``), else the configured default database.
    Raises FileNotFoundError if the source database does not exist yet.
    """
    try:
        if db_path is not None:
            src_path = get_engine(db_path).url.database
        elif _engine_path:
            src_path = _engine_path
        else:
            src_path = get_engine().url.database
    except Exception:
        src_path = _engine_path
    if not src_path or not os.path.exists(src_path):
        raise FileNotFoundError(
            f"source database not found: {src_path!r} — run `finagent db init` and fetch data first")

    import sqlite3
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(src_path)
    try:
        dst = sqlite3.connect(str(out))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return str(out)
