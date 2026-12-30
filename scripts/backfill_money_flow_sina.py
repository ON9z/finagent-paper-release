#!/usr/bin/env python
"""回补 money_flow_daily 历史: 新浪 zjlrqs 全历史(2010→今) → 主力/超大单/大单占比。

为什么: 东财 push2his fflow/daykline 只有 ~120 交易日(6 个月), money_flow_daily 现仅
2026-02-06 起, 不足以 train/test 资金流因子(家族 A)。新浪 zjlrqs 一次请求返回全历史。

字段映射(已核实 vs 东财 money_flow_daily 口径, 600519 2026-08-28 对过账):
  main_net(%)    = ratioamount * 100     主力净流入占比(主力=超大单+大单)
  super_large(%) = r0_ratio * 100        超大单净流入占比
  large(%)       = main_net - super_large 大单
  medium/small   = 0.0                    zjlrqs 无中单/小单拆分(东财 6 月窗口有真值, 旧日期为 0)

节流: ~1.2 req/s + jitter; 456/RemoteDisconnected 封禁 → 冷却 120s 再续。
断点续跑: 已回补(date < '2024-01-01' 有行)则跳过。回补窗口 date >= 2016-01-01(因子大赛 5 年窗口 2021-2026, 留 2016-2020 滚动热身)。

用法:
  python scripts/backfill_money_flow_sina.py            # 全量续跑
  python scripts/backfill_money_flow_sina.py --limit 50 # 只跑 50 只(冒烟/分片)
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ZJLRQS_URL = ("http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
              "MoneyFlow.ssl_qsfx_zjlrqs?daima={daima}")
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "http://finance.sina.com.cn"}
BACKFILL_SINCE = "2016-01-01"   # 回补下限(因子大赛 5 年窗口 2021-2026, 留 2016-2020 滚动热身)
RESUME_MARKER = "2024-01-01"    # 已回补判据: 有 date < 此(即 2016-2023 已填) 的行即跳过
MIN_INTERVAL = 1.1              # 秒, 单请求间隔(1.1s + jitter ≈ 0.8 req/s, 远低于封禁阈值)
BAN_COOLDOWN = 120.0            # 封禁冷却秒


def sina_prefix(code: str) -> str:
    c = code[0]
    if c in ("6", "9", "5"):
        return "sh"
    if c in ("4", "8"):
        return "bj"
    return "sz"  # 0/1/2/3


def _f(v) -> float:
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return 0.0


def fetch_history(code: str) -> list[dict]:
    url = ZJLRQS_URL.format(daima=sina_prefix(code) + code)
    req = urllib.request.Request(url, headers=HEADERS)
    raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8")
    data = json.loads(raw)
    rows = []
    for d in data:
        dt = (d.get("opendate") or "")[:10]
        if not dt or dt < BACKFILL_SINCE:
            continue
        main = _f(d.get("ratioamount")) * 100.0
        super_large = _f(d.get("r0_ratio")) * 100.0
        rows.append((code, dt, round(main, 2), round(super_large, 2),
                     round(main - super_large, 2), 0.0, 0.0))
    return rows


def universe(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT code FROM stock_daily_qfq "
        "WHERE code NOT LIKE '5%' AND code NOT LIKE '1%' ORDER BY code").fetchall()
    return [r[0] for r in rows]


def already_done(conn: sqlite3.Connection, code: str) -> bool:
    n = conn.execute(
        "SELECT COUNT(*) FROM money_flow_daily WHERE symbol=? AND date < ?",
        (code, RESUME_MARKER)).fetchone()[0]
    return n > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 只(0=全量)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    conn = sqlite3.connect(DB); conn.execute("PRAGMA busy_timeout=30000")
    codes = universe(conn)
    todo = [c for c in codes if not already_done(conn, c)]
    if args.limit:
        todo = todo[:args.limit]
    print(f"宇宙 {len(codes)} 只, 待回补 {len(todo)} 只  @ {datetime.now():%Y-%m-%d %H:%M:%S}",
          flush=True)

    banned_until = 0.0
    done = skipped = failed = 0
    t0 = time.time()
    for i, code in enumerate(todo):
        # 封禁冷却
        now = time.time()
        if now < banned_until:
            wait = banned_until - now
            print(f"  [封禁冷却] 睡 {wait:.0f}s  @ {datetime.now():%H:%M:%S}", flush=True)
            time.sleep(wait)
        try:
            rows = fetch_history(code)
            if rows:
                conn.executemany(
                    "INSERT OR REPLACE INTO money_flow_daily "
                    "(symbol,date,main_net,super_large,large,medium,small) "
                    "VALUES (?,?,?,?,?,?,?)", rows)
                conn.execute(
                    "INSERT OR REPLACE INTO _sina_mf_progress (code,bars_inserted,updated_at) "
                    "VALUES (?,?,datetime('now','localtime'))", (code, len(rows)))
                conn.commit()
                done += 1
            else:
                skipped += 1
        except Exception as e:
            failed += 1
            es = str(e)
            # 封禁信号: 服务器主动断连/456 → 冷却, 不重试加深封禁
            if "Remote end closed" in es or "RemoteDisconnected" in es or "456" in es or "403" in es:
                banned_until = time.time() + BAN_COOLDOWN
                print(f"  ⚠ 封禁({es[:60]}) @ {datetime.now():%H:%M:%S}, 冷却 {BAN_COOLDOWN}s",
                      flush=True)
            else:
                if failed <= 5:
                    print(f"  ✗ {code}: {type(e).__name__} {es[:80]}", flush=True)
        if (i + 1) % 50 == 0:
            rate = (i + 1) / max(time.time() - t0, 1e-9)
            print(f"  进度 {i+1}/{len(todo)} done={done} skip={skipped} fail={failed} "
                  f"({rate:.2f}只/s) @ {datetime.now():%H:%M:%S}", flush=True)
        # 节流
        time.sleep(MIN_INTERVAL + random.uniform(0, 0.6))

    # 负面结论闸门: 回补 0 只时, 别急着下「源没数据」, 先自动喊出还有哪些源没试。
    if done == 0 and todo:
        try:
            from src.utils.negative_claim_gate import gate_negative, render
            print("\n" + render(gate_negative(
                "新浪 zjlrqs 本次回补 0 只(无资金流数据)",
                domain="money_flow",
                checked=["新浪 zjlrqs"])))
        except Exception:
            pass

    print(f"完成: done={done} skip={skipped} fail={failed} 耗时 {(time.time()-t0)/60:.1f}min",
          flush=True)
    conn.close()


if __name__ == "__main__":
    main()
