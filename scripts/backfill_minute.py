#!/usr/bin/env python
"""Historical minute bar backfill — Sina Finance K-line API.

Uses Sina's CN_MarketData.getKLineData endpoint with scale=5 (5-min bars).
No akshare dependency — raw HTTP with urllib.

Rate-limited at ~20 req/min to avoid IP blocks.
Resume-safe via ``_backfill_progress`` table in minute_bars.db.
"""
import sys, os, time, sqlite3, json
from datetime import date, datetime, timedelta
from pathlib import Path
import urllib.request as _req
import urllib.error as _err

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config_loader import get_data_dir
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

DB_PATH = get_data_dir() / "minute_bars.db"

# ── Config ──────────────────────────────────────────────────────────
LOOKBACK_DAYS = 30          # Calendar days of history to pull
TARGET_STOCKS = 0           # Max stocks (0 = ALL)
SCALE = "5"                 # Bar size: 1/5/15/30/60
DATALEN = 1023              # Max bars per request (~35 days for 5-min)
DELAY_BETWEEN = 2.5         # Seconds between requests (≈24 req/min)
BATCH_COMMIT = 10           # Commit every N stocks
# ─────────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://finance.sina.com.cn",
}

def _sina_code(code: str) -> str:
    """Convert stock code to Sina symbol. 5xxxxx/6xxxxx→sh, others→sz."""
    c = str(code).strip()
    first = c[0] if c else ""
    prefix = "sh" if first in ("5", "6") else "sz"
    return f"{prefix}{c}"


def init_progress(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _backfill_progress (
            code TEXT PRIMARY KEY,
            last_date TEXT,
            bars_inserted INTEGER,
            updated_at TEXT
        )
    """)
    conn.commit()


def get_pending_stocks(conn, limit: int) -> list[str]:
    """Get stocks that still need backfill, sorted by trading activity."""
    market_db = get_data_dir() / "database" / "market_data.db"
    codes = []
    if market_db.exists():
        mc = sqlite3.connect(str(market_db))
        # Priority: stocks with recent daily activity
        cutoff = (date.today() - timedelta(days=14)).strftime("%Y%m%d")
        rows = mc.execute(
            "SELECT DISTINCT code FROM stock_daily WHERE date >= ? ORDER BY code",
            (cutoff,)
        ).fetchall()
        mc.close()
        codes = [r[0] for r in rows]
        if not codes:
            # Fallback: all stocks
            # ⭐⭐ 2026-09-27（新立项）：**这里有两个错，而且它们是【同一个 `limit` 的两种语义】。**
            #   ⚠ 本文件的 `limit` 语义是 **「0 = ALL」** —— 见 `:27 TARGET_STOCKS = 0  # (0 = ALL)`
            #    与 `:169 f"... {TARGET_STOCKS or 'ALL'}"`，以及本函数末尾 `if limit > 0 else remaining`。
            #   ⛔ 而原式把这个 `0` 直接传进 `LIMIT ?` ⇒ ⭐ **SQLite 的 `LIMIT 0` 返回【零行】**
            #     ⇒ ⚠ **fallback 永远返回空** ⇒而调用方 `:189` 会打印
            #     「**All stocks up-to-date! Nothing to fetch.**」 ⇒ ⭐ **把「池子取不到」报成「全都做完了」**
            #     —— 又一次**假成功**（⚠ 触发条件 = 主路也空，即 `stock_daily` 近 14 天无数据 ⇒ 长假/停摆）。
            #   ✅ ① **`0` 翻译成 SQLite 的「无限制」`-1`**（⛔ 不是 `LIMIT 0`）。
            #   ✅ ② **顺带加 `ORDER BY code`** —— ⚠ 原来无序 ⇒ 与主路（`:67` 有 `ORDER BY code`）
            #      **行为不一致**：无序时「取哪一批」随 rowid 变，而 `remaining[:limit]` 正是按序切片
            #      ⇒ ⭐ **两路对「同一批」的定义不同**。
            mc = sqlite3.connect(str(market_db))
            _lim = limit if limit > 0 else -1
            codes = [r[0] for r in mc.execute(
                "SELECT code FROM stocks ORDER BY code LIMIT ?", (_lim,)).fetchall()]
            mc.close()

    if not codes:
        return []

    # Exclude already-done
    cutoff_date = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    done = set(r[0] for r in conn.execute(
        "SELECT code FROM _backfill_progress WHERE last_date >= ?", (cutoff_date,)
    ).fetchall())

    remaining = [c for c in codes if c not in done]
    return remaining[:limit] if limit > 0 else remaining


def fetch_sina_minute(code: str) -> list[dict]:
    """Fetch 5-min K-line from Sina. Returns list of bar dicts."""
    sc = _sina_code(code)
    url = (
        f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
        f"CN_MarketData.getKLineData?symbol={sc}&scale={SCALE}&ma=no&datalen={DATALEN}"
    )
    req = _req.Request(url, headers=HEADERS)
    try:
        with _req.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("gbk", errors="replace")
    except Exception as e:
        logger.debug("HTTP error for %s: %s", code, e)
        return []

    if not raw or raw.startswith("null") or "day" not in raw:
        return []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    bars = []
    for item in data:
        try:
            o = float(item.get("open", 0))
            h = float(item.get("high", 0))
            l = float(item.get("low", 0))
            c = float(item.get("close", 0))
            v = float(item.get("volume", 0))
            ts = str(item.get("day", ""))
            # Skip zombie bars: zero volume + flat price
            if v <= 0 and o == c == h == l:
                continue
            if not ts or c <= 0:
                continue
            bars.append({
                "timestamp": ts,
                "open": o, "high": h, "low": l,
                "close": c, "volume": v,
            })
        except (ValueError, TypeError):
            continue
    return bars


def store_bars(conn, code: str, bars: list[dict]) -> int:
    """Insert bars into minute_bars. Returns count inserted."""
    inserted = 0
    for b in bars:
        try:
            conn.execute(
                """INSERT OR IGNORE INTO minute_bars VALUES (?,?,?,?,?,?,?,?)""",
                (code, b["timestamp"], b["open"], b["high"],
                 b["low"], b["close"], b["volume"], 0.0)
            )
            inserted += 1
        except Exception:
            continue

    # Update progress
    last_date = bars[-1]["timestamp"][:10] if bars else "unknown"
    conn.execute(
        """INSERT OR REPLACE INTO _backfill_progress VALUES (?,?,?,?)""",
        (code, last_date, inserted, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    return inserted


def main():
    print("=" * 60)
    print("  Minute Bar Historical Backfill (Sina Finance)")
    print(f"  DB: {DB_PATH}  |  Scale: {SCALE}min  |  Lookback: ~{LOOKBACK_DAYS}d")
    print(f"  Max stocks: {TARGET_STOCKS or 'ALL'}  |  Delay: {DELAY_BETWEEN}s/req")
    print(f"  Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    conn = sqlite3.connect(str(DB_PATH))
    init_progress(conn)

    # Ensure minute_bars table exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS minute_bars (
            code TEXT, timestamp TEXT, open REAL, high REAL,
            low REAL, close REAL, volume REAL, amount REAL,
            PRIMARY KEY (code, timestamp)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mb_code ON minute_bars(code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mb_ts ON minute_bars(timestamp)")
    conn.commit()

    stocks = get_pending_stocks(conn, TARGET_STOCKS)
    if not stocks:
        print("\n  All stocks up-to-date! Nothing to fetch.")
        conn.close()
        return

    total_before = conn.execute("SELECT COUNT(*) FROM minute_bars").fetchone()[0]
    print(f"\n  Pending: {len(stocks)} stocks")
    print(f"  Bars before: {total_before:,}")
    print(f"  Est. time: {len(stocks) * DELAY_BETWEEN / 60:.0f} min\n")

    total_inserted = 0
    errors = 0
    t_start = time.time()

    for i, code in enumerate(stocks):
        try:
            bars = fetch_sina_minute(code)
            if bars:
                n = store_bars(conn, code, bars)
                total_inserted += n
            else:
                # Mark as attempted even if empty (avoids retry loops)
                # ⚠⚠ 2026-09-26（账本 `#127` 复核）：**这段行为是【有意】的，⛔ 我没改它。**
                #   同形代码也在 `scripts/backfill_daily.py` 里，但两者的**声明不同**：
                #     · **本文件**：上面这行注释逐字写着「avoids retry loops」⇒ ⭐ **有意不重试**；
                #     · `backfill_daily.py`：**没有**任何这样的声明 ⇒ 那里我改成了「失败 ⇒ 重试」。
                #   ⇒ ⭐ **修一类要全文复查 ≠ 同一处方的复制** —— 复查是问「这一处是不是同一个缺陷」，
                #     而这里答案是**不是**（意图不同）。
                #
                #   ⚠ 但它有一个**脆弱点**（仅可观测性，⛔ 不改行为）：`"empty"` 被写进
                #     `last_date` 列，而跳过判据是 `WHERE last_date >= ?`（**字符串序**）。
                #     它**是有效的**，但**靠的是巧合** —— `'e'` > `'2'` ⇒ `'empty'` 排在
                #     任何 ISO 日期之后。⚠ 也就是说：**它不是「被当成空」，是「被当成一个
                #     比所有日期都晚的日期」**。⇒ 若哪天有人把 marker 改成 `"0"` / `"skip"`，
                #     闸门会**静默失效**（`'0' < '2'` ⇒ 不再算已完成 ⇒ 反而开始重试循环）。
                #   ⚠ 实测（2026-09-26）：本表**没有**任何非 ISO 的 `last_date`（7184 行里 0 行）
                #     ⇒ ⭐ **这个脆弱点当前【未触发】**，所以⛔ 不动它、也不动查询侧。
                conn.execute(
                    "INSERT OR REPLACE INTO _backfill_progress VALUES (?,?,?,?)",
                    (code, "empty", 0, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
        except Exception as e:
            errors += 1
            logger.debug("Error on %s: %s", code, e)

        # Progress reporting
        if (i + 1) % BATCH_COMMIT == 0 or i == len(stocks) - 1:
            conn.commit()
            elapsed = time.time() - t_start
            rate = (i + 1) / max(elapsed, 1) * 60
            eta = (len(stocks) - i - 1) / max(rate, 1)
            print(f"  [{i+1:4d}/{len(stocks)}] {code:8s} +{total_inserted - (getattr(main, '_last_total', 0)):5d} | "
                  f"total={total_inserted:9,d} | {rate:4.0f}/min | ETA {eta:.0f}s")
            main._last_total = total_inserted  # type: ignore

        time.sleep(DELAY_BETWEEN)

    conn.commit()
    conn.close()

    elapsed = time.time() - t_start
    bars_after = sqlite3.connect(str(DB_PATH)).execute(
        "SELECT COUNT(*) FROM minute_bars").fetchone()[0]

    # 负面结论闸门: 回补 0 增量时, 别急着下「源没数据」, 先自动喊出还有哪些源没试。
    if bars_after == total_before and stocks:
        try:
            from src.utils.negative_claim_gate import gate_negative, render
            print("\n" + render(gate_negative(
                "Sina getKLineData 本次回补 0 增量(无分钟线数据)",
                domain="minute_bars",
                checked=["Sina getKLineData (scale=5)"])))
        except Exception:
            pass

    print(f"\n  {'=' * 56}")
    print(f"  DONE in {elapsed/60:.1f} min")
    print(f"  Bars: {total_before:,} → {bars_after:,}  (+{bars_after - total_before:,})")
    print(f"  Errors: {errors}")
    print("=" * 60)

# Static attribute for progress tracking
main._last_total = 0


if __name__ == "__main__":
    main()
