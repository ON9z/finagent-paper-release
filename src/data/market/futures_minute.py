"""期货主连 1 分钟线抢拉 (tqsdk get_kline_data_series, trial 版可拉 2016 起)。

背景 (2026-09-16): tqsdk trial 版剩余 ~12 天到期(≈09-28)。到期前把 10 主连的 1 分钟线
历史全量抢下来落库, 源断后存量不受影响。可行性定案见 docs/tqsdk-minute-line-feasibility-20260916.md:

⚠⚠ 2026-10-06 一手实测订正：**trial 到期后源【没有】断**（账号落到【免费版】仍可取数）——
  ① `TqApi(auth=TqAuth(...))` 建连成功; ② 日线 2610 行回 2016-01-05; ③ 1 分钟线可取到 2026-09-30。
  ④ `get_kline_data_series` 按区间**仍可拉**缺的那些天（实测 IF 09-25~09-30 = 721 根, au = 1336 根）。
  ⭐ 存量现状（同次实测）：本表 `MAX(ts)` = **2026-09-24 14:59**（国债 T/TF/TS/TL 为 15:14）,
    而日历上 09-28/09-29/09-30 **都是交易日** ⇒ **有 3 个交易日的分钟线缺口**。
  ⚠ 「最新只到 09-24」不是源停了的证据; 「每日增量没跑到 09-30」另有其因（见账本）。
  ⇒ 本文件旧文里的「源断」措辞**已被实测推翻**（⛔ 不删史实，只作订正）。
  - get_kline_data_series("KQ.m@CFFEX.IF", 60, start_dt, end_dt) 按日期范围拉, 无 get_kline_serial 的
    data_length=10000 上限(那个只回 ~41 交易日@1min)。
  - 实测: IF 2020 全年 58320 根 5.4s; au 2020 全年 112755 根 9.8s。10 品种分钟线 ≈664 万根, 1~3 小时。

用法:
  python -m src.data.market.futures_minute            # 全量 10 主连 1min(2016 起)
  python -m src.data.market.futures_minute IF au      # 只抢指定品种
  python -m src.data.market.futures_minute IF --start 2024 --end 2026   # 限定年份

两个口径坑(与 futures_daily 日线同, 用数据前必须知道):
  1. 主连未复权: KQ.m@ 简单拼接历史合约, 换月日价格跳空, 跨换月收益率失真。
  2. 夜盘归当天: au/ag 有夜盘(21:00~02:30), 分钟线 datetime 是实际交易时刻(北京时间)。

观察层 record-only, 不写账本/不 place_order。
"""

from __future__ import annotations

import os
import sqlite3
import sys
import time
from datetime import date, datetime

DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

# 品种起始年(与 futures_daily 日线口径一致: 各品种主连最早可拉年份)
_START_YEAR = {
    "IF": 2016, "IC": 2016, "IH": 2016, "IM": 2022,
    "T": 2016, "TF": 2016, "TS": 2018, "TL": 2023,
    "au": 2016, "ag": 2016,
}
# 抢拉截止(不含未来; ⚠ 2026-10-06 实测: 「之后源断」这个前提【不成立】—— 免费版仍可取数)
_END_DATE = date(2026, 9, 16)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS futures_minute (
    symbol      TEXT NOT NULL,      -- 'IF'/'au' 等品种码
    exchange    TEXT NOT NULL,      -- 'CFFEX'/'SHFE'
    name        TEXT,               -- 中文名
    ts          TEXT NOT NULL,      -- K线起点时间 'YYYY-MM-DD HH:MM:SS'(北京时间)
    open        REAL,
    high        REAL,
    low         REAL,
    close       REAL,
    volume      REAL,               -- 成交量(手)
    open_oi     REAL,               -- 开盘持仓量(手)
    close_oi    REAL,               -- 收盘持仓量(手)
    collected_at TEXT,
    PRIMARY KEY (symbol, ts)
)
"""


def _load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    for p in [r"C:/Users/<USER>\finagent\.env", ".env"]:
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env.setdefault(k, v)
            break
    return env


def _f(v):
    try:
        x = float(v)
        return None if x != x else x
    except (TypeError, ValueError):
        return None


def _build_api():
    from tqsdk import TqApi, TqAuth
    env = _load_env()
    user, pwd = env.get("TQ_USER", ""), env.get("TQ_PASSWORD", "")
    if not user or not pwd:
        raise RuntimeError("缺少 TQ_USER/TQ_PASSWORD(见 .env)。")
    return TqApi(auth=TqAuth(user, pwd))


def _year_blocks(start_year: int, end_year: int) -> list[tuple[date, date]]:
    """按自然年切块。首块=起始年全年, 末块=截止年 1/1 到 _END_DATE。"""
    blocks = []
    for y in range(start_year, end_year + 1):
        s = date(y, 1, 1)
        e = min(date(y, 12, 31), _END_DATE)
        if s <= e:
            blocks.append((s, e))
    return blocks


def _fetch_block(api, kq_code: str, s: date, e: date) -> list[tuple]:
    """拉一块(一年) 1 分钟线, 归一化为落库行列表。"""
    from tqsdk.tafunc import time_to_datetime
    kl = api.get_kline_data_series(kq_code, 60, s, e)
    klc = kl.dropna(subset=["close"])
    rows = []
    for _, r in klc.iterrows():
        dt = r["datetime"]
        if dt != dt:  # NaN 占位
            continue
        ts = time_to_datetime(int(dt)).strftime("%Y-%m-%d %H:%M:%S")
        rows.append((
            ts, _f(r["open"]), _f(r["high"]), _f(r["low"]), _f(r["close"]),
            _f(r["volume"]), _f(r["open_oi"]), _f(r["close_oi"]),
        ))
    return rows


def _write(symbol: str, exchange: str, name: str, rows: list[tuple]) -> int:
    if not rows:
        return 0
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        conn.execute(_SCHEMA)
        conn.executemany(
            """INSERT OR REPLACE INTO futures_minute
               (symbol, exchange, name, ts, open, high, low, close,
                volume, open_oi, close_oi, collected_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(symbol, exchange, name, ts, o, h, lo, c, v, oi, ci,
              datetime.now().isoformat()) for (ts, o, h, lo, c, v, oi, ci) in rows],
        )
        conn.commit()
    finally:
        conn.close()
    return len(rows)


def update(symbols: list[str] | None = None, start: int | None = None,
           end: int | None = None) -> dict:
    """抢拉指定品种 1 分钟线全历史, 覆盖落库。返回 {symbol: 落库行数}。"""
    from src.data.market.futures_daily import FUTURES
    targets = [f for f in FUTURES if (not symbols or f[0] in symbols)]
    if not targets:
        print("[错误] 无匹配品种。可用:", [f[0] for f in FUTURES], flush=True)
        return {}

    api = _build_api()
    result: dict = {}
    try:
        for symbol, exchange, kq, name in targets:
            sy = start or _START_YEAR.get(symbol, 2016)
            ey = end or _END_DATE.year
            blocks = _year_blocks(sy, ey)
            total = 0
            print(f"[{symbol}] {name} 抢拉 {sy}~{ey}, {len(blocks)} 块…", flush=True)
            for s, e in blocks:
                rows = []
                for attempt in range(2):
                    try:
                        rows = _fetch_block(api, kq, s, e)
                        break
                    except Exception as ex:  # noqa: BLE001
                        if attempt == 0:
                            print(f"    [重试] {s}~{e} 失败({str(ex)[:70]}), 重试…", flush=True)
                            time.sleep(3)
                            continue
                        print(f"    [跳过] {s}~{e}: {str(ex)[:90]}", flush=True)
                        rows = []
                n = _write(symbol, exchange, name, rows)
                total += n
                if n:
                    print(f"    {s}~{e}: {n} 根 (累计 {total})", flush=True)
                time.sleep(1)  # 块间限流, 防 trial 连续调用触发限频
            result[symbol] = total
            print(f"  [完成] {symbol} {name}: 共 {total} 根", flush=True)
    finally:
        try:
            api.close()
        except Exception:
            pass
    return result


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = sys.argv[1:]
    symbols, start, end = [], None, None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--start":
            start = int(args[i + 1]); i += 2
        elif a == "--end":
            end = int(args[i + 1]); i += 2
        else:
            symbols.append(a); i += 1
    t0 = time.time()
    print(f"[开始] 期货主连 1 分钟线抢拉, 品种: {symbols or '全部 10 个'}", flush=True)
    result = update(symbols or None, start, end)
    total = sum(result.values())
    print(f"[完成] 共落库 {total} 根, 耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
