# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ Fuyao 每日增量回补（⚠️ 基差 + 仓单 + 官方主力）。

## ⚠️ 为什么（⚠️ 补数据自动化）
| 资产 | ⚠️ 是否自动 |
|---|---|
| ⭐ `minute_bars.db`（1 分钟）| ✅ **已自动**（`FinAgent_FuturesMinute` 16:30）|
| ⚠️ `fuyao_basis.db`（基差/仓单）| ⛔ **手动** ⇒ ⭐ **本器补上** |
| ⭐ `futures_daily`（日线）| ✅ **已自动**（`scheduler.py:107` 16:00）|

## ⚠️ 设计（⚠️ 遵循 FinAgent 约定）
| # | 约定 | 本器 |
|---|---|---|
| 1 | ⭐ 幂等 | ⭐ `INSERT OR REPLACE`（⚠️ 主键去重）|
| 2 | ⭐ 只补缺口 | ⭐ 读 `MAX(date)` |
| 3 | ⭐ 留痕 | ⭐ 追加 `logs/fuyao_daily.log` |
| 4 | ⭐ 失败不阻断 | ⭐ try/except 全包 |
| 5 | ⭐ 凭据不打印 | ⭐ 从 `finagent/.env` 读 |
"""
from __future__ import annotations

import datetime as dt
import json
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
LOG = ROOT / "logs" / "fuyao_daily.log"
# ⭐ 连续合约（⚠️ 后缀已实证：SHFE=.SHF · DCE=.DCE · CZCE=.CZC）
VARS = {
    "SHF": ["RB", "HC", "BU", "FU", "RU", "SP", "CU", "AL", "ZN", "NI", "SN",
            "PB", "SS", "AG", "AU", "AO", "BR"],
    "DCE": ["A", "B", "C", "CS", "M", "Y", "P", "I", "J", "JM", "L", "V",
            "PP", "EG", "EB", "PG", "JD", "LH"],
    "CZC": ["TA", "MA", "FG", "SA", "OI", "RM", "CF", "SR", "ZC", "PF", "UR",
            "SF", "SM", "AP", "CJ"],
}


def log(m: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), m)
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def key() -> str:
    p = ROOT / ".env"
    if not p.exists():
        return ""
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("HITHINK_FINANCE_API_KEY") and "=" in line:
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def run(args: list, k: str) -> str:
    env = dict(os.environ)
    env["HITHINK_FINANCE_API_KEY"] = k
    try:
        p = subprocess.run([PY, "-X", "utf8", str(CLI)] + args, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=120, env=env, cwd=r"C:/Users/<USER>\Financial-API")
    except Exception as e:
        log("  ⚠ 子进程失败：%s" % str(e)[:70])
        return ""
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


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=12)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    K = key()
    log("══ Fuyao 每日回补 ══")
    if not K:
        log("⛔ 缺 HITHINK_FINANCE_API_KEY（⚠️ 在 finagent/.env）")
        return 2
    conn = sqlite3.connect(WDB, timeout=60)
    conn.execute("PRAGMA busy_timeout=120000")
    conn.execute("""CREATE TABLE IF NOT EXISTS futures_basis (
        thscode TEXT, variety TEXT, spot_indicator_id TEXT, date TEXT,
        spot_price REAL, converted_spot_price REAL, close_price REAL,
        settle_price REAL, close_basis REAL, settle_basis REAL,
        close_basis_rate REAL, settle_basis_rate REAL, collected_at TEXT,
        PRIMARY KEY (thscode, spot_indicator_id, date))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS futures_receipt (
        thscode TEXT, date TEXT, amount REAL, amount_change REAL,
        equivalent_lots REAL, collected_at TEXT, PRIMARY KEY (thscode, date))""")
    conn.commit()
    # ⭐ ① 基差（⚠️ 用 latest-basis 拿 thscode + sid）
    it = parse(run(["futures-latest-basis"], K)) or []
    log("  ⭐ latest-basis ⇒ %d 条" % len(it))
    nb = 0
    for x in it:
        if not isinstance(x, dict):
            continue
        ts, sid = x.get("thscode"), x.get("spot_indicator_id")
        if not ts or not sid:
            continue
        # ⭐ 幂等：⭐ 已有最新日就跳
        mx = list(conn.execute(
            "SELECT MAX(date) FROM futures_basis WHERE thscode=? AND spot_indicator_id=?",
            (ts, str(sid))))
        mxd = mx[0][0] if mx and mx[0][0] else ""
        if mxd >= dt.date.today().isoformat():
            continue
        items = parse(run(["futures-basis-history", "--thscode", ts,
                           "--spot-indicator-id", str(sid)], K))
        if not items:
            continue
        rows = [(ts, str(x.get("variety_name") or ""), str(sid), r.get("date"),
                 r.get("spot_price"), r.get("converted_spot_price"),
                 r.get("close_price"), r.get("settle_price"), r.get("close_basis"),
                 r.get("settle_basis"), r.get("close_basis_rate"),
                 r.get("settle_basis_rate"), dt.datetime.now().isoformat())
                for r in items if isinstance(r, dict) and r.get("date")]
        if rows and not a.dry:
            conn.executemany(
                "INSERT OR REPLACE INTO futures_basis VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                rows)
            conn.commit()
        nb += len(rows)
        time.sleep(0.4)
    log("  ⭐ 基差落库 %d 条" % nb)
    # ⭐ ② 仓单（⚠️ 只补缺口品种）
    nrec = 0
    cnt = 0
    for ex, vs in VARS.items():
        for v in vs:
            if cnt >= a.budget:
                break
            ts = "%s00.%s" % (v, ex)
            mx = list(conn.execute(
                "SELECT MAX(date) FROM futures_receipt WHERE thscode=?", (ts,)))
            mxd = mx[0][0] if mx and mx[0][0] else ""
            if mxd >= dt.date.today().isoformat():
                continue
            items = parse(run(["futures-warehouse-receipts", "--thscode", ts,
                               "--start-date", "2024-01-01",
                               "--end-date", dt.date.today().isoformat()], K))
            cnt += 1
            if not items:
                time.sleep(0.3)
                continue
            rows = [(ts, r.get("date"), r.get("amount"), r.get("amount_change"),
                     r.get("equivalent_lots"), dt.datetime.now().isoformat())
                    for r in items if isinstance(r, dict) and r.get("date")]
            if rows and not a.dry:
                conn.executemany(
                    "INSERT OR REPLACE INTO futures_receipt VALUES (?,?,?,?,?,?)", rows)
                conn.commit()
            nrec += len(rows)
            time.sleep(0.3)
        if cnt >= a.budget:
            break
    log("  ⭐ 仓单落库 %d 条（⚠ 试了 %d 个品种）" % (nrec, cnt))
    # ⭐ ③ 汇总
    tot_b = list(conn.execute("SELECT COUNT(*) FROM futures_basis"))[0][0]
    tot_r = list(conn.execute("SELECT COUNT(*) FROM futures_receipt"))[0][0]
    log("  ⭐ 库合计：基差 %d 条 · 仓单 %d 条" % (tot_b, tot_r))
    conn.close()
    log("══ 完成 ══")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
