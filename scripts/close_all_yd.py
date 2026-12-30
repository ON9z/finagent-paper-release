# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层1+层3 统一持仓管理（⚠️ 每日 09:00 先平【所有昨仓】）。

## ⭐ 为什么（⚠️ 2026-10-09 发现的冲突）
```
⚠️ `fu` 既是层3 的品种，也在层1 轮换里 ⇒ ⚠️ **会同向冲突**
⭐ 规则：⭐ **先平所有昨仓** ⇒ ⭐ 归零 ⇒ ⭐ 再决定当日策略 ✓
```

## ⭐ 流程
| 步 | ⭐ 动作 |
|---|---|
| **1** | ⭐ 读持仓 ⇒ 找所有 `yd>0`（昨仓）|
| **2** | ⭐ **全部平掉**（⚠️ 逐腿 · 唯一 OrderRef · 对手价）|
| **3** | ⭐ 输出剩余（⚠️ 应只剩今仓或空）|
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"


def run(a: list) -> str:
    try:
        p = subprocess.run([PANDA] + a, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        return (p.stdout or "").strip()
    except Exception as e:
        return "ERR:" + str(e)[:60]


def positions() -> list:
    out = run(["positions", "--json"])
    try:
        j = json.loads(out)
        return (j.get("data") or []) if j.get("ok") else []
    except Exception:
        return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    # ⭐⭐ 2026-10-10 加（⭐ 用户批准的单执行者守卫 ✓）：⭐ 未声明 FCUP_EXECUTOR_CONFIRMED=1 时拒绝下单 ✓
    try:
        from _fcup_guard import require_executor_confirmation
    except Exception:
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from _fcup_guard import require_executor_confirmation
    require_executor_confirmation("close_all_yd.py", dry=bool(a.dry))
    print("═" * 74)
    print("统一持仓管理（平所有昨仓）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("═" * 74)
    ps = positions()
    print("  ⭐ 持仓 %d 个" % len(ps))
    closed = 0
    for p in ps:
        yd = p.get("ydPosition") or 0
        cc = (p.get("contractCode") or "").split(".")[0]
        dtxt = str(p.get("directionText") or "")
        print("     ⭐ %-12s %-4s %s手 td=%s yd=%s 浮盈=%s"
              % (cc, dtxt, p.get("position"), p.get("tdPosition"), yd, p.get("holdingPnl")))
        if yd <= 0:
            continue
        # ⚠️ 平昨：多头 ⇒ sell close；空头 ⇒ buy close
        side = "sell" if "多" in dtxt else "buy"
        oid = "cls-%s-%s-%d" % (dt.datetime.now().strftime("%m%d%H%M%S"), cc,
                                int(time.time() * 1000) % 10000)
        args = ["order", "--symbol", cc, "--direction", side, "--offset", "close",
                "--volume", str(yd), "--client-order-id", oid]
        args.append("--dry-run" if a.dry else "-y")
        r = run(args)
        print("        ⭐ 平 %s × %s 手 ⇒ %s" % (side, yd, r[:120].replace("\n", " ")))
        closed += 1
        time.sleep(4)
    print()
    print("  ⭐ 已平 **%d** 个昨仓" % closed)
    if closed:
        time.sleep(3)
        ps2 = positions()
        print("  ⭐ 平后持仓 %d 个：%s" % (len(ps2), " ".join(
            "%s×%s(td=%s,yd=%s)" % ((x.get("contractCode") or "").split(".")[0],
                                    x.get("position"), x.get("tdPosition"),
                                    x.get("ydPosition")) for x in ps2) or "（空）"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **只平昨仓**（警告：今仓平不掉）")
    print("     ② ⚠ **用市价（IOC）** ⇒ ⚠️ 可能有滑点")
    print("     ③ ⛔ dry 模式不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
