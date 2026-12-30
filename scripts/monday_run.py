# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 周一（10-12）一键执行（⚠️ 09:00 日盘开盘前）。

## ⭐ 为什么（⚠️ 我当前有 3 个持仓 + 今晚可能加层3）
```
⚠️ 周一 09:00 要做：
   ① ⭐ **平掉所有昨仓**（⚠️ 3 个多头 + 可能的层3 空头）
   ② ⭐ 看层3 是否有信号 ⇒ ⭐ 无则做层1
⇒ ⭐ **本器把它们串起来（⚠️ 默认 dry-run）** ✓
```
## ⚠️ 用法
```
python -X utf8 scripts/monday_run.py            # ⭐ dry-run（看计划）
python -X utf8 scripts/monday_run.py --go       # ⚠️ 真执行
```

## ⛔⛔ 2026-10-09 20:4x 警示（⚠️ 只加本段注释，⛔ 未改任何行为）
⚠️ **本器的 ②→③ 顺序有缺陷**：`close_all_yd.py` 先把昨仓清空 ⇒ 随后 `layer1_cycle_v2.py` 读到 **0 持仓**
   ⇒ `closed==0` ⇒ ⛔ **"本次没有可平的昨仓 ⇒ 不开新仓"** ⇒ ⭐ **真跑结局 = 平3开0（不过夜）**；
   ⚠️ 而 `--dry` 会显示"平3 + 开 eb2701"（→ **dry 骗人**，因为它不真平）。
⭐ **正确动作（2026-10-09 用户已点名授权）**：⛔ **不跑本器** ⇒ 直接跑 `scripts/layer1_cycle_v2.py`
   （它**自己**平掉所有 `yd>0` + 开 **1 手**轮换品种 ⇒ 净持仓恒 1 手 ⇒ 当日有成交 + 持仓过夜 **两个口径同时满足**）
⭐ 判据与规格：`docs/futures-cup-AUTOMATION-TAKEOVER-20261009.md` §三 · 定案块 `docs/anchor/handoff/000631.md`
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"


def run(script: str, extra: list) -> int:
    cmd = [PY, "-X", "utf8", str(ROOT / "scripts" / script)] + extra
    print("  ⭐ 跑 %s %s" % (script, " ".join(extra)))
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300, cwd=str(ROOT))
        out = (p.stdout or "").strip()
        for ln in out.split("\n")[:14]:
            print("     %s" % ln[:110])
        return p.returncode
    except Exception as e:
        print("     ⛔ %s" % str(e)[:80])
        return 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="⚠️ 真执行（默认 dry-run）")
    a = ap.parse_args()
    print("══════════════════════════════════════════════════════════════════")
    print("周一（10-12）一键执行  %s  %s"
          % (dt.datetime.now().isoformat(timespec="seconds"),
             "⚠️ **真执行**" if a.go else "⭐ dry-run"))
    print("══════════════════════════════════════════════════════════════════")
    print()
    # ⭐ ① 决策树（⚠️ 先看权威计划）
    print("  ════ ① ⭐ 决策树（权威计划）════")
    run("daily_decision.py", [])
    print()
    # ⭐ ② 平所有昨仓
    print("  ════ ② ⭐ 平掉所有昨仓 ════")
    run("close_all_yd.py", [] if a.go else ["--dry"])
    print()
    # ⭐ ③ 层1（⚠️ 若无昨仓可平 ⇒ 本器会说"不开新仓"）
    print("  ════ ③ ⭐ 层1 日循环 ════")
    run("layer1_cycle_v2.py", [] if a.go else ["--dry"])
    print()
    print("  ── ⭐⭐⭐ 提醒（⚠️ 照实）──")
    print("     ⚠️ **层1 的定位是【保门槛】**（⚠️ 非收益来源）")
    print("     ⭐ 若层3 今晚有信号 ⇒ ⭐ **层1 不做**（⚠️ 避免方向冲突）")
    print("     ⚠️ 若某腿被拒 ⇒ ⭐ 查 message（OrderRef / 涨跌停 / 时段）")
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠️ **本器按顺序跑三个脚本**（⚠️ 不做额外判断）")
    print("     ② ⛔ 默认 dry-run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
