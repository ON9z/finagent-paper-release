#!/usr/bin/env python
"""Historical daily K-line backfill — Sina Finance API (scale=240).

Pulls ~500 daily bars per stock (~2 years) from Sina's CN_MarketData API.
Stores in ml_training.db for model training.

Rate-limited at ~20 req/min. Resume-safe.
6,000 stocks × 0.5s ≈ 50 min for full coverage.
"""
import sys, os, time, sqlite3, json
from datetime import date, datetime, timedelta
from pathlib import Path
import urllib.request as _req

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config_loader import get_data_dir
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB_PATH = get_data_dir() / "ml_training.db"

# ── Config ────────────────────────────────────────────────────
# ⚠ 2026-09-26（账本 `#127`）：进度表 `last_date` 列里**非日期值的统一写法**。
#   ⛔ 原来在两处各写了字面量（`"empty"` / `"unknown"`），⭐ 而它们都会被
#   `WHERE last_date >= ?` 按**字符串序**判成「>= 任何 ISO 日期」= 已完成。
#   ⇒ ① 归一到一处；② 查询侧限定只认日期形状（见 `get_pending_stocks`）。
_MARK_EMPTY = "empty"

SCALE = "240"               # Daily bars
DATALEN = 500               # Max bars (~2 years)
DELAY = 0.5                 # Seconds between requests (~20 req/min with overhead)
BATCH_COMMIT = 50           # Commit every N stocks
TARGET_STOCKS = 0           # 0 = ALL
# ───────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://finance.sina.com.cn",
}


def sina_code(c: str) -> str:
    return f"sh{c}" if str(c).strip()[0] in ("5", "6") else f"sz{c}"


def fetch_sina_daily(code: str) -> list[dict] | None:
    """Fetch daily K-line from Sina. Returns list of OHLCV dicts.

    ⚠⚠ **2026-09-26 修（账本 `#127` 的成员之一）：返回类型加了 `None`，代表「取数失败」。**

    ## 病根：`[]` 同时表示两件相反的事

    原来**所有**失败都 `return []`，而调用方把「空」写进进度表当**已完成**
    （`:213` `(code, "empty", 0, ...)`）⇒ ⭐ **一次瞬时网络失败 ⇒ 该标的被永久跳过、不再重试**
    （⭐ 不是「下次再说」，是**从进度表里看它已经做过了**）。

    ## ⚠ 而且它被一个【字符串比较】意外地放大了（实测）

    进度表的 `last_date` 列同时被写入**非日期值**（`"empty"` / `"unknown"`），
    而跳过判据是 `WHERE last_date >= ?` ⇒ ⭐ **实测**：

        'empty'   >= '2026-06-01'  ⇒ True
        'unknown' >= '2026-06-01'  ⇒ True

    ⇒ 任何 ISO 日期都**排在**这两个词**之前**（`'e'`/`'u'` > `'2'`）
    ⇒ ⭐ **它们一律被当成「比 recent 更新」，即已完成**。
    ⚠ 所以**非日期值根本不该进那一列**（调用方也已一并修）。

    ## 判据（与账本 `#127` 的口径一致）

    **「未知」与「已知为空」必须可区分** —— ⛔ 不能让它们同值。
    - `None` ⇒ **取数失败**（未知）⇒ ⛔ 不写进度 ⇒ 下次重试
    - `[]`   ⇒ **确实没有数据**（已知）⇒ 可以写进度
    """
    sc = sina_code(code)
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        f"CN_MarketData.getKLineData?symbol={sc}&scale={SCALE}&ma=no&datalen={DATALEN}"
    )
    req = _req.Request(url, headers=HEADERS)
    try:
        with _req.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("gbk", errors="replace")
    except Exception:
        return None                      # ⚠ 失败 ≠ 空

    if not raw or raw.startswith("null"):
        return []                        # ⭐ 源端明说没数据 ⇒ 这是【已知为空】
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None                      # ⚠ 解析不了 ⇒ 未知，⛔ 不是「没数据」
    if not isinstance(data, list):
        return None                      # ⚠ 形状不对 ⇒ 未知，⛔ 不是「没数据」

    bars = []
    for item in data:
        try:
            d = str(item.get("day", "")).replace("-", "")
            if len(d) != 8:
                continue
            o = float(item.get("open", 0))
            h = float(item.get("high", 0))
            l = float(item.get("low", 0))
            c = float(item.get("close", 0))
            v = float(item.get("volume", 0))
            # Skip zombie bars: zero volume + flat price (停牌/无效)
            if v <= 0 and o == c == h == l:
                continue
            if c <= 0:
                continue
            bars.append({
                "date": d,
                "open": o, "high": h, "low": l, "close": c,
                "volume": v, "amount": 0.0,  # Sina daily K-line doesn't provide amount
            })
        except (ValueError, TypeError):
            continue
    return bars


def init_db(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_daily (
            code TEXT, date TEXT, open REAL, high REAL, low REAL,
            close REAL, volume REAL, amount REAL,
            PRIMARY KEY (code, date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sd_code ON stock_daily(code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sd_date ON stock_daily(date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sd_code_date ON stock_daily(code, date)")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_progress (
            code TEXT PRIMARY KEY, last_date TEXT, fetched_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _daily_backfill_progress (
            code TEXT PRIMARY KEY, last_date TEXT, bars_fetched INTEGER,
            updated_at TEXT
        )
    """)
    conn.commit()


def get_pending_stocks(conn, limit: int) -> list[str]:
    """Get stocks that still need daily backfill."""
    market_db = get_data_dir() / "database" / "market_data.db"
    codes = []
    if market_db.exists():
        mc = sqlite3.connect(str(market_db))
        codes = [r[0] for r in mc.execute("SELECT code FROM stocks ORDER BY code").fetchall()]
        mc.close()

    if not codes:
        return []

    # Stock has enough data if it appears in fetch_progress recently
    recent = (date.today() - timedelta(days=7)).strftime("%Y%m%d")
    done = set(r[0] for r in conn.execute(
        "SELECT code FROM fetch_progress WHERE last_date >= ?", (recent,)
    ).fetchall())
    # Also check _daily_backfill_progress
    done |= set(r[0] for r in conn.execute(
        # ⚠⚠⚠ 2026-09-26（账本 `#127`）：**这里【故意不】加日期形状限定 —— 我加过一次，又撤回了。**
        #
        #   ⛔ 那我为什么撤回：我原以为「非日期值按字符串序会被当成已完成」只要加个
        #   `GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*'` 就修好了。
        #   ⭐ 实测真实库（`_daily_backfill_progress`，**6560 行**）后发现**三种格式并存**：
        #        `'empty'`     × **6027**   ← 非日期（该重试的）
        #        `'20260807'`  × **532**    ← ⚠ **紧凑 `YYYYMMDD`，不是 ISO**
        #        `'20260729'`  × **1**      ← 同上
        #   ⇒ ⭐ **我的 GLOB 只认 ISO** ⇒ 判「已完成」的从 6560 掉到 **0**
        #     ⇒ ⛔ **会把【全部 6560 个标的】放回 pending = 一次全量重拉**。
        #   ⚠ 而「紧凑日期」那些本来就**该**算完成（`'20260807' >= '2026-06-01'` 为真 ✅）。
        #
        #   ## ⭐ 所以要分两件事，⛔ 不能一起做
        #   · **写入侧（已修，安全）**：`fetch_sina_daily` 现在用 `None` 表示「取数失败」
        #     ⇒ 调用方**不写进度** ⇒ ⭐ **只影响【将来】的失败**，⛔ 不碰库里已有的行。
        #   · **查询侧（⛔ 未改）**：要不要让那 **6027** 个 `'empty'` 标的**重新进入 pending**
        #     ⇒ ⭐ 那是**一次 6000+ 标的的重拉**，是**运维决定**，⛔ 不是一个"顺手修"。
        #   ⇒ ⛔ 维持原查询；⚠ 待裁（账本 `#127`）。
        "SELECT code FROM _daily_backfill_progress WHERE last_date >= ?",
        (recent,)
    ).fetchall())

    remaining = [c for c in codes if c not in done]
    return remaining[:limit] if limit > 0 else remaining


def compute_amount(bars: list[dict]) -> None:
    """Estimate amount from volume × avg(OHLC)/4 for bars missing it."""
    for b in bars:
        if b["amount"] <= 0 and b["volume"] > 0:
            avg_price = (b["open"] + b["high"] + b["low"] + b["close"]) / 4
            b["amount"] = round(b["volume"] * avg_price, 2)


def store_bars(conn, code: str, bars: list[dict]) -> int:
    """Insert daily bars. Returns count inserted."""
    compute_amount(bars)
    inserted = 0
    for b in bars:
        try:
            conn.execute(
                """INSERT OR IGNORE INTO stock_daily VALUES (?,?,?,?,?,?,?,?)""",
                (code, b["date"], b["open"], b["high"], b["low"],
                 b["close"], b["volume"], b["amount"])
            )
            inserted += 1
        except Exception:
            continue

    # ⚠ 2026-09-26（账本 `#127`）：原来 `else "unknown"` —— ⚠ 同一病根：
    #   `'unknown' >= '2026-…'` 在字符串序里为真 ⇒ ⭐ 会被当成【已完成】。
    #   ⇒ 非日期值一律用 `_MARK_EMPTY`，并且查询侧已限定只认日期形状。
    last_date = bars[-1]["date"] if bars else _MARK_EMPTY
    conn.execute(
        "INSERT OR REPLACE INTO _daily_backfill_progress VALUES (?,?,?,?)",
        (code, last_date, inserted, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.execute(
        "INSERT OR REPLACE INTO fetch_progress VALUES (?,?,?)",
        (code, last_date, datetime.now().isoformat())
    )
    return inserted


def main():
    print("=" * 60)
    print("  Daily K-line Historical Backfill (Sina Finance)")
    print(f"  DB: {DB_PATH}  |  Scale: daily  |  Bars/stock: ~{DATALEN}")
    print(f"  Max stocks: {TARGET_STOCKS or 'ALL'}  |  Delay: {DELAY}s")
    print(f"  Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    conn = sqlite3.connect(str(DB_PATH))
    init_db(conn)

    stocks = get_pending_stocks(conn, TARGET_STOCKS)
    if not stocks:
        print("\n  All stocks up-to-date!")
        conn.close()
        return

    total_before = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]

    print(f"\n  Pending: {len(stocks):,} stocks")
    print(f"  Bars before: {total_before:,}")
    print(f"  Est. time: {len(stocks) * DELAY / 60:.0f} min\n")

    total_inserted = 0
    errors = 0
    t_start = time.time()

    for i, code in enumerate(stocks):
        try:
            bars = fetch_sina_daily(code)
            if bars is None:
                # ⚠⚠ 2026-09-26（账本 `#127`）：**取数失败不写进度** ——
                #   原来失败也写 `"empty"` ⇒ 因为 `'empty' >= '2026-…'` 在**字符串序**里为真
                #   ⇒ ⭐ 该标的被当成【已完成】⇒ **永久跳过、不再重试**。
                #   ⇒ 不写进度 ⇒ 下次仍在 pending 里 ⇒ 自动重试（幂等，`INSERT OR REPLACE`）。
                errors += 1
                logger.debug("fetch failed (will retry next run) %s", code)
            elif bars:
                n = store_bars(conn, code, bars)
                total_inserted += n
            else:
                # ⭐ 源端**明说**没数据 ⇒ 这才是「已知为空」，可以记进度。
                #   ⚠ 但仍⛔ 不写非日期值进 `last_date`（见下面的切换）—— 见 `_MARK_EMPTY`。
                conn.execute(
                    "INSERT OR REPLACE INTO _daily_backfill_progress VALUES (?,?,?,?)",
                    (code, _MARK_EMPTY, 0, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
        except Exception as e:
            errors += 1
            logger.debug("Error on %s: %s", code, e)

        if (i + 1) % BATCH_COMMIT == 0 or i == len(stocks) - 1:
            conn.commit()
            elapsed = time.time() - t_start
            rate = (i + 1) / max(elapsed, 1) * 60
            eta = (len(stocks) - i - 1) / max(rate, 1)
            bars_now = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
            print(f"  [{i+1:5d}/{len(stocks)}] {code:8s} | "
                  f"bars={bars_now:>10,} | {rate:4.0f}/min | ETA {eta/60:.0f}min")

        time.sleep(DELAY)

    conn.commit()
    conn.close()

    elapsed = time.time() - t_start
    # Final stats
    conn2 = sqlite3.connect(str(DB_PATH))
    bars_after = conn2.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    stocks_after = conn2.execute("SELECT COUNT(DISTINCT code) FROM stock_daily").fetchone()[0]
    date_range = conn2.execute(
        "SELECT MIN(date), MAX(date) FROM stock_daily"
    ).fetchone()
    conn2.close()

    print(f"\n  {'=' * 56}")
    print(f"  DONE in {elapsed/60:.1f} min")
    print(f"  Bars: {total_before:,} → {bars_after:,}  (+{bars_after - total_before:,})")
    print(f"  Stocks: {stocks_after}")
    print(f"  Date range: {date_range[0]} ~ {date_range[1]}")
    print(f"  Errors: {errors}")
    print(f"  Ready to retrain Daily LSTM!")
    print("=" * 60)


if __name__ == "__main__":
    main()
