# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 抓【全量基差历史】落库（⚠️ 从 152 观测 → 数千观测）。

## ⚠️ 关键格式（⚠️ 刚查明 · ⛔ 不是猜的）
| 项 | 值 |
|---|---|
| ⭐ thscode | ⭐ **主连用 `<VAR>ZL.<EX>`**（如 `RBZL.SHF`）|
| ⚠️ `<VAR>00.<EX>` | ⛔ **报 5003**（⚠️ 我试过）|
| ⭐ spot_indicator_id | ⭐ **必填**（⚠️ 从 `latest-basis` 取）|
| ⭐ 返回字段 | `date` `spot_price` `close_price` `settle_price` `close_basis` `close_basis_rate` |
⚠️ **注意**：`close_basis` 的**符号约定**待确证（⚠️ 官方示例给 `spot−close`，⚠️ 但实测 rb 是 `close−spot`）
"""
from __future__ import annotations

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
OUTDB = pathlib.Path(r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db")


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


def main() -> int:
    K = key()
    print("⭐⭐⭐⭐⭐ 抓【全量基差历史】落库")
    print("═" * 104)
    # ⭐ ① 从 latest-basis 取 thscode + spot_indicator_id
    it = parse(run(["futures-latest-basis"], K)) or []
    print("  ⭐ latest-basis ⇒ %d 条" % len(it))
    cands = []
    for x in it:
        if not isinstance(x, dict):
            continue
        ts = x.get("thscode")
        sid = x.get("spot_indicator_id")
        vn = str(x.get("variety_name") or x.get("name") or "")
        if ts and sid:
            cands.append((ts, sid, vn))
    print("  ⭐ 有 thscode + spot_indicator_id 的 = %d 条" % len(cands))
    print("     ⭐ 前 10：%s" % " ".join(c[0] for c in cands[:10]))
    print()
    # ⭐ ② 建库
    OUTDB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(OUTDB), timeout=60)
    conn.execute("""CREATE TABLE IF NOT EXISTS futures_basis (
        thscode TEXT, variety TEXT, spot_indicator_id TEXT, date TEXT,
        spot_price REAL, converted_spot_price REAL, close_price REAL,
        settle_price REAL, close_basis REAL, settle_basis REAL,
        close_basis_rate REAL, settle_basis_rate REAL, collected_at TEXT,
        PRIMARY KEY (thscode, spot_indicator_id, date))""")
    conn.commit()
    # ⭐ ③ 逐个抓（⚠️ 限速）
    BUDGET = int(os.environ.get("FUYAO_BUDGET", "25"))
    tot = 0
    okn = 0
    for i, (ts, sid, vn) in enumerate(cands[:BUDGET]):
        out = run(["futures-basis-history", "--thscode", ts,
                   "--spot-indicator-id", str(sid)], K)
        items = parse(out)
        if not items:
            print("  ⚠ [%2d] %-12s ⇒ 无数据" % (i + 1, ts))
            time.sleep(0.6)
            continue
        rows = []
        for r in items:
            if not isinstance(r, dict):
                continue
            rows.append((ts, vn, str(sid), r.get("date"),
                         r.get("spot_price"), r.get("converted_spot_price"),
                         r.get("close_price"), r.get("settle_price"),
                         r.get("close_basis"), r.get("settle_basis"),
                         r.get("close_basis_rate"), r.get("settle_basis_rate"),
                         None))
        if rows:
            import datetime as dt
            rows = [r[:-1] + (dt.datetime.now().isoformat(),) for r in rows]
            conn.executemany(
                "INSERT OR REPLACE INTO futures_basis VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            conn.commit()
            tot += len(rows)
            okn += 1
            print("  ✅ [%2d] %-12s %-8s ⇒ **%d 条**（%s ~ %s）"
                  % (i + 1, ts, vn[:8], len(rows),
                     rows[0][3], rows[-1][3]))
        time.sleep(0.6)
    conn.close()
    print()
    print("  ⭐ 成功 %d 品种 · ⭐ **落库 %d 条**" % (okn, tot))
    print("  ⭐ 库：%s（%.1f MB）" % (OUTDB, OUTDB.stat().st_size / 1e6 if OUTDB.exists() else 0))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **`close_basis` 符号约定待确证**")
    print("     ② ⚠ **`spot_indicator_id` 只取了 latest 里的第一个**（⚠️ 同品种有多现货源）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
