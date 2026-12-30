# -*- coding: utf-8 -*-
"""自证脚本（09-19）：把**已知坏样本**喂给 `scripts/longrun_sentinel.py`, 亲眼看见它 FAIL。

依据记忆 `work-style-guard-must-fail-on-known-bad`: 「测试通过」≠「测到了东西」。
本脚本做三件事, 全部打印**原始输出**:

  ① 好样本 → CLI 的完整输出 + 退出码（应为 0, 无 STALLED）
  ② 坏样本 → CLI 的完整输出 + 退出码（--strict 应为 1, 且点名 futures_minute）
  ③ **守卫自证**: 把哨兵里那一行 `elif done and j["kind"] == "cal":` 改回**修复前的**
     `elif done:`（即「完成标记可以盖住每日 job」的坏版本）, 再喂同一个坏样本
     ⇒ 必须看见它**不再报 STALLED**。这证明 `tests/test_longrun_sentinel.py::
     test_td_job_stale_despite_old_completion` 这条回归闸是**载重的**, 不是装饰。

只读 + 只写临时目录, 不碰生产库/日志。
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
SENT = ROOT / "scripts" / "longrun_sentinel.py"
PY = sys.executable

_SPEC = importlib.util.spec_from_file_location("longrun_sentinel", SENT)
ls = importlib.util.module_from_spec(_SPEC)
sys.modules["longrun_sentinel"] = ls
_SPEC.loader.exec_module(ls)

CAL = ["2026-09-18", "2026-09-17", "2026-09-16", "2026-09-15", "2026-09-14",
       "2026-09-11", "2026-09-10", "2026-09-09"]
NOW = datetime(2026, 9, 19, 13, 0, 0)
FRESH_TD, FRESH_TS = "2026-09-18", "2026-09-19 12:55:00"


def build(d: Path, market_over=None, minute_over=None, logs=None):
    market_over, minute_over, logs = market_over or {}, minute_over or {}, logs or {}
    for key in ("market", "minute"):
        conn = sqlite3.connect(str(d / f"{key}.db"))
        conn.execute("CREATE TABLE stock_daily (date TEXT)")
        conn.executemany("INSERT INTO stock_daily VALUES (?)", [(x,) for x in CAL])
        conn.commit()
        conn.close()
    for j in ls.JOBS:
        conn = sqlite3.connect(str(d / f"{j['db']}.db"))
        over = market_over if j["db"] == "market" else minute_over
        val = over.get(j["name"], FRESH_TD if j["kind"] == "td" else FRESH_TS)
        conn.execute(f"CREATE TABLE {j['table']} ({j['col']} TEXT)")
        if val is not None:
            conn.execute(f"INSERT INTO {j['table']} VALUES (?)", (val,))
        conn.commit()
        conn.close()
    for rel, text in logs.items():
        f = d / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")


def cli(d: Path) -> tuple[int, str]:
    r = subprocess.run(
        [PY, "-X", "utf8", str(SENT), "--strict", "--now", NOW.isoformat(),
         "--root", str(d), "--market-db", str(d / "market.db"),
         "--minute-db", str(d / "minute.db")],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


BAD_LOGS = {"scripts/_pull_all_futures_minute.log":
            "[13:03:36]   [1/88] rb     rb   893635 根\n"
            "[13:04:15]   [2/88] hc     hc   893635 根\n"}   # 无收尾行 = 死在半路

TD_BAD_LOGS = {"logs/mairui_ztgc.log":
               "[开始] mairui 涨停池采集 默认增量续跑\n"
               "[完成] 成功 3 日 / 累计 120 行 / 耗时 9s\n",   # 上一轮的完成标记
               "scripts/_pull_all_futures_minute.log":
               "[13:04:15]   [2/88] hc     hc   893635 根\n"}

BAD_CAL = dict(minute_over={"futures_minute": "2026-09-16 00:00:00"}, logs=BAD_LOGS)
BAD_TD = dict(market_over={"mairui_ztgc": "2026-09-10"}, logs=TD_BAD_LOGS)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="longrun_selfverify_"))
    print(f"临时目录 = {tmp}\n现在 = {NOW.isoformat()}  市场时钟 = {CAL[0]}\n")
    rc_all = 0

    # ① 好样本
    d1 = tmp / "good"
    d1.mkdir()
    build(d1)
    rc, out = cli(d1)
    print("=" * 78)
    print("① 好样本（产物全部新鲜）→ 期望 rc=0 且无 STALLED")
    print("=" * 78)
    print(out)
    print(f"--- 退出码 = {rc}  (期望 0)  {'PASS' if rc == 0 else '*** FAIL ***'}\n")
    rc_all |= 0 if rc == 0 else 1

    # ② 坏样本：可续跑 job 死在半路
    d2 = tmp / "bad_cal"
    d2.mkdir()
    build(d2, **BAD_CAL)
    rc, out = cli(d2)
    print("=" * 78)
    print("② 坏样本 = 复刻 09-17 tqsdk 分钟线死在 6/79（marker 09-16 00:00, 日志无收尾行）")
    print("   期望 rc=1 且点名 futures_minute")
    print("=" * 78)
    print(out)
    ok2 = (rc == 1 and "futures_minute" in out)
    print(f"--- 退出码 = {rc}  (期望 1)  {'PASS' if ok2 else '*** FAIL ***'}\n")
    rc_all |= 0 if ok2 else 1

    # ②b 坏样本：每日 job 停更 + 旧完成标记
    d2b = tmp / "bad_td"
    d2b.mkdir()
    build(d2b, **BAD_TD)
    rc, out = cli(d2b)
    print("=" * 78)
    print("②b 坏样本 = mairui 停更 6 交易日, 但日志里有**上一轮**的 `[完成]`")
    print("    期望 rc=1 且点名 mairui_ztgc（旧完成标记不得洗白每日 job）")
    print("=" * 78)
    print(out)
    ok2b = (rc == 1 and "mairui_ztgc" in out)
    print(f"--- 退出码 = {rc}  (期望 1)  {'PASS' if ok2b else '*** FAIL ***'}\n")
    rc_all |= 0 if ok2b else 1

    # ③ 守卫自证：把哨兵改回**修复前**的坏版本
    print("=" * 78)
    print("③ 守卫自证 —— 把 `elif done and j[\"kind\"] == \"cal\":` 改回 `elif done:`")
    print("=" * 78)
    src = SENT.read_text(encoding="utf-8")
    if 'elif done and j["kind"] == "cal":' not in src:
        print("!! 找不到待还原的那一行 —— 本自证失效, 请检查哨兵源码")
        rc_all |= 1
    else:
        pre = src.replace('elif done and j["kind"] == "cal":', 'elif done:')
        pre_path = tmp / "longrun_sentinel_prefix.py"
        pre_path.write_text(pre, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("ls_pre", pre_path)
        m = importlib.util.module_from_spec(spec)
        sys.modules["ls_pre"] = m
        spec.loader.exec_module(m)
        conns = {k: sqlite3.connect(f"file:{d2b / (k + '.db')}?mode=ro", uri=True)
                 for k in ("market", "minute")}
        res = m.evaluate(conns, d2b, NOW)
        row = next(r for r in res["rows"] if r["name"] == "mairui_ztgc")
        print(f"  修复前版本对同一个坏样本的判定: severity={row['severity']} "
              f"(done={row['done']})")
        print(f"  修复前版本 stalled 列表 = {res['stalled']}")
        caught = row["severity"] == "DONE" and "mairui_ztgc" not in res["stalled"]
        print(f"  → 坏版本**漏报**了停摆: {'PASS（证明回归闸载重）' if caught else '*** FAIL ***'}")
        rc_all |= 0 if caught else 1

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n总判定 = {'全部 PASS' if rc_all == 0 else '*** 有 FAIL ***'} (rc={rc_all})")
    return rc_all


if __name__ == "__main__":
    sys.exit(main())
