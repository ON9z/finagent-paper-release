# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 仓单：抓全量 + 落库 + 测因子（⚠️ 从未测过的基本面维度）。

## 为什么（⚠️ 供需的直接代理）
```
⭐ 仓单 = 交易所注册库存 ⇒ ⭐ **仓单增加 ⇒ 供给宽松 ⇒ 可能压价**
⭐ 而 `amount_change` 是【日增减】⇒ ⭐ **可直接做因子**
```
## ⚠ 因子（⚠ 三个版本）
| 版本 | 定义 |
|---|---|
| **W1** | ⭐ `amount_change` 的符号（⚠️ 增 ⇒ 做空 · 减 ⇒ 做多）|
| **W2** | ⭐ `amount_change` 的 20 日 z 分 |
| **W3** | ⭐ `amount` 的 60 日变化率 |
⚠️ **目标**：⭐ 次日段 `close(d)/open(d) − 1`（⚠️ 同口径）
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import os
import pathlib
import sqlite3
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
CLI = pathlib.Path(r"C:/Users/<USER>\Financial-API\python\toolkit\fuyao\scripts\fuyao.py")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
WDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
COST = 0.00020


def key() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, k: str) -> str:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=120,
                       env=env, cwd=r"C:/Users/<USER>\Financial-API")
    return (p.stdout or "").strip()


def parse(out: str):
    if not out:
        return None
    try:
        j = json.loads(out)
    except Exception:
        return None
    if isinstance(j, dict):
        if j.get("code") not in (None, 0):
            return None
        d = j.get("data")
        if isinstance(d, dict):
            return d.get("item")
        if isinstance(d, list):
            return d
        return j.get("item")
    return j


def st(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, 0)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    K = key()
    print("⭐⭐⭐⭐⭐ 仓单：抓全量 + 落库 + 测因子")
    print("═" * 104)
    # ⭐ 建表
    conn = sqlite3.connect(WDB, timeout=60)
    conn.execute("""CREATE TABLE IF NOT EXISTS futures_receipt (
        thscode TEXT, date TEXT, amount REAL, amount_change REAL,
        equivalent_lots REAL, collected_at TEXT,
        PRIMARY KEY (thscode, date))""")
    conn.commit()
    # ⭐ 连续合约清单（⚠ 本地硬编码 · 后缀已实证：SHFE=.SHF DCE=.DCE CZCE=.CZC）
    _V = {"SHF": ["RB","HC","BU","FU","RU","SP","CU","AL","ZN","NI",
                    "SN","PB","SS","AG","AU","AO","BR"],
          "DCE": ["A","B","C","CS","M","Y","P","I","J","JM","L",
                  "V","PP","EG","EB","PG","JD","LH"],
          "CZC": ["TA","MA","FG","SA","OI","RM","CF","SR","ZC","PF",
                  "UR","SF","SM","AP","CJ"]}
    tss = ["%s00.%s" % (v, ex) for ex, vs in _V.items() for v in vs]
    print("  ⭐ 连续合约清单 = **%d** 个" % len(tss))
    print()
    BUDGET = int(os.environ.get("RECV_BUDGET", "40"))
    tot = okn = 0
    for i, ts in enumerate(tss[:BUDGET]):
        out = run(["futures-warehouse-receipts", "--thscode", ts,
                   "--start-date", "2021-01-01", "--end-date", dt.date.today().isoformat()], K)
        it = parse(out)
        if not it:
            continue
        rows = [(ts, r.get("date"), r.get("amount"), r.get("amount_change"),
                 r.get("equivalent_lots"), dt.datetime.now().isoformat())
                for r in it if isinstance(r, dict) and r.get("date")]
        if rows:
            conn.executemany(
                "INSERT OR REPLACE INTO futures_receipt VALUES (?,?,?,?,?,?)", rows)
            conn.commit()
            tot += len(rows)
            okn += 1
            print("  ✅ [%2d] %-11s ⇒ **%d 条**（%s ~ %s）"
                  % (i + 1, ts, len(rows), rows[0][1], rows[-1][1]))
        time.sleep(0.5)
    print()
    print("  ⭐ 成功 %d 品种 · ⭐ **落库 %d 条**" % (okn, tot))
    conn.close()
    print()
    # ══ 测因子
    print("═" * 104)
    print("  ── ⭐⭐ 仓单因子检验 ──")
    wc = sqlite3.connect(f"file:{WDB}?mode=ro", uri=True)
    rows = list(wc.execute(
        "SELECT thscode, date, amount, amount_change FROM futures_receipt "
        "WHERE amount_change IS NOT NULL ORDER BY thscode, date"))
    wc.close()
    print("  ⭐ 仓单记录 = %d 条" % len(rows))
    if len(rows) < 500:
        print("  ⛔ 样本不足")
        return 2
    bys = collections.defaultdict(list)
    for ts, d, am, ch in rows:
        bys[ts].append((d, am, ch))
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px = {}
    for s, in mc.execute("SELECT DISTINCT symbol FROM futures_daily"):
        px[s] = {d: (o, c) for d, o, c in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    mc.close()
    obs = []
    for ts, ser in bys.items():
        base = ts.split(".")[0]
        # ⚠️ 两种后缀都要去：`ZL`（主连）与 `00`（连续）
        stem = base
        for suf in ("ZL", "00"):
            if stem.upper().endswith(suf):
                stem = stem[:-2]
                break
        var = None
        for cand in (stem.lower(), stem.upper(), stem):
            if cand in px:
                var = cand
                break
        if var is None or len(ser) < 200:
            continue
        ser = sorted(ser)
        ds = sorted(px[var])
        chs = [c for _, _, c in ser]
        for i in range(61, len(ser) - 1):
            d, am, ch = ser[i]
            nxt = [x for x in ds if x > d]
            if not nxt:
                continue
            o, c = px[var].get(nxt[0], (None, None))
            if not o or not c:
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            w = chs[max(0, i - 60):i]
            mu = sum(w) / len(w) if w else 0
            sd = math.sqrt(sum((x - mu) ** 2 for x in w) / (len(w) - 1)) if len(w) > 2 else 0
            z = (ch - mu) / sd if sd else None
            obs.append((d, var, ch, z, seg))
    print("  ⭐ 观测 **%d** · 品种 **%d**" % (len(obs), len({x[1] for x in obs})))
    print()
    vers = [
        ("W1 增减 顺（增→做多）", lambda x: 1.0 if x[2] > 0 else -1.0),
        ("W1 增减 逆（增→做空）", lambda x: -1.0 if x[2] > 0 else 1.0),
        ("W2 z分 顺", lambda x: (1.0 if x[3] > 0 else -1.0) if x[3] is not None else 0.0),
        ("W2 z分 逆", lambda x: (-1.0 if x[3] > 0 else 1.0) if x[3] is not None else 0.0),
    ]
    print("  %-24s %8s %12s %9s %10s" % ("因子", "数量", "净收益", "t", "胜率"))
    print("  " + "-" * 68)
    for nm, sf in vers:
        ys = [sf(x) * x[4] - COST for x in obs if sf(x) != 0]
        mu, t, n = st(ys)
        win = sum(1 for y in ys if y > 0) / len(ys) if ys else 0
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("  %-24s %8d %+11.4f%% %+8.2f %9.1f%% %s" % (nm, n, mu * 100, t, win * 100, vd))
    print()
    # ⭐ 分段
    print("  ── ⭐ W1 逆 的分段 ──")
    for lab, lo, hi in (("2024", "2024", "2024"), ("2025", "2025", "2025"),
                        ("⭐ 2026", "2026", "2026")):
        sub = [(-1.0 if x[2] > 0 else 1.0) * x[4] - COST for x in obs if lo <= x[0][:4] <= hi]
        mu, t, n = st(sub)
        print("     ⭐ %-8s n=%-5d 净 %+.4f%% · t **%+.2f**" % (lab, n, mu * 100, t))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **仓单有发布延迟**（⚠️ 交易所盘后发布）")
    print("     ② ⚠ **只有部分品种有仓单**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
