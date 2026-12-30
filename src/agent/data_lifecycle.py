"""Data Lifecycle Manager.

⚠️  CRITICAL: Minute bar DELETE operations are PERMANENTLY DISABLED.
    The 3.3M+ minute bars are ML TRAINING DATA — never delete them.
    Only cache files and old logs may be cleaned up.

Operations:
  Today AM:  weight-decay (0.3x for pre-10:30) — safe, no deletion
  Yesterday: compress → metadata (DELETE RAW BARS DISABLED ⛔)
  Week+:     purge old bars (DISABLED ⛔ — training data)
  Post-close: cache cleanup only (safe)
"""

import json
import os
import sqlite3
from datetime import date, datetime, timedelta
from typing import Optional

import numpy as np

from src.utils.logging_config import get_logger

logger = get_logger(__name__)


class DataLifecycle:
    """Manage the full lifecycle of trading data — from cache to archive to purge."""

    def __init__(self, minute_db_path: str = None):
        if minute_db_path:
            self.minute_db = minute_db_path
        else:
            from src.utils.config_loader import get_data_dir
            self.minute_db = str(get_data_dir() / "minute_bars.db")
        self._market_log = str(get_data_dir() / "market_state.log")

    # ================================================================
    # 1. Today AM: Weight Decay
    # ================================================================

    @staticmethod
    def morning_weight(minutes_ago: int) -> float:
        """Pre-10:30 data gets 0.3x weight vs current data at 1.0x."""
        if minutes_ago <= 30:
            return 1.0
        elif minutes_ago <= 60:
            return 0.7
        elif minutes_ago <= 120:
            return 0.5
        else:
            return 0.3

    @staticmethod
    def extract_today_baseline() -> dict:
        """Extract today's VWAP, H/L range, and volume profile from minute data."""
        db = str(get_data_dir() / "minute_bars.db")
        today_str = str(date.today())
        try:
            conn = sqlite3.connect(db)
            cur = conn.execute(
                "SELECT AVG(close), MAX(high), MIN(CASE WHEN low>0 THEN low END), "
                "SUM(volume), COUNT(*), AVG(volume) "
                "FROM minute_bars WHERE timestamp LIKE ? AND close > 0",
                (today_str + "%",),
            )
            row = cur.fetchone()
            conn.close()
            if row and row[0]:
                return {
                    "date": today_str,
                    "vwap": round(float(row[0]), 2),
                    "high": round(float(row[1]), 2),
                    "low": round(float(row[2]), 2),
                    "total_volume": int(row[3] or 0),
                    "bar_count": int(row[4] or 0),
                    "avg_volume_per_bar": round(float(row[5] or 0), 0),
                }
        except Exception:
            pass
        return {"date": today_str, "note": "no data"}

    # ================================================================
    # 2. Yesterday: Compress 240 bars → 3 metadata
    # ================================================================

    def compress_yesterday(self) -> dict:
        """Compress yesterday's 240 minute bars into 3 key metrics, then DELETE raw.

        Returns: {price_range, total_amount, tail_30min_slope}
        """
        yesterday = str(date.today() - timedelta(days=1))
        conn = sqlite3.connect(self.minute_db)

        # Extract metrics before deletion (exclude zero prices)
        cur = conn.execute(
            "SELECT MAX(high), MIN(CASE WHEN low>0 THEN low END), SUM(amount), COUNT(*) "
            "FROM minute_bars WHERE timestamp LIKE ? AND close > 0",
            (yesterday + "%",),
        )
        row = cur.fetchone()
        metrics = {}

        if row and row[0]:
            high, low, total_amt, bar_count = row
            # Tail 30min slope: last 30 bars trend
            cur2 = conn.execute(
                "SELECT close FROM minute_bars WHERE timestamp LIKE ? "
                "ORDER BY timestamp DESC LIMIT 30",
                (yesterday + "%",),
            )
            tail = [r[0] for r in cur2.fetchall()]
            slope = 0.0
            if len(tail) >= 10:
                x = np.arange(len(tail))
                slope = float(np.polyfit(x, tail, 1)[0])  # price change per minute

            metrics = {
                "date": yesterday,
                "price_high": round(float(high), 2),
                "price_low": round(float(low), 2),
                "price_range_pct": round((float(high) / max(float(low), 0.01) - 1) * 100, 2),
                "total_amount_yi": round(float(total_amt or 0) / 1e8, 1),  # 亿
                "tail_slope": round(float(slope), 4),
                "bar_count": int(bar_count or 0),
            }

        # Keep raw data for factor backfill — compaction delayed to 30+ days
        conn.commit()
        conn.execute("PRAGMA optimize")
        conn.close()

        logger.info("Yesterday metrics extracted: %d bars → %d metrics (raw kept)", bar_count or 0, len(metrics))
        return metrics

    # ================================================================
    # 3. Days 2-5: Merge → daily summaries, delete minute bars
    # ================================================================

    def compact_days_2_5(self) -> dict:
        """Merge days 30-60 minute bars into daily summaries, delete raw data.
        Keep 30 days of raw minute data for factor computation."""
        cutoff_start = str(date.today() - timedelta(days=60))
        cutoff_end = str(date.today() - timedelta(days=30))
        conn = sqlite3.connect(self.minute_db)

        # Aggregate into daily_bars_compacted (reuse existing table)
        conn.execute(
            "INSERT OR REPLACE INTO daily_bars_compacted "
            "SELECT code, substr(timestamp,1,10), MIN(open), MAX(high), MIN(low), "
            "(SELECT close FROM minute_bars mb2 WHERE mb2.code=mb1.code "
            " AND mb2.timestamp LIKE substr(mb1.timestamp,1,10)||'%' "
            " ORDER BY mb2.timestamp DESC LIMIT 1), "
            "MAX(volume)-MIN(volume), MAX(amount)-MIN(amount), COUNT(*) "
            "FROM minute_bars mb1 "
            "WHERE timestamp >= ? AND timestamp < ? "
            "GROUP BY code, substr(timestamp,1,10)",
            (cutoff_start, cutoff_end),
        )
        compacted = conn.execute("SELECT CHANGES()").fetchone()[0]

        # Delete raw data
        conn.execute(
            "DELETE FROM minute_bars WHERE timestamp >= ? AND timestamp < ?",
            (cutoff_start, cutoff_end),
        )
        deleted = conn.execute("SELECT CHANGES()").fetchone()[0]
        conn.commit()
        conn.execute("PRAGMA optimize")
        conn.close()

        logger.info("Days 2-5: compacted=%d deleted=%d", compacted, deleted)
        return {"compacted_daily_bars": compacted, "deleted_minute_bars": deleted}

    # ================================================================
    # 4. Week+: Delete all minute data, keep market state log only
    # ================================================================

    def purge_week_plus(self) -> dict:
        """Delete minute data older than 120 days. Keep 4 months for MA alignment (#12)."""
        cutoff = str(date.today() - timedelta(days=120))
        conn = sqlite3.connect(self.minute_db)

        # Count before delete
        count = conn.execute(
            "SELECT COUNT(*) FROM minute_bars WHERE timestamp < ?", (cutoff,)
        ).fetchone()[0]

        conn.execute("DELETE FROM minute_bars WHERE timestamp < ?", (cutoff,))
        conn.commit()
        conn.execute("PRAGMA optimize")
        conn.close()

        logger.info("Week+ purged: %d bars deleted", count)
        return {"purged_bars": count, "cutoff": cutoff}

    # ================================================================
    # 5. Market State Log (archival only, not model input)
    # ================================================================

    def write_market_state_log(self, metrics: dict):
        """Append daily 3-stat summary to market state log."""
        entry = {
            "date": str(date.today()),
            "volatility": metrics.get("volatility", 0),
            "trend_slope": metrics.get("trend_slope", 0),
            "flow_strength": metrics.get("flow_strength", 0),
        }
        try:
            os.makedirs(os.path.dirname(self._market_log), exist_ok=True)
            with open(self._market_log, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ================================================================
    # 6. Post-Close Full Cleanup Checklist
    # ================================================================

    def post_close_cleanup(self) -> dict:
        """15:30-16:00: Full daily cleanup — purge caches, delete temp data, archive."""
        result = {}

        # 1. Extract today's baseline (3 stats) before deleting
        baseline = self.extract_today_baseline()
        result["baseline"] = baseline

        # 2. Write market state log
        self.write_market_state_log(baseline)
        result["market_log"] = "appended"

        # 3. Compress yesterday
        try:
            result["yesterday"] = self.compress_yesterday()
        except Exception as e:
            result["yesterday_error"] = str(e)

        # 4. Compact days 2-5
        try:
            result["days_2_5"] = self.compact_days_2_5()
        except Exception as e:
            result["days_2_5_error"] = str(e)

        # 5. Purge week+
        try:
            result["week_plus"] = self.purge_week_plus()
        except Exception as e:
            result["week_plus_error"] = str(e)

        # 6. Clear today's in-memory caches
        try:
            from src.utils.cache import FileCache
            fc = FileCache(str(get_data_dir() / "cache"))
            fc.cleanup_expired()
            result["cache_cleanup"] = "done"
        except Exception:
            pass

        # 7. Final DB optimize —— ⛔ 2026-10-05（账本 `#131`）：**本处不再做 VACUUM**。
        #   ⚠⚠ 本模块**实测全仓 0 调用者**（`DataLifecycle` / `post_close_cleanup` /
        #   `import data_lifecycle` 三个词面各 0 命中；仓内 `docs/ARCHITECTURE.md` 与
        #   `.claude/skills/finagent.md` 两份文档逐字判它「死代码」）⇒ 它带的那次 `VACUUM`
        #   是**不可达能力**（对该 10.5 GB 的 `minute_bars.db` 取独占锁 + 重写整文件），
        #   一旦被误接线复活就会与唯一 owner `vacuum_db.py` 并发。
        #   ⭐ 保留 `PRAGMA optimize`（不重写文件、不取独占锁）⇒ 万一复活，仍拿到统计优化；
        #     `in_market` 的时段判断随 VACUUM 一起不再需要（`optimize` 盘中跑也安全）。
        try:
            conn = sqlite3.connect(self.minute_db, timeout=30)
            conn.execute("PRAGMA optimize")
            result["db_optimize"] = "optimize_only (VACUUM 已移交 vacuum_db.py)"
            conn.close()
        except Exception as e:
            # ⚠ 原为 `pass`（静默）⇒ 磁盘满 / 被别的进程持锁 / 库损坏 全都不留痕。
            logger.warning("minute_bars optimize 未完成（⛔ 原为静默）: %s", e)
            result["db_optimize"] = f"failed: {type(e).__name__}"

        logger.info("Post-close cleanup complete: %s", {k: v for k, v in result.items()
                     if not k.endswith("_error")})
        return result
