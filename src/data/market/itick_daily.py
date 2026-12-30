# -*- coding: utf-8 -*-
"""itick 全球行情日线采集 → itick_daily 表。

背景: itick(免费套餐, 5次/分)覆盖 FinAgent 真空域 —— 贵金属(伦敦金银)/美元指数/全球股指。
用途(record-only 观察层, 不写账本/不 place_order):
  - 贵金属 XAUUSD/XAGUSD → 宏观避险传感器(补 09-11 美国 CPI 金价崩盘盲点)的历史序列;
  - 美元指数 USDOLLAR → 外资风险偏好 / 人民币汇率压力;
  - 全球股指 SPX500/US30/NAS100/VOLX/HKG33/CHN50 → 海外 regime + 隔夜外盘历史。

数据口径(实测坑, 见 itick_client 契约):
  1. Free 套餐 limit 硬顶 10 根/请求, 5次/分 → 翻历史必须单数 kline + et 向前翻页, 慢;
  2. 批量 klines 忽略 et, 只回最新 ≤10 根(只用于每日增量快照);
  3. 历史深度不达 2016, 脚本自动向前翻到空为止(实测约 2025 中起, 以落库 first 为准)。

用法:
    python -m src.data.market.itick_daily                  # 全量回补(历史+最新, 9 标的)
    python -m src.data.market.itick_daily XAUUSD USDOLLAR  # 只回补指定标的
    python -m src.data.market.itick_daily --increment      # 每日增量(批量 klines 各取最新 10 根)
    python -m src.data.market.itick_daily --dry-run        # 只探活(不落库), 打印各标的根数/范围
"""

from __future__ import annotations

import sqlite3
import sys
import time
from datetime import datetime, timezone

from src.data.sources.itick_client import (
    KTYPE_DAY,
    history,
    kline,
    klines,
)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# (product, region, code, 中文名)
SYMBOLS = [
    ("forex",   "GB", "XAUUSD",   "伦敦金(美元/盎司)"),
    ("forex",   "GB", "XAGUSD",   "伦敦银(美元/盎司)"),
    ("indices", "GB", "USDOLLAR", "美元指数"),
    ("indices", "GB", "SPX500",   "标普500"),
    ("indices", "GB", "US30",     "道琼斯"),
    ("indices", "GB", "NAS100",   "纳指100"),
    ("indices", "GB", "VOLX",     "VIX恐慌指数"),
    ("indices", "GB", "HKG33",    "恒生指数"),
    ("indices", "GB", "CHN50",    "富时A50"),
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS itick_daily (
    product      TEXT NOT NULL,      -- 'forex'/'indices'
    symbol       TEXT NOT NULL,      -- 'XAUUSD'/'USDOLLAR' 等
    name         TEXT,               -- 中文名
    trade_date   TEXT NOT NULL,      -- 'YYYY-MM-DD' (UTC 自然日, 见模块 docstring 口径)
    open         REAL,
    high         REAL,
    low          REAL,
    close        REAL,
    volume       REAL,               -- 成交量(单位随标的)
    turnover     REAL,               -- 成交额(unit: tu, 部分标的为空)
    collected_at TEXT,
    PRIMARY KEY (product, symbol, trade_date)
)
"""


def _f(v):
    """float 或 None(NaN→None)。"""
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _date(ts_ms) -> str:
    """毫秒时间戳(UTC) → 'YYYY-MM-DD'。全球品种用 UTC 自然日切(交易日≈UTC 日)。"""
    return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def _date_to_ms(d: str) -> int:
    """'YYYY-MM-DD' → UTC 毫秒(当日 0 点)。续跑起点用。"""
    return int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def _existing_range(product: str, code: str) -> tuple[str | None, str | None]:
    """该标的已落库的 (最早, 最新) trade_date。无则 (None, None)。"""
    conn = sqlite3.connect(DB, timeout=30)
    try:
        row = conn.execute(
            "SELECT MIN(trade_date), MAX(trade_date) FROM itick_daily WHERE product=? AND symbol=?",
            (product, code)).fetchone()
        return (row[0], row[1]) if row else (None, None)
    finally:
        conn.close()


def _bar_to_row(product: str, symbol: str, name: str, b: dict) -> tuple:
    return (
        product, symbol, name, _date(b["t"]),
        _f(b.get("o")), _f(b.get("h")), _f(b.get("l")), _f(b.get("c")),
        _f(b.get("v")), _f(b.get("tu")), datetime.now().isoformat(),
    )


def _write(rows: list[tuple]) -> int:
    if not rows:
        return 0
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    try:
        conn.execute(_SCHEMA)
        conn.executemany(
            """INSERT OR REPLACE INTO itick_daily
               (product, symbol, name, trade_date, open, high, low, close,
                volume, turnover, collected_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            rows,
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def _fetch_symbol(product: str, region: str, code: str, name: str) -> tuple[int, str | None, str | None]:
    """流式翻一个标的全历史, 逐页落库。返回 (本次新增根数, 最早日期, 最新日期)。

    逐页(每页 ≤10 根)立刻 INSERT OR REPLACE, 不整标 collect —— 中途崩溃已落库的页不丢,
    且 DB 行数实时可见(可观测进度)。页序新→旧, 幂等键 (product,symbol,trade_date) 去重。

    续跑: 若该标的已落库 [min, max], 从 min 前一毫秒继续向前翻(跳过已拉历史),
    不再从头拉; 已落库的 max 作为最新日期保留。中断后重跑只补更早, 不重拉。
    """
    total = 0
    pages = 0
    min_date, max_date = _existing_range(product, code)
    first_date: str | None = None   # 最早(最后翻到的页第一根)
    last_date: str | None = max_date  # 最新(已落库最新; 续跑不丢)
    start_et: int | None = None
    if min_date:
        start_et = _date_to_ms(min_date) - 1  # 从已落库最早前一毫秒续翻
    for page in history(product, region, code, KTYPE_DAY, et=start_et):
        rows = [_bar_to_row(product, code, name, b) for b in page]
        total += _write(rows)
        pages += 1
        if last_date is None and rows:
            last_date = rows[-1][3]   # 无存量时, 第一页(最新)最后一根
        if rows:
            first_date = rows[0][3]   # 持续覆盖, 最旧页第一根=最早
        if pages % 10 == 0:
            print(f"    [{code}] 续写 {total} 根, 已翻到 {first_date}", flush=True)
    return total, first_date, last_date


def increment() -> dict:
    """每日增量: 批量 klines 各取最新 10 根(2 次调用: forex 一批 + indices 一批)。

    幂等 INSERT OR REPLACE; 只补最新 ≤10 根(批量 klines 忽略 et, 不能翻历史补缺口)。
    若中间漏了数天, 用全量 update() 翻页补缺口。"""

    result: dict = {}
    for product, codes in [("forex", ["XAUUSD", "XAGUSD"]),
                           ("indices", ["USDOLLAR", "SPX500", "US30", "NAS100",
                                        "VOLX", "HKG33", "CHN50"])]:
        name_by_code = {c: n for p, r, c, n in SYMBOLS if p == product}
        region = "GB"
        try:
            data = klines(product, region, codes, KTYPE_DAY, limit=10)
        except Exception as e:  # noqa: BLE001
            print(f"  [失败] {product} 批量增量: {str(e)[:100]}", flush=True)
            continue
        for code, bars in data.items():
            rows = [_bar_to_row(product, code, name_by_code.get(code, code), b)
                    for b in (bars or [])]
            n = _write(rows)
            result[code] = n
            if rows:
                print(f"  [OK] {code}: 增量 {n} 根, 最新 {rows[-1][3]}", flush=True)
    return result


def _probe() -> dict:
    """dry-run: 只拉最新 1 根探活, 不落库。返回 {code: 最新日期}。"""
    result: dict = {}
    for product, region, code, name in SYMBOLS:
        try:
            bars = kline(product, region, code, KTYPE_DAY, limit=1)
            latest = _date(bars[0]["t"]) if bars else "无数据"
            result[code] = latest
            print(f"  [探活] {code} {name}: 最新 {latest}", flush=True)
        except Exception as e:  # noqa: BLE001
            result[code] = f"失败 {str(e)[:60]}"
            print(f"  [失败] {code} {name}: {str(e)[:100]}", flush=True)
    return result


def update(symbols: list[str] | None = None) -> dict:
    """翻指定标的(默认全部)全历史并覆盖落库。返回 {symbol: 落库行数}。"""
    targets = [s for s in SYMBOLS if (not symbols or s[2] in symbols)]
    if not targets:
        print("[错误] 无匹配标的。可用:", [s[2] for s in SYMBOLS], flush=True)
        return {}

    result: dict = {}
    for product, region, code, name in targets:
        for attempt in range(2):
            try:
                n, first, last = _fetch_symbol(product, region, code, name)
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 0:
                    print(f"  [重试] {code} 失败({str(e)[:80]}), 重试一次…", flush=True)
                    time.sleep(3)
                    continue
                print(f"  [失败] {code} {name}: {str(e)[:100]}", flush=True)
                n, first, last = 0, None, None
        result[code] = n
        if n:
            print(f"  [OK] {code} {name}: 新增 {n} 根, {first} → {last}", flush=True)
        elif last:
            print(f"  [已完整] {code} {name}: 无新增(已到最早 {last})", flush=True)
        else:
            print(f"  [空] {code} {name}: 无数据", flush=True)
    return result


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = sys.argv[1:]
    t0 = time.time()

    if "--dry-run" in args:
        print("[开始] itick 探活(dry-run, 不落库), 9 标的", flush=True)
        _probe()
        print(f"[完成] 探活耗时 {time.time()-t0:.0f}s", flush=True)
        return

    if "--increment" in args:
        print("[开始] itick 每日增量(批量 klines)", flush=True)
        result = increment()
        print(f"[完成] 增量落库 {sum(result.values())} 条, 耗时 {time.time()-t0:.0f}s", flush=True)
        return

    symbols = [a for a in args if not a.startswith("--")] or None
    print(f"[开始] itick 全球行情日线回补, 标的: {symbols or '全部 9 个'}", flush=True)
    print(f"[提示] 5次/分限速, 全历史回补较慢(约 1~3 小时), 请后台运行", flush=True)
    result = update(symbols)
    print(f"[完成] 共落库 {sum(result.values())} 条, 耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
