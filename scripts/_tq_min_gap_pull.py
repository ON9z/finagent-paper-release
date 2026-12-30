# -*- coding: utf-8 -*-
"""tqsdk 分钟线【只补缺口】—— 09-28 源到期前的最后窗口（2026-09-27 建）。

⚠ 2026-10-06 订正：trial 到期后账号落到【免费版】，**源没有断**（一手实测见
  `src/data/market/futures_daily.py` 模块 docstring）⇒ 「最后窗口」这个前提**已作废**，
  本脚本的补缺口**逻辑**仍然有效（它是「只补缺口」的判据，与到期无关），只是不再紧急。


## 为什么需要它（⚠ 不是「再跑一遍」就行）

`scripts/pull_all_futures_minute.py` 的**续跑判据是对的**（`:151 incomplete_symbols`：
「末条时间戳 vs END」，修 09-17 `#127`），但**执行粒度是错的方向**：`:246` 的块是

    blocks = [(date(y,1,1), min(date(y,12,31), END)) for y in range(y0, END.year + 1)]

⇒ 从品种**最早年份**重拉全部（88 品种 × 11 块）。⭐ 判据修对了、**代价没修** ⇒ 每次续跑
都要重拉全史 ⇒ 这就是它 docstring 自记「含落库+限流约 **5~20h**」的来源。
⚠ 而源 **09-28 到期** ⇒ 那条路**跑不完**。

本脚本只改【区间】：`[本品种 MAX(ts) - 1 天, END]` ⇒ **1 块/品种**，分钟级完成。

## ⛔ 不造第二个实现

`discover` / `fetch_block` / `write_min` / `_load_env` / `_f` / `END` 全部 **import 复用**
（那些已由 `_calib_tqsdk_ranking_cost.py` 实测校准过：时间戳量纲、交易所覆盖、CZCE 三位码…）。
⚠ 本文件**只**负责「算区间 + 循环 + 落库」，⛔ 不碰取数与解析。

## 幂等

`write_min` 用 `INSERT OR REPLACE` ⇒ 重跑无害（重叠一天是**有意**的余量）。

## 用法

    python scripts/_tq_min_gap_pull.py --probe        # 只拉【1 个】品种，验源是否还活着
    python scripts/_tq_min_gap_pull.py                # 全部缺口品种
    python scripts/_tq_min_gap_pull.py --limit 5      # 只做前 5 个（冒烟）
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sqlite3
import sys
import time

sys.path.insert(0, ".")
sys.path.insert(0, "scripts")

import pull_all_futures_minute as M  # noqa: E402  ⭐ 复用已校准的实现

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def gap_start(conn, symbol: str) -> _dt.date | None:
    """本品种该从哪天开始补：`MAX(ts)` 的**日期**减 1 天（重叠一天作余量）。"""
    r = conn.execute(
        "SELECT MAX(ts) FROM futures_minute WHERE symbol=?", (symbol,)).fetchone()
    if not r or not r[0]:
        return None
    d = _dt.date.fromisoformat(str(r[0])[:10])
    return d - _dt.timedelta(days=1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="只拉 1 个品种，验证源可用")
    ap.add_argument("--limit", type=int, default=0, help="只做前 N 个（0 = 全部）")
    ap.add_argument("--symbols", default="", help="逗号分隔，只做这些")
    args = ap.parse_args()

    from tqsdk import TqApi, TqAuth

    env = M._load_env()
    if not env.get("TQ_USER") or not env.get("TQ_PASSWORD"):
        M._log("缺少 TQ_USER/TQ_PASSWORD")
        return 2

    conn = sqlite3.connect(M.DB, timeout=60)
    conn.execute("PRAGMA busy_timeout=300000")
    conn.execute("PRAGMA journal_mode=WAL")

    end = M.END
    M._log("=== 缺口补拉开始 | END=%s | 库=%s ===" % (end, M.DB))

    api = TqApi(auth=TqAuth(env["TQ_USER"], env["TQ_PASSWORD"]))
    try:
        prods = M.discover(api)                      # ⭐ 复用
        by_sym = {p[0]: p for p in prods}
        have = [r[0] for r in conn.execute(
            "SELECT DISTINCT symbol FROM futures_minute ORDER BY symbol").fetchall()]

        todo = []
        for sym in have:
            p = by_sym.get(sym)
            if p is None:
                M._log("  ⚠ 库里有但 discover 没有: %s ⇒ 跳过（⛔ 不猜它的 kq_code）" % sym)
                continue
            s0 = gap_start(conn, sym)
            if s0 is None or s0 > end:
                continue
            todo.append((sym, p[1], p[2], p[3], s0))

        if args.symbols:
            want = {x.strip() for x in args.symbols.split(",") if x.strip()}
            todo = [t for t in todo if t[0] in want]
        if args.probe:
            todo = todo[:1]
        elif args.limit:
            todo = todo[:args.limit]

        M._log("缺口品种 %d 个 ⇒ 计划补拉" % len(todo))
        t0 = time.time()
        grand = 0
        failed: list = []          # 取数抛异常（重试后仍失败）
        empty_known: list = []     # 取回 0 行
        for i, (sym, ex, code, name, s0) in enumerate(todo, 1):
            rows = None
            err = ""
            for attempt in (1, 2):
                try:
                    rows = M.fetch_block(api, code, s0, end)     # ⭐ 复用
                    break
                except Exception as e:                          # noqa: BLE001
                    err = "%s: %s" % (type(e).__name__, str(e)[:70])
                    if attempt == 1:
                        time.sleep(3)
                        continue
                    M._log("  %s 失败: %s" % (sym, err))
            if rows is None:
                # ⚠ 异常 ⇒ 不写库。原来写 `rows=[]` ⇒ 会落成"0 根", 与"源说没有"同形。
                failed.append((sym, err))
                M._log("  [%d/%d] ❌ %-6s %-8s 取数失败 ⇒ 未写库" % (i, len(todo), sym, name))
                time.sleep(1)
                continue
            got = M.write_min(conn, sym, ex, name, rows)          # ⭐ 复用（幂等）
            conn.commit()
            grand += got
            # ⭐ 判据: 本脚本的 todo **全部来自** `futures_minute` 里已有的 symbol
            #   (见上方 `have` / `gap_start`) ⇒ 这里的空**恒为异常** ——
            #   ⛔ 不是"新品种没数据"。这是双向判据在本总体上的退化形（总体本身就只含既有品种）。
            if not rows:
                empty_known.append(sym)
                M._log("  [%d/%d] ❌ %-6s %-8s %s..%s → 0 根, 而库内已有该品种 "
                       "⇒ ⚠ 上游异常, 需人看" % (i, len(todo), sym, name, s0, end))
            else:
                M._log("  [%d/%d] %-6s %-8s %s..%s → %6d 根（累计 %d | %.1fmin）"
                       % (i, len(todo), sym, name, s0, end, got, grand,
                          (time.time() - t0) / 60))
            time.sleep(1)                                        # 块间限流
        if failed or empty_known:
            M._log("❌ 异常: 取数失败=%d %s | 取回空=%d %s ⇒ ⛔ 本次结果【不可当作'已补齐'】"
                   % (len(failed), [s for s, _ in failed], len(empty_known), empty_known))
            M._log("完成(有异常): %d 根, 耗时 %.1fmin" % (grand, (time.time() - t0) / 60))
            return 3
        M._log("✅ 完成: %d 根, 耗时 %.1fmin" % (grand, (time.time() - t0) / 60))
    finally:
        try:
            api.close()
        except Exception:
            pass
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
