"""Minute-level data collector — builds a minute bar database from real-time quotes.

Runs alongside the trading daemon. Every scan cycle:
1. Fetches current quotes for scanned stocks
2. Stores snapshot as a minute bar in SQLite
3. Builds OHLCV bars from accumulated data

Database: {data_dir}/minute_bars.db (configured via get_data_dir())
Table: minute_bars (code, timestamp, open, high, low, close, volume, amount)
"""

import os
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd

from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB_PATH = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"
MARKET_DB_PATH = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# One quote request covers at most this many symbols (Sina's own batch size).
BATCH_SIZE = 50
# Per-request wall-clock budget. A stalled request is counted as failed and
# retried once; it never hangs the whole round (source_chain's 30s outer guard
# does not cover a client-side _rate_limit() sleep or a dead socket).
DEFAULT_REQUEST_TIMEOUT = 15.0
# Extra attempts per empty/failed batch (spec: "空批/异常重试 1 次").
DEFAULT_RETRIES = 1
# Total wall-clock budget for one collection round. Without it, a full source
# outage multiplies 158 batches x 2 attempts x 15s into a ~79-minute round, and
# the daemon's 900s stuck detector would start a second full-universe thread on
# top of the first. 240s keeps one round comfortably under 900s.
DEFAULT_ROUND_DEADLINE_SECONDS = 240.0

_UNIVERSE_SQL = (
    "SELECT code FROM stocks WHERE delist_date IS NULL "
    "AND code NOT LIKE '4%' AND code NOT LIKE '8%' "
    "AND code NOT LIKE '9%' AND code NOT LIKE '2%' ORDER BY code"
)


def call_with_timeout(fn: Callable, timeout: float | None, *args, **kwargs):
    """Run ``fn(*args, **kwargs)`` in a daemon thread, raising ``TimeoutError``.

    The abandoned thread keeps running until the process exits (Python cannot
    kill a thread); this is the same trade-off ``source_chain`` makes, and it
    buys the one thing a network client cannot: a hard per-request ceiling.
    """
    if timeout is None or timeout <= 0:
        return fn(*args, **kwargs)
    box: dict = {}

    def _target():
        try:
            box["value"] = fn(*args, **kwargs)
        except BaseException as exc:  # noqa: BLE001 — re-raised in the caller
            box["error"] = exc

    thread = threading.Thread(target=_target, daemon=True,
                              name="minute-collect-request")
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(f"quote request hung > {timeout}s")
    if "error" in box:
        raise box["error"]
    return box.get("value")


def plan_batch_order(n_batches: int, *, start_batch: int | None = None,
                     minute_of_day: int = 0,
                     max_batches: int | None = None) -> list[int]:
    """The batch indexes to request, in order, starting at a rotated offset.

    ``start_batch`` (a persisted cursor) wins when given; otherwise the offset
    is ``minute_of_day % n_batches`` — deterministic for a given clock and
    different from one round to the next. That rotation is what keeps a round
    that is cut short from always collecting the same sorted prefix (``600000``
    and every other ``6xxxxx`` code sit at the tail of the sorted universe).
    """
    if n_batches <= 0:
        return []
    start = start_batch if start_batch is not None else minute_of_day
    start %= n_batches
    order = [(start + offset) % n_batches for offset in range(n_batches)]
    if max_batches is not None:
        order = order[:max(0, max_batches)]
    return order


class MinuteBarCollector:
    """Collect and store minute-level price data from real-time quotes."""

    def __init__(self, db_path: str = DB_PATH, market_db_path: str = MARKET_DB_PATH):
        self.db_path = db_path
        self.market_db_path = market_db_path
        self._last_minute: Optional[str] = None
        self._init_db()

    def _init_db(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS minute_bars (
                code TEXT, timestamp TEXT, open REAL, high REAL,
                low REAL, close REAL, volume REAL, amount REAL,
                PRIMARY KEY (code, timestamp)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mb_code ON minute_bars(code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mb_ts ON minute_bars(timestamp)")
        # Daily aggregated bars for compacted storage
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_bars_compacted (
                code TEXT, date TEXT, open REAL, high REAL, low REAL,
                close REAL, volume REAL, amount REAL, bar_count INTEGER,
                PRIMARY KEY (code, date)
            )
        """)
        # ── Factor tables (pre-computed for model efficiency) ──
        conn.execute("""
            CREATE TABLE IF NOT EXISTS daily_factor (
                symbol TEXT, trade_date TEXT,
                ret_1d REAL, ret_5d REAL, ret_20d REAL, ret_60d REAL,
                vol_5d REAL, vol_20d REAL,
                avg_volume_20d REAL, avg_amount_20d REAL,
                liquidity_score REAL,
                PRIMARY KEY (symbol, trade_date)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS market_state_daily (
                trade_date TEXT PRIMARY KEY,
                sh_close REAL, sh_ma20 REAL,
                market_trend TEXT, up_down_ratio REAL,
                limit_up_count INT, limit_down_count INT,
                total_turnover REAL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_df_date ON daily_factor(trade_date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_df_symbol ON daily_factor(symbol)")
        # ── Per-round coverage ledger (one row per collection round) ──
        # The strict activation gate needs "≥5,000 codes, ≥20 bars today"; a
        # partial round used to be indistinguishable from a full one, so each
        # round records what was expected / returned / failed and the cursor
        # the next round should start from. Primary key (date, run_ts) makes a
        # re-run of the same round idempotent (INSERT OR REPLACE).
        conn.execute("""
            CREATE TABLE IF NOT EXISTS minute_coverage_daily (
                date TEXT NOT NULL,
                run_ts TEXT NOT NULL,
                expected_codes INTEGER NOT NULL,
                returned_codes INTEGER NOT NULL,
                batches_ok INTEGER NOT NULL,
                batches_failed INTEGER NOT NULL,
                last_cursor INTEGER NOT NULL,
                PRIMARY KEY (date, run_ts)
            )
        """)

        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.commit()
        conn.close()

    def compute_daily_factors(self) -> dict:
        """Pre-compute daily factors from minute bars for model efficiency.

        Computes: momentum (1d/5d/20d/60d), volatility, liquidity.
        Stores in daily_factor table for fast model access."""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        # Get list of trading dates (last 90 days)
        cur.execute("""
            SELECT DISTINCT substr(timestamp,1,10) as dt
            FROM minute_bars ORDER BY dt DESC LIMIT 90
        """)
        dates = [r[0] for r in cur.fetchall()]
        if len(dates) < 2:
            conn.close()
            return {"status": "insufficient_data", "dates": len(dates)}

        today_str = dates[0]
        computed = 0

        # Pre-compute for each stock that has data today
        cur.execute("""
            SELECT DISTINCT code FROM minute_bars
            WHERE timestamp LIKE ?
        """, (today_str + "%",))
        symbols = [r[0] for r in cur.fetchall()]

        # ── 前复权日线源 (market_data.db stock_daily_qfq), 修 ret_* 跨除权除息假跌 ──
        # 前复权锚定当下 → 当日前复权价 == 当日不复权价。qfq 增量(15:30)晚于本函数(15:10),
        # 故 qfq 缺当日时用 minute_bars 当日不复权 close 补尾, 得到连续前复权序列。
        qfq = {}
        try:
            mconn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
            for r in mconn.execute(
                    "SELECT code, date, close FROM stock_daily_qfq "
                    "WHERE close>0 ORDER BY code, date"):
                qfq.setdefault(r[0], []).append((r[1], r[2]))
            mconn.close()
        except Exception:
            qfq = {}

        # 当日 minute_bars 收盘快照 (补 qfq 尚未更新的当天)
        today_snap = {}
        cur.execute("""
            SELECT code, close FROM (
                SELECT code, close,
                       ROW_NUMBER() OVER (PARTITION BY code ORDER BY timestamp DESC) rn
                FROM minute_bars WHERE timestamp LIKE ?
            ) WHERE rn=1
        """, (today_str + "%",))
        for r in cur.fetchall():
            today_snap[r[0]] = r[1]

        for sym in symbols:
            try:
                # Get daily closes (last close of each day) + total volume/amount.
                # minute_bars 存的是「当日累计」volume/amount(见 compact_old_data/build_daily_bars
                # 的 docstring), 故日总量 = 当日最后一根 bar 的累计值 = MAX(volume), 不是 SUM。
                # 原 SUM(...) OVER 会把累计值再累加 → 日成交量/成交额放大 ~48x(一根/分钟)。
                cur.execute("""
                    SELECT d, close, vol, amt FROM (
                        SELECT substr(timestamp,1,10) as d, close,
                               MAX(volume) OVER (PARTITION BY substr(timestamp,1,10)) as vol,
                               MAX(amount) OVER (PARTITION BY substr(timestamp,1,10)) as amt,
                               ROW_NUMBER() OVER (PARTITION BY substr(timestamp,1,10) ORDER BY timestamp DESC) as rn
                        FROM minute_bars WHERE code=? AND timestamp >= ?
                    ) WHERE rn=1 ORDER BY d
                """, (sym, dates[-1]))
                daily = cur.fetchall()
                if len(daily) < 3:  # Min 3 days for basic factors
                    continue

                closes = [r[1] for r in daily]
                volumes = [r[2] for r in daily if r[2]]
                amounts = [r[3] for r in daily if r[3]]

                # 动量 close 优先前复权 (修跨除权除息假跌): 取 qfq 近90日 + 当日补尾。
                q = qfq.get(sym)
                if q and len(q) >= 3:
                    mc = [x[1] for x in q[-90:]]
                    if str(q[-1][0]).replace("-", "") != today_str.replace("-", "") and sym in today_snap:
                        mc = mc + [today_snap[sym]]
                    if len(mc) >= 2:
                        closes = mc

                latest_close = closes[-1] if closes else 0

                if latest_close <= 0:
                    continue

                n = len(closes)
                # Momentum factors — 固定回看窗口(5/20/60 日); 历史不足时回退到最早可得点。
                # 原 ret_20d/ret_60d 都误用 closes[0](全窗口≈90日), 且 ret_60d=ret_20d, 命名与语义不符。
                ret_1d = (closes[-1]/closes[-2]-1) if n>=2 else 0
                ret_5d = (closes[-1]/closes[-6]-1) if n>=6 else (closes[-1]/closes[0]-1 if n>=2 else 0)
                ret_20d = (closes[-1]/closes[-21]-1) if n>=21 else (closes[-1]/closes[0]-1 if n>=2 else 0)
                ret_60d = (closes[-1]/closes[-61]-1) if n>=61 else (closes[-1]/closes[0]-1 if n>=2 else 0)

                # Volatility (std of daily returns, 固定窗口 5/20日; 不足回退可用段).
                # 原 vol_5d/vol_20d 都误用全窗口 std(命名与语义不符, 与 ret_* 同款残留)。
                rets = [(closes[i]/closes[i-1]-1) for i in range(1,n)]

                def _std(sl):
                    if len(sl) < 2:
                        return 0.0
                    mu = sum(sl) / len(sl)
                    return (sum((r - mu) ** 2 for r in sl) / len(sl)) ** 0.5

                vol_5d = _std(rets[-5:])
                vol_20d = _std(rets[-20:])

                # Liquidity
                avg_vol = sum(volumes)/max(len(volumes),1) if volumes else 0
                avg_amt = sum(amounts)/max(len(amounts),1) if amounts else 0
                liq_score = min(1.0, avg_amt / 1e8) if avg_amt > 0 else 0

                cur.execute("""
                    INSERT OR REPLACE INTO daily_factor VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """, (sym, today_str, round(ret_1d,6), round(ret_5d,6),
                      round(ret_20d,6), round(ret_60d,6),
                      round(vol_5d,6), round(vol_20d,6),
                      round(avg_vol,0), round(avg_amt,0),
                      round(liq_score,4)))
                computed += 1
            except Exception:
                continue

        conn.commit()
        conn.close()
        return {"status": "computed", "symbols": computed, "date": today_str}

    def compact_old_data(self, days_to_keep: int = 90) -> dict:
        """Aggregate minute bars older than N days into daily summaries.
        Keeps raw minute data for recent days, compacts older data.
        Returns compaction stats."""
        from datetime import datetime as dt, timedelta
        cutoff = (dt.now() - timedelta(days=days_to_keep)).strftime("%Y-%m-%d")
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        # Aggregate old minute bars into daily_bars_compacted
        # Each minute bar stores the snapshot price in all OHLC fields and
        # cumulative volume/amount. Therefore:
        #   open  = first bar's close (not MIN)
        #   close = last  bar's close (subquery, already correct)
        #   volume/amount = last bar's cumulative value (MAX, not MAX-MIN)
        cur.execute("""
            INSERT OR REPLACE INTO daily_bars_compacted
            SELECT code, substr(timestamp,1,10) as date,
                   (SELECT open FROM minute_bars mb2
                    WHERE mb2.code=mb1.code AND mb2.timestamp LIKE substr(mb1.timestamp,1,10)||'%'
                    ORDER BY mb2.timestamp ASC LIMIT 1),
                   MAX(high), MIN(low),
                   (SELECT close FROM minute_bars mb2
                    WHERE mb2.code=mb1.code AND mb2.timestamp LIKE substr(mb1.timestamp,1,10)||'%'
                    ORDER BY mb2.timestamp DESC LIMIT 1),
                   MAX(volume),
                   MAX(amount),
                   COUNT(*)
            FROM minute_bars mb1
            WHERE timestamp < :cutoff
            GROUP BY code, date
        """, {"cutoff": cutoff + " 00:00"})

        compacted = cur.rowcount

        # Delete old raw data
        cur.execute("DELETE FROM minute_bars WHERE timestamp < :cutoff",
                   {"cutoff": cutoff + " 00:00"})
        deleted = cur.rowcount

        conn.commit()
        # Vacuum to reclaim space
        conn.execute("PRAGMA optimize")
        conn.close()
        return {"compacted_daily": compacted, "deleted_minute": deleted,
                "cutoff": cutoff, "kept_days": days_to_keep}

    def collect_snapshot(self, quotes_df) -> int:
        """Store a snapshot of current quotes as minute bars.
        Args:
            quotes_df: DataFrame from SinaClient.get_stock_quotes()
        Returns number of bars stored."""
        now = datetime.now()
        # Format pinned to HEAD ("%Y-%m-%d %H:%M", no seconds): the strict
        # reader `src/web_server.py::_minute_heartbeat_stale` parses exactly
        # this shape, and a "…:00" key would silently blind the 12-minute
        # minute-stall alarm (its except branch reads as "not stalled").
        minute_key = now.strftime("%Y-%m-%d %H:%M")
        # Only store once per minute (per-instance guard)
        if minute_key == self._last_minute:
            return 0
        self._last_minute = minute_key
        return self._store_bars(quotes_df, minute_key)

    def _store_bars(self, quotes_df, minute_key: str) -> int:
        """批量写快照 bar(executemany, INSERT OR REPLACE 幂等)。"""
        if quotes_df is None or len(quotes_df) == 0:
            return 0

        conn = sqlite3.connect(self.db_path)
        rows = []
        for _, r in quotes_df.iterrows():
            try:
                code = str(r["code"])
                price = float(r["price"])
                vol = float(r.get("volume", 0))
                amt = float(r.get("amount", 0))
                rows.append((code, minute_key, price, price, price, price, vol, amt))
            except Exception:
                continue

        if rows:
            conn.executemany(
                "INSERT OR REPLACE INTO minute_bars VALUES (?,?,?,?,?,?,?,?)", rows)
        conn.commit()
        conn.close()

        if rows:
            logger.info("Minute collector: %d bars stored at %s", len(rows), minute_key)
        return len(rows)

    def load_universe_codes(self) -> list[str]:
        """Tradable universe from ``market_data.db`` ``stocks`` (sorted).

        Excludes B shares (9/2) and the Beijing exchange (4/8); indices are
        already filtered upstream. Raises on an unreadable DB so the caller can
        distinguish "no universe" from "universe is empty".
        """
        conn = sqlite3.connect(self.market_db_path)
        try:
            return [r[0] for r in conn.execute(_UNIVERSE_SQL).fetchall()]
        finally:
            conn.close()

    def write_minute_coverage(self, *, day: str, run_ts: str,
                              expected_codes: int, returned_codes: int,
                              batches_ok: int, batches_failed: int,
                              last_cursor: int) -> None:
        """Append one coverage row (idempotent per ``(day, run_ts)``)."""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO minute_coverage_daily "
                "(date, run_ts, expected_codes, returned_codes, "
                " batches_ok, batches_failed, last_cursor) "
                "VALUES (?,?,?,?,?,?,?)",
                (day, run_ts, expected_codes, returned_codes,
                 batches_ok, batches_failed, last_cursor))
            conn.commit()
        finally:
            conn.close()

    def get_last_cursor(self, day: str) -> Optional[int]:
        """The newest round's ``last_cursor`` for ``day`` (None if no rows)."""
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT last_cursor FROM minute_coverage_daily "
                "WHERE date=? ORDER BY run_ts DESC LIMIT 1", (day,)).fetchone()
            return None if row is None else int(row[0])
        finally:
            conn.close()

    def collect_batches(self, codes: Optional[list[str]] = None, *,
                        client=None, now: Optional[datetime] = None,
                        timeout: float = DEFAULT_REQUEST_TIMEOUT,
                        retries: int = DEFAULT_RETRIES,
                        max_batches: Optional[int] = None,
                        start_batch: Optional[int] = None,
                        deadline: Optional[float] = None,
                        round_deadline_seconds: Optional[float] =
                        DEFAULT_ROUND_DEADLINE_SECONDS,
                        clock: Optional[Callable[[], float]] = None,
                        batch_size: int = BATCH_SIZE,
                        write_bars: bool = True) -> Optional[dict]:
        """One bounded collection round; returns the coverage row it wrote.

        ``codes`` defaults to :meth:`load_universe_codes`. Requests go out in
        batches of ``batch_size`` (≤50), retried ``retries`` times on an empty
        DataFrame, an exception or a per-request timeout; a failed batch is
        counted, never raised. ``deadline`` (a ``clock()`` reading) stops the
        round *before starting* another batch, which is how the standalone
        sweep honours ``--sweep-seconds``; ``start_batch`` is the persisted
        cursor, and rotation defaults to ``minute_of_day % n_batches``.

        ``round_deadline_seconds`` is a second, self-imposed ceiling measured
        from this call: even with no caller ``deadline`` and a fully failing
        source (158 batches x 2 attempts x 15s ≈ 79 min), the round stops at
        ``DEFAULT_ROUND_DEADLINE_SECONDS`` (240s) so the daemon's 900s stuck
        detector cannot start a second full-universe thread over the first.
        ``deadline_hit`` in the result says whether it stopped there.

        The returned dict is exactly the ``minute_coverage_daily`` row (plus
        ``quotes`` and attempt counters). ``None`` means the universe could not
        be read at all.
        """
        now = now or datetime.now()
        clock = clock or time.monotonic

        if codes is None:
            try:
                codes = self.load_universe_codes()
            except Exception as e:
                # ⚠ 2026-09-21：`debug` → `warning`。生产级别下 `debug` 等于**没有痕迹**——
                #   09-21 全宇宙采集停摆 91 分钟，翻遍各层日志一条都搜不到。
                logger.warning("全宇宙分钟采集: 取宇宙失败 %s", e, exc_info=True)
                return None

        batches = [codes[i:i + batch_size]
                   for i in range(0, len(codes), batch_size)]
        minute_of_day = now.hour * 60 + now.minute
        order = plan_batch_order(len(batches), start_batch=start_batch,
                                 minute_of_day=minute_of_day,
                                 max_batches=max_batches)
        cursor = (start_batch % len(batches)) if (start_batch is not None and batches) \
            else (minute_of_day % len(batches) if batches else 0)

        if client is None:
            # cache_enabled=False 取实时; rate_limit=300 → 每请求间隔 0.2s。
            from src.data.sources.sina_client import SinaClient
            client = SinaClient(cache_enabled=False, rate_limit_per_minute=300)

        started_clock = clock()
        hard_deadline = (started_clock + round_deadline_seconds
                         if round_deadline_seconds and round_deadline_seconds > 0
                         else None)

        records: list[dict] = []
        batches_ok = 0
        batches_failed = 0
        timed_out = 0
        retried = 0
        attempted = 0
        deadline_hit = False
        for index in order:
            moment = clock()
            if deadline is not None and moment >= deadline:
                deadline_hit = True
                break
            if hard_deadline is not None and moment >= hard_deadline:
                deadline_hit = True
                break
            attempted += 1
            batch = batches[index]
            quote_frame = None
            for attempt in range(1 + max(0, retries)):
                if attempt:
                    retried += 1
                try:
                    quote_frame = call_with_timeout(
                        client.get_stock_quotes, timeout, batch)
                except TimeoutError as e:
                    timed_out += 1
                    logger.warning("分钟采集: 请求超时 %s (batch %d/%d)",
                                   e, index + 1, len(batches))
                    quote_frame = None
                    continue
                except Exception as e:
                    logger.warning("分钟采集: 抓行情失败 %s (batch %d/%d)",
                                   e, index + 1, len(batches), exc_info=True)
                    quote_frame = None
                    continue
                if quote_frame is None or len(quote_frame) == 0:
                    quote_frame = None
                    continue
                break
            if quote_frame is None:
                batches_failed += 1
            else:
                batches_ok += 1
                records.extend(quote_frame.to_dict("records"))
            cursor = (index + 1) % len(batches)

        quotes = pd.DataFrame(records) if records else pd.DataFrame()
        returned_codes = 0
        if len(quotes) and "code" in quotes.columns:
            returned_codes = len({str(c) for c in quotes["code"].tolist() if c})

        # Pinned to HEAD's "%Y-%m-%d %H:%M" (see collect_snapshot).
        minute_key = now.strftime("%Y-%m-%d %H:%M")
        stored = self._store_bars(quotes, minute_key) if write_bars else 0

        coverage = {
            "date": now.strftime("%Y-%m-%d"),
            "run_ts": now.isoformat(timespec="microseconds"),
            "expected_codes": len(codes),
            "returned_codes": returned_codes,
            "batches_ok": batches_ok,
            "batches_failed": batches_failed,
            "last_cursor": cursor,
        }
        self.write_minute_coverage(day=coverage["date"],
                                   run_ts=coverage["run_ts"],
                                   expected_codes=coverage["expected_codes"],
                                   returned_codes=coverage["returned_codes"],
                                   batches_ok=coverage["batches_ok"],
                                   batches_failed=coverage["batches_failed"],
                                   last_cursor=coverage["last_cursor"])
        return {
            **coverage,
            "attempted_batches": attempted,
            "timed_out": timed_out,
            "retried": retried,
            "stored_bars": stored,
            "deadline_hit": deadline_hit,
            "quotes": quotes,
        }

    def collect_full_universe(self, client=None, *, codes: Optional[list[str]] = None,
                              now: Optional[datetime] = None,
                              timeout: float = DEFAULT_REQUEST_TIMEOUT,
                              retries: int = DEFAULT_RETRIES,
                              max_batches: Optional[int] = None,
                              start_batch: Optional[int] = None,
                              round_deadline_seconds: Optional[float] =
                              DEFAULT_ROUND_DEADLINE_SECONDS,
                              deadline: Optional[float] = None,
                              clock: Optional[Callable[[], float]] = None):
        """全宇宙分钟快照(独立于 daemon 扫描池), 修复 08-10 后分钟采集断层。

        抓全部可交易 A 股+ETF 的实时快照, 写 minute_bars + minute_coverage_daily。
        与 collect_snapshot 用同一 minute_key + INSERT OR REPLACE, 幂等。
        Returns: 行情 DataFrame(供 daemon 筛涨停候选热池), 失败返回 None;
        本轮覆盖行在 ``df.attrs["collection"]`` 里（失败时拿不到）。
        """
        stats = self.collect_batches(
            codes, client=client, now=now, timeout=timeout, retries=retries,
            max_batches=max_batches, start_batch=start_batch,
            deadline=deadline, round_deadline_seconds=round_deadline_seconds,
            clock=clock)
        if stats is None:
            return None
        quotes = stats["quotes"]
        quotes.attrs["collection"] = {k: v for k, v in stats.items()
                                      if k != "quotes"}
        return quotes if len(quotes) else None

    def get_minute_data(self, code: str, days: int = 5) -> pd.DataFrame:
        """Get minute bar data for a stock (last N days)."""
        cutoff = (datetime.now() - __import__('datetime').timedelta(days=days)).strftime("%Y-%m-%d")
        conn = sqlite3.connect(self.db_path)
        df = pd.read_sql_query(
            "SELECT * FROM minute_bars WHERE code=? AND timestamp>=? ORDER BY timestamp",
            conn, params=(code, cutoff)
        )
        conn.close()
        return df

    def get_stats(self) -> dict:
        """Get collection statistics."""
        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
        stocks = conn.execute("SELECT COUNT(DISTINCT code) FROM minute_bars").fetchone()[0]
        dates = conn.execute(
            "SELECT COUNT(DISTINCT substr(timestamp,1,10)) FROM minute_bars"
        ).fetchone()[0]
        conn.close()
        return {"rows": rows, "stocks": stocks, "days": dates, "db": self.db_path}

    def validate_minute_coverage(self, day: str | None = None) -> dict:
        """检查某交易日分钟数据覆盖度, 识别「快照级退化」(全宇宙采集失效)。

        正常: 全宇宙 ~6841 只 × ~48 bar(每 5 分钟一根)。
        退化(快照级, 08-20 曾发生): 只数骤减(<5000)或每只 bar 数极少(<20)。
        返回 status: "OK" | "DEGRADED"。供 post_market 盘后自动体检用, 让断层当天暴露。
        """
        if day is None:
            day = datetime.now().strftime("%Y-%m-%d")
        conn = sqlite3.connect(self.db_path)
        total, codes = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT code) FROM minute_bars WHERE timestamp LIKE ?",
            (day + "%",)).fetchone()
        conn.close()
        avg = (total / codes) if codes else 0.0
        degraded = codes < 5000 or avg < 20
        return {
            "day": day,
            "bars": total,
            "codes": codes,
            "avg_bars_per_code": round(avg, 1),
            "status": "DEGRADED" if degraded else "OK",
        }

    def build_daily_bars(self, code: str, days: int = 30) -> pd.DataFrame:
        """Aggregate minute bars into daily OHLCV bars.

        Each minute row stores the snapshot price in all four OHLC fields and
        *cumulative* volume/amount.  Therefore:
          - Open  = first minute's price (not MIN, which gives the day's low)
          - Close = last  minute's price (not MAX, which gives the day's high)
          - High  = MAX(price), Low = MIN(price) — these happen to be correct
          - Volume / Amount = last minute's cumulative value (not SUM)
        """
        cutoff = (datetime.now() - __import__('datetime').timedelta(days=days)).strftime("%Y-%m-%d")
        conn = sqlite3.connect(self.db_path)
        df = pd.read_sql_query("""
            WITH ranked AS (
                SELECT substr(timestamp,1,10) AS date,
                       open, high, low, close, volume, amount,
                       ROW_NUMBER() OVER (PARTITION BY substr(timestamp,1,10)
                                          ORDER BY timestamp ASC)  AS rn_first,
                       ROW_NUMBER() OVER (PARTITION BY substr(timestamp,1,10)
                                          ORDER BY timestamp DESC) AS rn_last
                FROM minute_bars
                WHERE code = :code AND timestamp >= :cutoff
            )
            SELECT date,
                   MAX(CASE WHEN rn_first = 1 THEN open   END) AS open,
                   MAX(high)                                     AS high,
                   MIN(low)                                      AS low,
                   MAX(CASE WHEN rn_last  = 1 THEN close  END) AS close,
                   MAX(CASE WHEN rn_last  = 1 THEN volume END) AS volume,
                   MAX(CASE WHEN rn_last  = 1 THEN amount END) AS amount
            FROM ranked
            GROUP BY date
            ORDER BY date
        """, conn, params={"code": code, "cutoff": cutoff})
        conn.close()
        return df
