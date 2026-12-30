# -*- coding: utf-8 -*-
"""`A11` 收口判据（可复跑，只读）—— 检查 `AVAILABLE_SINCE["valuation_baostock"]` 的前提已订正。

A11 自己写的两条完成条件（见账本 `docs/backlog-master-20260917.md` 该行）：
  ① **宽窗重跑** —— 源表 `valuation_baostock_hist` 的 `MIN(date)` 必须是 `2016-01-04`
     （⛔ 不是原来假设的「baostock 源仅 1 年」）。
  ② **声明订正** —— 消费它的两个因子 `ps_ttm` / `pcf_ncf` 的 `available_since` 必须是
     `2016-01-04`（订正前 = `2025-08-01`）。

用法（⚠ 一律点名 Python311）：
    C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe -X utf8 \
        scripts/check_a11_available_since.py                # exit 0 = 满足 · 1 = 未满足
⚠ 为什么必须指名：本脚本 import `src.agent.factor_library`（要拿到 `FACTORS` 里的
  `available_since` 真声明）⇒ 会连带 import **pandas**；而本机的 `python` = **3.14.6**，
  **没装 pandas** ⇒ 用 `python` 跑会得到 `rc=1` + `ModuleNotFoundError: No module named 'pandas'`
  —— ⭐ **那是量具跑不起来，⛔ 不是判据不满足**（2026-10-16 实伤：账本上一笔就是这么写错的，
  同笔已 append 订正）。
⛔ 只读（DB 以 `mode=ro` 打开）；⛔ 不写任何库、不改任何文件。
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

DB = os.environ.get("FINAGENT_QFQ_DB", r"<EXCLUDED_DATA_ROOT>\database\market_data.db")
EXPECT = "2016-01-04"

bad = []
try:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    mn = con.execute("SELECT MIN(date) FROM valuation_baostock_hist").fetchone()[0]
    con.close()
except Exception as e:                                    # ⛔ 判不了 ≠ 通过
    print(f"A11 判据【判不了】: DB 读失败 {type(e).__name__}: {e}")
    sys.exit(2)
if mn != EXPECT:
    bad.append(f"① 源表 valuation_baostock_hist MIN(date) = {mn} ≠ {EXPECT}")

from src.agent.factor_library import FACTORS as F     # noqa: E402  (需先 sys.path)

for _f in ("ps_ttm", "pcf_ncf"):
    _v = F[_f]["available_since"]
    if _v != EXPECT:
        bad.append(f"② 因子 {_f}.available_since = {_v} ≠ {EXPECT}")

if bad:
    print("A11 判据未满足：")
    for b in bad:
        print("   -", b)
    sys.exit(1)

print(f"A11 判据满足：源表 MIN(date)={mn} · ps_ttm/pcf_ncf.available_since={EXPECT}")
