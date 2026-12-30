"""SQLite-based HTTP response cache — replaces FileCache (11K JSON files).

Same interface as FileCache, but stores entries in a single SQLite file:
  - 1 file instead of 11K files → less inode overhead, faster cleanup
  - Atomic transactions
  - Easy to backup (single .db file)

Usage (drop-in replacement):
    from src.utils.sqlite_cache import get_sqlite_cache
    cache = get_sqlite_cache()
    data = cache.get("key")
    if data is None:
        data = fetch()
        cache.set("key", data, ttl=3600)
"""

import json, os, sqlite3, threading, time
from pathlib import Path
from typing import Optional

# ⭐ 2026-09-27（账本 `#131` 的残余）：本模块原来**没有 logger** ⇒ 全部失败路径只能静默。
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class SQLiteCache:
    """SQLite-backed cache with TTL. Thread-safe. Same API as FileCache."""

    def __init__(self, cache_dir: str | Path = "./data/cache", default_ttl: int = 3600):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.cache_dir / "cache.db"
        self.default_ttl = default_ttl
        self._lock = threading.RLock()

        # WAL mode for concurrent access
        # ⭐ 2026-09-27（账本 `#131` 的残余）：**加 `timeout=30`** ——
        #   ⚠ 原来没有等锁设置 ⇒ 本连接上的 `VACUUM`（`evict()`）在别人持锁时**立刻抛**，
        #   而它下面正是 `except sqlite3.Error: return 0` ⇒ ⛔ **静默吞掉** ⇒
        #   「从来没生效过而没人知道」（⭐ 台账 `#131` 逐字记的就是这个形状）。
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False, timeout=30)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS cache ("
            "  key TEXT PRIMARY KEY,"
            "  data TEXT NOT NULL,"
            "  cached_at REAL NOT NULL,"
            "  ttl INTEGER NOT NULL"
            ")"
        )
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_cached_at ON cache(cached_at)")
        self._conn.commit()

    def get(self, key: str) -> Optional[dict]:
        """Get cached value. Returns None if expired or missing."""
        with self._lock:
            try:
                row = self._conn.execute(
                    "SELECT data, cached_at, ttl FROM cache WHERE key=?", (key,)
                ).fetchone()
                if not row:
                    return None
                data_str, cached_at, ttl = row
                if time.time() - cached_at > ttl:
                    return None  # Expired
                return json.loads(data_str)
            except (json.JSONDecodeError, sqlite3.Error):
                return None

    def set(self, key: str, data: dict, ttl: Optional[int] = None) -> None:
        """Cache a value with TTL. Atomic via INSERT OR REPLACE."""
        with self._lock:
            try:
                self._conn.execute(
                    "INSERT OR REPLACE INTO cache(key, data, cached_at, ttl) VALUES(?,?,?,?)",
                    (key, json.dumps(data, ensure_ascii=False, default=str),
                     time.time(), ttl or self.default_ttl),
                )
                self._conn.commit()
            except sqlite3.Error:
                pass

    def delete(self, key: str) -> None:
        with self._lock:
            try:
                self._conn.execute("DELETE FROM cache WHERE key=?", (key,))
                self._conn.commit()
            except sqlite3.Error:
                pass

    def clear(self) -> int:
        """Clear all entries. Returns count removed."""
        with self._lock:
            try:
                count = self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
                self._conn.execute("DELETE FROM cache")
                self._conn.commit()
                return count
            except sqlite3.Error:
                return 0

    def cleanup_expired(self) -> int:
        """Remove all expired entries. Returns count removed."""
        with self._lock:
            try:
                cur = self._conn.execute(
                    "DELETE FROM cache WHERE cached_at + ttl < ?", (time.time(),)
                )
                self._conn.commit()
                return cur.rowcount
            except sqlite3.Error:
                return 0

    def evict_by_size(self, max_mb: int = 200) -> int:
        """Remove oldest entries until cache DB is under max_mb.

        ⚠⚠ **2026-09-26 修（账本 `#106` 子项②）：原来把「要【保留】的行数」当成了
        `DELETE ... LIMIT` 的「要【删】的行数」** ⇒ 逐字是：

            target_rows = int(COUNT(*) * (max_mb / db_size))   # ← 算的是【保留量】
            DELETE ... LIMIT max(1, target_rows)                # ← 当成了【删除量】

        ⭐ 后果（可算）：`db_size = 1.5 × max_mb` 时 `target_rows = 0.667 × count`
        ⇒ **一次删掉 66.7%**，而**该删的只有 33.3%** ⇒ ⚠ **超删 2 倍**，
        且**它是静默的** —— 返回的 `removed` 看起来完全合理。

        ⭐ 判据（守「要保留多少」还是「要删多少」）：**先把那个词说出来再写代码。**
        本行原来的名字 `target_rows` 两种读法都通，所以读的人不会发现 ——
        ⇒ 这次连同变量名一起改成 `to_delete`，让它**只有一种读法**。
        """
        with self._lock:
            try:
                db_size = self.db_path.stat().st_size / 1024 / 1024
                if db_size <= max_mb:
                    return 0
                count = self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
                # `keep_rows` = 按体积等比缩放后【应当保留】的行数
                #   （行大小近似均匀时，保留这个比例就能把库压到 max_mb 以下）
                keep_rows = int(count * (max_mb / max(db_size, 1)))
                # ⭐ 要删的是【总数 − 保留数】，⛔ 不是 keep_rows 本身
                to_delete = max(1, count - keep_rows)
                removed = self._conn.execute(
                    "DELETE FROM cache WHERE key IN ("
                    "SELECT key FROM cache ORDER BY cached_at ASC LIMIT ?"
                    ")", (to_delete,)
                ).rowcount
                self._conn.commit()
                self._conn.execute("VACUUM")  # Reclaim space
                return removed
            except sqlite3.Error as e:
                # ⭐ 2026-09-27（账本 `#131` 的残余）：**原为裸 `return 0`（静默）** ⇒
                #   ⚠ 「VACUUM/DELETE 没生效」与「本来就没有要清的」**不可区分**
                #   （⭐ 本仓老病：**静默失败比失败更坏**）。⚠ 仍然返回 0（⛔ 不抛：
                #   缓存清理失败不该把调用方带崩），⭐ 但**留痕**。
                logger.warning("cache evict 未完成（⛔ 原为静默 return 0）: %s", e)
                return 0

    def smart_cleanup(self, max_mb: int = 200) -> dict:
        """Combined cleanup: expire + evict."""
        expired = self.cleanup_expired()
        evicted = self.evict_by_size(max_mb)
        return {"expired": expired, "evicted": evicted}

    def stats(self) -> dict:
        """Return cache statistics."""
        with self._lock:
            try:
                count = self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
                db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
                return {
                    "entry_count": count,
                    "total_size_bytes": db_size,
                    "cache_dir": str(self.cache_dir),
                }
            except sqlite3.Error:
                return {"entry_count": 0, "total_size_bytes": 0, "cache_dir": str(self.cache_dir)}

    def close(self):
        with self._lock:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass


# Global instance
_sqlite_cache: Optional[SQLiteCache] = None
_sqlite_lock = threading.Lock()


def get_sqlite_cache(cache_dir: Optional[str] = None) -> SQLiteCache:
    """Get global SQLite cache instance (thread-safe singleton)."""
    global _sqlite_cache
    if _sqlite_cache is None:
        with _sqlite_lock:
            if _sqlite_cache is None:
                if cache_dir is None:
                    cache_dir = r"<EXCLUDED_DATA_ROOT>\cache"
                _sqlite_cache = SQLiteCache(cache_dir)
    return _sqlite_cache
