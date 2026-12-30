"""Simple file-based HTTP response cache for API calls.

Reduces load on free data sources and speeds up repeated queries.
"""

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Optional


class FileCache:
    """Simple file-based cache with TTL support. Thread-safe.

    Usage:
        cache = FileCache("./data/cache")
        data = cache.get("key")
        if data is None:
            data = fetch_from_api()
            cache.set("key", data, ttl=3600)
    """

    def __init__(self, cache_dir: str | Path = "./data/cache", default_ttl: int = 3600):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.default_ttl = default_ttl  # seconds
        self._lock = threading.Lock()

    def _key_to_path(self, key: str) -> Path:
        """Convert a cache key to a filesystem path."""
        # Hash the key to avoid filesystem issues with special chars
        hashed = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{hashed}.json"

    def get(self, key: str) -> Optional[dict]:
        """Get a cached value. Returns None if expired or missing."""
        path = self._key_to_path(key)
        if not path.exists():
            return None

        with self._lock:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    entry = json.load(f)

                # Check TTL
                if time.time() - entry.get("_cached_at", 0) > entry.get("_ttl", self.default_ttl):
                    return None  # Expired; cleanup_expired() will handle deletion

                return entry.get("data")
            except (json.JSONDecodeError, KeyError, OSError):
                # Don't delete on parse error — preserve data for recovery
                return None

    def set(self, key: str, data: dict, ttl: Optional[int] = None) -> None:
        """Cache a value with TTL in seconds. Atomic write via temp file."""
        entry = {
            "data": data,
            "_cached_at": time.time(),
            "_ttl": ttl or self.default_ttl,
        }
        path = self._key_to_path(key)
        tmp_path = path.with_suffix(".tmp")
        with self._lock:
            # Atomic write: write to temp, then rename
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(entry, f, ensure_ascii=False, default=str)
            os.replace(tmp_path, path)

    def delete(self, key: str) -> None:
        """Remove a cached entry."""
        path = self._key_to_path(key)
        with self._lock:
            path.unlink(missing_ok=True)

    def clear(self) -> int:
        """Clear all cached entries. Returns count of removed files."""
        count = 0
        for f in self.cache_dir.glob("*.json"):
            f.unlink()
            count += 1
        return count

    def cleanup_expired(self) -> int:
        """Remove all expired entries. Returns count of removed files."""
        count = 0
        now = time.time()
        for f in self.cache_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    entry = json.load(fh)
                if now - entry.get("_cached_at", 0) > entry.get("_ttl", self.default_ttl):
                    f.unlink()
                    count += 1
            except (json.JSONDecodeError, OSError):
                f.unlink()
                count += 1
        return count

    def evict_by_size(self, max_mb: int = 200) -> int:
        """Remove oldest entries until cache is under max_mb.
        Called periodically to prevent unbounded growth. Returns count removed."""
        files = list(self.cache_dir.glob("*.json"))
        total_bytes = sum(f.stat().st_size for f in files)
        if total_bytes <= max_mb * 1024 * 1024:
            return 0
        # Sort by mtime (oldest first), remove until under limit
        files.sort(key=lambda f: f.stat().st_mtime)
        removed = 0
        for f in files:
            if total_bytes <= max_mb * 1024 * 1024:
                break
            try:
                sz = f.stat().st_size
                f.unlink()
                total_bytes -= sz
                removed += 1
            except OSError:
                continue
        return removed

    def smart_cleanup(self, max_mb: int = 200) -> dict:
        """Combined cleanup: expire + evict. Returns stats."""
        expired = self.cleanup_expired()
        evicted = self.evict_by_size(max_mb)
        return {"expired": expired, "evicted": evicted}

    def stats(self) -> dict:
        """Return cache statistics."""
        files = list(self.cache_dir.glob("*.json"))
        total_size = sum(f.stat().st_size for f in files)
        return {
            "entry_count": len(files),
            "total_size_bytes": total_size,
            "cache_dir": str(self.cache_dir),
        }


def _get_cache_dir() -> str:
    """Get cache directory — hardcoded to avoid SQLAlchemy engine block."""
    return r"<EXCLUDED_DATA_ROOT>\cache"


# Global instance
_cache: Optional[FileCache] = None
_cache_lock = threading.Lock()


def get_cache(cache_dir: Optional[str] = None):
    """Get the global cache instance (SQLite-backed, drop-in for FileCache).

    P1 optimization: SQLiteCache replaces FileCache (1 file vs 11K files).
    Same interface: get/set/delete/clear/cleanup_expired/smart_cleanup/stats.
    """
    from src.utils.sqlite_cache import get_sqlite_cache
    if cache_dir is None:
        cache_dir = _get_cache_dir()
    return get_sqlite_cache(cache_dir)
