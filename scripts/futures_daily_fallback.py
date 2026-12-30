#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""期货主连日线 **akshare 回退源** → `futures_daily`（建时为「tqsdk 2026-09-29 到期后的接替」）。

## 为什么要它
`src/data/market/futures_daily.py`（tqsdk 路径）是 `futures_daily` 的**唯一写者**；
`scripts/pull_all_futures.py:163` 也是 tqsdk。
⇒ 建这个脚本时的前提是「**tqsdk trial 09-29 到期后，日线增量直接断**」。
登记表里的 `fallback = baostock / akshare` **是一个字符串，不是代码** ⇒ 本文件把它落成代码。

⚠⚠ **2026-10-06 一手实测订正 —— 上面那条前提【不成立】**：
  `tqsdk/auth.py:73` 逐字定义免费用户返回到期时间 `2099-12-31`（「权限永不到期」）；
  实测本账号 `auth._product_type == 'free'` · `expire_datetime == 2099-12-31` ·
  `_grants['expiry_date'] == '20260929002759'`（trial 票 09-29 00:27 过期）·
  `features` 18 项（含 `futr`/`sec`/`opt`/`tq_rank`）。
  ⇒ **trial 过期后落到免费版，日线/分钟线/tick 全都还在取**（日线 2610 行回 2016-01-05；
  `futures_daily` 表 `MAX(trade_date)=2026-09-30` = 节前最后交易日）。
  ⇒ ⭐ 本脚本**仍有用**，但用途变了：不是「到期后的接替」，而是**口径不同的第二源**
  （独立核对 / tqsdk 真停时的备用）。⚠ 且 2026-10-05 实测它**眼下顶不上**：
  `--reconcile --limit 5` 报「45 个比对、**36 个不一致，全在 `open`**」⇒ **不可 `--apply`**
  （会把两口径混进同一列）。详情见账本 `P1-4`。

## 三条已实测的前提（不是推断，2026-09-21）
1. **接口可用**：`ak.futures_main_sina(symbol="V0", …)` 与 `ak.futures_zh_daily_sina("V0")`
   都能取到，末行 2026-09-18。
2. **映射可用**：`futures_daily.symbol`（品种码，如 `AP`/`RB`/`IF`）+ `"0"` = sina 主连码。
   实测 6/6 品种、覆盖全部 6 个交易所（CZCE/DCE/SHFE/CFFEX/GFEX/INE）。
3. **OI 不是缺口**：`futures_daily` 的 `open_oi` 与 `close_oi` **是同一个量**——
   不变式 `open_oi[后一日] == close_oi[前一日]` 实测 **175,028/175,028 = 100.00%**（88 品种零例外）。
   ⇒ sina 只给一个 `hold`（持仓量），**它能同时填两列**（`open_oi[今日] = close_oi[昨日] = hold[昨日]`）。
   ⇒ **替代是等价的，不是降级。**

## 用法
    python scripts/futures_daily_fallback.py --reconcile   # **先跑这个**：拿重叠段对账，不写库
    python scripts/futures_daily_fallback.py --apply       # 对账通过后才允许写

⚠ **默认 `--reconcile`**（只读）。
   ⚠ **`--apply` 不做强制校验** —— 本脚本**不记得**你有没有跑过对账（无状态）。
     **⇒ "先对账"是使用者的纪律，不是代码的保证。** 实测过一次：对账报 22/30 不一致
       （两源 `open` 口径不同），**那次若直接 `--apply`，`open` 早被混进来了。**
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TABLE = "futures_daily"


# ⚠ 提成**模块常量**（不是内联在循环里）：这样喂靶可以直接 import 它，
#   **不会出现"文件里一条、测试里抄一条"的两份实现**（抄的那份必然漂移，而且漂得无声）。
# 三条"不要"叠在一起，每条都是踩过的：
#   ① 不用 `INSERT OR REPLACE`（整行替换 ⇒ 会把已有的 `open` 抹成 NULL）
#   ② 不对已存在的行 `DO UPDATE`（会把 high/low/close 换成 akshare 的而 `open` 仍是 tqsdk 的
#      ⇒ 同一行两种口径，而 `src` 只能写一个值 ⇒ **标注欠描述**，比不标注更坏）
#   ③ ⇒ **只插入新日期；已存在的一律不动**（`DO NOTHING`）
#      —— 本回退的意义是"填 tqsdk 不再提供的日子"，不是"覆盖 tqsdk"。
# ⚠ `open` 写 NULL：两源 `open` 只有 13~16% 一致、根因未定（四个解释全被数据否掉），
#    **不填**才不会把未标注的口径混进同一列。NULL 是诚实的缺失。
# ⚠ `src` 写字面量 'akshare'（该列 2026-09-21 起存在；存量 175,116 行已回填 'tqsdk'）。
INSERT_SQL = (
    "INSERT INTO futures_daily "
    "(symbol,exchange,name,trade_date,open,high,low,close,volume,open_oi,close_oi,"
    " collected_at,src) "
    "VALUES (?,?,?,?,NULL,?,?,?,?,?,?,?, 'akshare') "
    "ON CONFLICT(symbol,trade_date) DO NOTHING"
)


def _sina_daily(code: str):
    """取一个品种的主连日线。返回 [(date, open, high, low, close, volume, hold), ...] 升序。"""
    import akshare as ak
    df = ak.futures_zh_daily_sina(symbol=code + "0")
    out = []
    for _, r in df.iterrows():
        out.append((str(r["date"])[:10], float(r["open"]), float(r["high"]), float(r["low"]),
                    float(r["close"]), float(r["volume"]), float(r["hold"])))
    out.sort(key=lambda x: x[0])
    return out


def reconcile(conn, codes, lookback: int, tol: float) -> int:
    """重叠段对账：同一 (symbol, date) 两边都有的，比 OHLCV + 持仓量。"""
    bad_total = cmp_total = 0
    for sym in codes:
        rows = _sina_daily(sym)
        if not rows:
            print(f"    ⚠️ {sym}: sina 无数据")
            continue
        recent = rows[-lookback:]
        for d, o, h, lo, c, v, hold in recent:
            cur = conn.execute(
                f"SELECT open,high,low,close,volume,close_oi FROM {TABLE} "
                "WHERE symbol=? AND trade_date=?", (sym, d)).fetchone()
            if cur is None:
                continue
            cmp_total += 1
            diffs = []
            for label, a, b in (("open", o, cur[0]), ("high", h, cur[1]), ("low", lo, cur[2]),
                                ("close", c, cur[3]), ("volume", v, cur[4]), ("close_oi", hold, cur[5])):
                if a is None or b is None:
                    continue
                if abs(float(a) - float(b)) > tol:
                    diffs.append(f"{label}: sina={a} vs db={b}")
            if diffs:
                bad_total += 1
                print(f"    ❌ {sym} {d}  " + " | ".join(diffs[:3]))
        print(f"    {sym:<6} 比对 {len(recent)} 日")
        time.sleep(0.15)
    print(f"\n  ⇒ 重叠段比对 {cmp_total} 个 (品种,日)，**不一致 {bad_total} 个**")
    if cmp_total == 0:
        print("  ⚠️ 没有任何重叠 ⇒ 对账**无效**（不能据此认为一致）")
        return 1
    return 0 if bad_total == 0 else 1


def apply_rows(conn, codes, lookback: int) -> int:
    """写入。⚠ 只在 reconcile 通过后调用。

    ⚠ 返回值是**真正插入的行数**（`conn.total_changes` 差），不是**尝试写入的行数**。
      第一版 `ins += 1` 数的是尝试 ⇒ 实测报「写入 10 行」而库里只 +4 行
      （6 行被 `DO NOTHING` 挡下）—— **把尝试当结果是本项目反复记的那类**。
    """
    ins = 0
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    for sym in codes:
        meta = conn.execute("SELECT exchange,name FROM futures_daily WHERE symbol=? LIMIT 1",
                            (sym,)).fetchone()
        ex = meta[0] if meta else ""
        nm = meta[1] if meta else sym
        rows = _sina_daily(sym)
        win = rows[-lookback:]
        prev_hold = None
        _before = conn.total_changes          # ⚠ 记「提交前」的累计改动数
        for d, o, h, lo, c, v, hold in win:
            conn.execute(
                INSERT_SQL,
                (sym, ex, nm, d, h, lo, c, v, prev_hold, hold, now))
            prev_hold = hold          # 供下一行推 open_oi
        # ⚠ **每品种一提交**（原来是全部跑完才 commit）：
        #   ① 缩短单次持锁时长（抢拉在写同库，窗口实测会波动到 >60s）
        #   ② 中途失败时**已完成的品种保留**，且因为 DO NOTHING ⇒ 重跑幂等
        conn.commit()
        ins += conn.total_changes - _before   # ⚠ 真实插入数（DO NOTHING 的不计入）
        time.sleep(0.15)
    return ins


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reconcile", action="store_true", help="只对账不写库（默认）")
    ap.add_argument("--apply", action="store_true", help="真的写（需先跑过 --reconcile）")
    ap.add_argument("--limit", type=int, default=8, help="对账/写入的品种数（默认 8，全量用 0=全部）")
    ap.add_argument("--lookback", type=int, default=10, help="每品种取最近 N 个交易日")
    ap.add_argument("--tol", type=float, default=1e-6)
    a = ap.parse_args()

    conn = sqlite3.connect(DB, timeout=60)
    # ⚠ 60s **实测不够**（2026-09-21 冒烟测试报 `database is locked`）；
    #   而同一时刻单独测 `BEGIN IMMEDIATE` 是 17.6s ⇒ **这个窗口是波动的（17.6s ~ >60s），不是固定值**。
    #   ⇒ 提到 180s（与迁移脚本一致；抢拉自己用 120s）。**这是今早竞价采集失败的同一机制。**
    conn.execute("PRAGMA busy_timeout=180000")
    all_codes = [r[0] for r in conn.execute(
        f"SELECT DISTINCT symbol FROM {TABLE} ORDER BY symbol")]
    codes = all_codes if not a.limit else all_codes[:a.limit]
    print(f"  库 = {DB}")
    print(f"  品种 = {len(codes)}/{len(all_codes)}  回溯 {a.lookback} 个交易日\n")

    if a.apply:
        print("[apply] 写入模式")
        n = apply_rows(conn, codes, a.lookback)
        print(f"  ✅ 写入 {n} 行")
        conn.close()
        return 0

    print("[reconcile] 重叠段对账（不写库）")
    rc = reconcile(conn, codes, a.lookback, a.tol)
    conn.close()
    print("\n  ⇒ " + ("✅ 对账通过 ⇒ 可以 --apply" if rc == 0 else "❌ 未通过 ⇒ **不要 --apply**"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
