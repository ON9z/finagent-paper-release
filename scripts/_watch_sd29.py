# -*- coding: utf-8 -*-
"""看 09-29 的 `stock_daily` 采集进度（⚠ 只读）。

## ⚠ 判据（⚠ 本仓规矩：**「跑完了没有」不能靠「三分钟没动」**）
⭐ **两次【间隔够长】的读数相同** ⇒ 才算「跑完」✓
⚠ 而「够长」是多少 —— ⚠ **没有理论值** ⇒ ⭐ 本脚本**把每次读数与**上一次**的间隔一起打**，
  ⛔ 不替你判「跑完了」✓

用法：`python -X utf8 scripts/_watch_sd29.py`（⚠ 跑一次记一行，⛔ 不循环、不自旋）
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
STATE = pathlib.Path("logs/tmp/_watch_sd29.json")
BASE = {"total": 7090, "star": 618}      # ⭐ 09-28 的基准（⚠ 硬编码要随日改，见下）


def main() -> int:
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    t = con.execute("SELECT COUNT(*) FROM stock_daily WHERE date='2026-09-29'").fetchone()[0]
    k = con.execute("SELECT COUNT(*) FROM stock_daily WHERE date='2026-09-29' AND code LIKE '68%'").fetchone()[0]
    q = con.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE date='2026-09-29'").fetchone()[0]
    con.close()
    now = time.time()
    prev = None
    if STATE.is_file():
        try:
            prev = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            prev = None
    gap = ("%.1f 分钟" % ((now - prev["t"]) / 60.0)) if prev else "（首次）"
    d_tot = ("%+d" % (t - prev["total"])) if prev else "—"
    print("  ⭐ 09-29 总 %d（基准 %d）· 科创板 %d（基准 %d）· qfq %d"
          % (t, BASE["total"], k, BASE["star"], q))
    print("  ⚠ 与【上一次读数】间隔 %s（⚠ 够不够长要你自己判）· 总 %s · 科创板 %+d"
          % (gap, d_tot, (k - prev["star"]) if prev else 0))
    if prev and t == prev["total"] and k == prev["star"]:
        print("  ⚠ 与上次【相同】—— ⚠ 但间隔只有 %s ⇒ ⛔ 这【还不能】判「跑完了」" % gap)
    STATE.write_text(json.dumps({"t": now, "total": t, "star": k, "qfq": q}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
