#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A97 定向回补 —— 只重取 `money_flow_daily` 里【口径≠DECIMAL】的存量行，从东财 push2his。

## 为什么是这一批（2026-10-07 一手实测，⛔ 不是推断）

`date >= '2026-05-01'` 且 `money_flow_caliber(...) != decimal_pct` 的行 = **18,147 行**，
跨 1,930 个代码、104 个交易日。分三类：
  · 甲类 15,063 (83%)：主力/超大/大恰为 0.0，中/小是真实小数 ← **主力档整段塌成 0**
  · 乙类  1,491 ( 8%)：三列非全 0 但超大恒 0.0
  · 丙类  1,593 ( 9%)：旧口径签名（整百分点）

## 为什么可回补（实测）

写入者指纹（`medium/small == 0` ⇒ datacenter 日采集；`≠ 0` ⇒ push2his 回补）：
  · ETF/LOF：push2his 写 160,270 行，**其中 90.31% 是 DECIMAL**
  · 股票  ：push2his 写 538,775 行，**其中 99.81% 是 DECIMAL**
⇒ 源对同一批代码**多数时候给真值** ⇒ A 档是**源偶发塌陷**，⛔ 不是「源端没有」。
  样例 `159106`：05-06..05-11 主力三列全 0，05-12 起同代码恢复正常。

## 到期日

东财只保留**最近 120 个交易日**。实测窗口起点 = 2026-04-09。
⇒ A 档最早那批（2026-05-06）在 **2026-10-30** 之后从源侧永久消失。⚠ 过期不可回补。

## 两条硬规矩（本仓实测教训）

1. ⛔ **绝不把「更差的值」写回去** —— 只在新值口径 = DECIMAL 时才 UPDATE。
2. ⭐ **强制 IPv4** —— 本机到 push2his 的 IPv6 edge 实测 5/5 静默不回包（连上后 recv=0 字节），
   而 `getaddrinfo` 把 IPv6 排在前面 ⇒ 走默认解析会被静默拖死（表现为 RemoteDisconnected）。

## 节流

东财阈值 >5 req/s 或 ≥200 req/min（`money_flow.py` 逐字）。本件 2 并发 × ≥1.5s/req
≈ 70 req/min ⇒ 1,930 只 ≈ **28 分钟**。⛔ 检测到 RemoteDisconnected **立即全停**，
⛔ 不空转（空转会把封禁加深、并把「全东财域」一起封掉）。

## 用法

    python -X utf8 scripts/backfill_money_flow_a97.py --limit 5     # 冒烟（⚠ 必须核值不核行数）
    python -X utf8 scripts/backfill_money_flow_a97.py --dry-run     # 只报计划
    python -X utf8 scripts/backfill_money_flow_a97.py               # 全跑（可断点续跑）
"""
from __future__ import annotations

import argparse
import json
import random
import socket
import sqlite3
import sys
import threading
import time
from datetime import datetime

sys.path.insert(0, ".")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
PROGRESS = r"C:/Users/<USER>\finagent\logs\tmp\_345\a97_backfill_progress.txt"
WIN0 = "2026-05-01"
UT = "fa5fd1943c7b386f172d6893dbf28f45"
F1 = "f1,f2,f3,f7"
F2 = "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"
URL = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
       "?lmt=0&klt=101&secid={market}.{code}&fields1=%s&fields2=%s&ut=%s" % (F1, F2, UT))
HEADERS = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
           "Referer": "https://data.eastmoney.com/"}

# ── ⭐ 强制 IPv4（IPv6 edge 静默不回包）───────────────────────────────
_orig_gai = socket.getaddrinfo
socket.getaddrinfo = lambda h, p, f=0, t=0, pr=0, fl=0: _orig_gai(h, p, socket.AF_INET, t, pr, fl)

from src.data.money_flow import money_flow_caliber, MONEY_FLOW_CALIBER_DECIMAL  # noqa: E402


def _market(code: str) -> int:
    return 1 if code[0] in "569" else 0


def log(msg: str) -> None:
    line = "[%s] %s" % (datetime.now().strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_targets() -> dict:
    """{symbol: [date, ...]} —— 窗内口径≠DECIMAL 的 (symbol, date)。"""
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    out: dict = {}
    for s, d, m, sl, l, md, sm in con.execute(
            "SELECT symbol,date,main_net,super_large,large,medium,small "
            "FROM money_flow_daily WHERE date>=?", (WIN0,)):
        if money_flow_caliber(m, sl, l, md, sm) != MONEY_FLOW_CALIBER_DECIMAL:
            out.setdefault(s, []).append(d)
    con.close()
    return out


def parse(klines) -> dict:
    """klines 行 → {date: (main, super_large, large, medium, small)}。
    ⚠ 字段序（已核）: f57=主力 f58=小单 f59=中单 f60=大单 f61=超大单。"""
    out = {}
    for line in klines:
        p = line.split(",")
        if len(p) < 11:
            continue
        try:
            out[p[0]] = (float(p[6]), float(p[10]), float(p[9]), float(p[8]), float(p[7]))
        except (ValueError, IndexError):
            continue            # ⛔ 源给 "-" ⇒ 跳过，⛔ 不写 0（本仓实测教训）
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--interval", type=float, default=1.5)
    a = ap.parse_args()

    import requests
    from concurrent.futures import ThreadPoolExecutor, as_completed

    targets = load_targets()
    codes = sorted(targets)
    if a.limit:
        codes = codes[:a.limit]
    n_rows = sum(len(targets[c]) for c in codes)
    log("=== A97 定向回补 开始 ===")
    log("目标代码 %d 只 / 涉及 A 档行 %d 行  并发=%d 间隔=%.1fs (≈%.0f req/min)"
        % (len(codes), n_rows, a.workers, a.interval, 60.0 / a.interval * a.workers))
    if a.dry_run:
        log("--dry-run ⇒ 只报计划，不写库、不发请求")
        for c in codes[:20]:
            log("   计划 %s : %d 行 (%s)" % (c, len(targets[c]), ",".join(targets[c][:4])))
        return 0

    banned = threading.Event()
    stats = {"ok": 0, "no_data": 0, "banned": 0, "err": 0, "rows_fixed": 0, "rows_kept": 0}
    lock = threading.Lock()
    db = sqlite3.connect(DB, timeout=60)
    db.execute("PRAGMA busy_timeout=60000")

    def work(code):
        if banned.is_set():
            return
        sess = requests.Session()
        sess.headers.update(HEADERS)
        url = URL.format(market=_market(code), code=code)
        for attempt in range(3):
            try:
                r = sess.get(url, timeout=15)
                got = parse(((r.json().get("data") or {}).get("klines") or []))
                break
            except Exception as e:
                es = str(e)
                if "Remote end closed" in es or "RemoteDisconnected" in es:
                    banned.set()
                    with lock:
                        stats["banned"] += 1
                    return
                got = None
                if attempt < 2:
                    time.sleep(3 * (2 ** attempt))
        if got is None:
            with lock:
                stats["err"] += 1
            return
        fixed = kept = 0
        with lock:
            for d in targets[code]:
                v = got.get(d)
                if v is None:
                    kept += 1
                    continue
                if money_flow_caliber(*v) != MONEY_FLOW_CALIBER_DECIMAL:
                    kept += 1          # ⭐ 新值也不好 ⇒ ⛔ 不写（绝不写回更差的值）
                    continue
                db.execute(
                    "UPDATE money_flow_daily SET main_net=?,super_large=?,large=?,"
                    "medium=?,small=? WHERE symbol=? AND date=?",
                    (v[0], v[1], v[2], v[3], v[4], code, d))
                fixed += 1
            db.commit()
            stats["rows_fixed"] += fixed
            stats["rows_kept"] += kept
            stats["ok" if fixed else "no_data"] += 1
            if stats["ok"] % 25 == 0:
                log("  ... 已处理 %d 只 / 修 %d 行 / 未动 %d 行"
                    % (stats["ok"] + stats["no_data"], stats["rows_fixed"], stats["rows_kept"]))
        time.sleep(a.interval + random.uniform(0, 0.4))

    t0 = time.time()
    try:
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = [ex.submit(work, c) for c in codes]
            for _ in as_completed(futs):
                pass
    finally:
        db.close()

    log("=== 结束 用时 %.1f 分钟 ===" % ((time.time() - t0) / 60.0))
    log("  修好 %d 行 / 未动 %d 行 / 有值的代码 %d / 源无数据 %d / 出错 %d / 被封 %d"
        % (stats["rows_fixed"], stats["rows_kept"], stats["ok"],
           stats["no_data"], stats["err"], stats["banned"]))
    if banned.is_set():
        log("  ⚠⚠ 触发封禁 ⇒ 已全停。⛔ 等 15-30 分钟再重跑本脚本（可断点续跑）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
