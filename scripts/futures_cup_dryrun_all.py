# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 日循环全流程预演（⚠ 明天 09:00 必须一次成功）。

## 为什么
⭐ **门槛是唯一【确定能拿】的东西**（⚠ 已 1/60 天）⇒
⭐ **所以"每天不断"比"找到边"更重要** ⇒ ⚠️ **必须把执行做到零失误** ✓

## ⚠ 本器做什么
```
⭐ ① 检查装备（5 个脚本在不在）
⭐ ② 检查总闸（trade_enabled）
⭐ ③ 查持仓（⚠ 辨今仓/昨仓）
⭐ ④ 对【昨仓】做 dry-run 平仓（⚠ 只预演）
⭐ ⑤ 对【开新】做 dry-run（⚠ 只预演）
⭐ ⑥ 输出【下一步该做什么】+ 判据
```
⛔ **本器不下单**（⚠ 全部 `--dry-run` / 只读）✓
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
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SCRIPTS = ["futures_cup_probe.py", "futures_cup_valid_day_tracker.py",
           "futures_cup_daily_cycle.py", "futures_cup_min_exec.py",
           "futures_cup_adaptive.py"]


def run(args: list, tries: int = 3) -> str:
    for _ in range(tries):
        p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        out = ((p.stdout or "") + (p.stderr or "")).strip()
        if "限流" in out or "rate_limit" in out:
            time.sleep(8)
            continue
        return out
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="rb2701")
    a = ap.parse_args()
    now = dt.datetime.now()
    print("══════════════════════════════════════════════════════════════")
    print("日循环全流程预演（⛔ 不下单）  %s" % now.isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")

    # ⭐ ① 装备
    print("  ① 装备检查")
    ok = True
    for s in SCRIPTS:
        p = ROOT / "scripts" / s
        tag = "✅" if p.exists() else "⛔"
        if not p.exists():
            ok = False
        print("     %s %s" % (tag, s))
    # ⭐ ② 总闸
    g = json.loads((ROOT / "logs" / "futures_cup_trade_enabled.json").read_text(encoding="utf-8"))
    print("  ② 总闸 trade_enabled = **%s**" % g["trade_enabled"])
    if not g["trade_enabled"]:
        ok = False

    # ⭐ ③ 持仓
    print("  ③ 持仓")
    pos = []
    try:
        pos = json.loads(run(["positions", "--json"])).get("data") or []
    except Exception:
        pass
    ys = [p for p in pos if (p.get("ydPosition") or 0) > 0]
    ts = [p for p in pos if (p.get("tdPosition") or 0) > 0 and not (p.get("ydPosition") or 0)]
    for p in pos:
        print("     %s %s %s手 · 今仓=%s 昨仓=%s 可用=%s"
              % (p.get("contractCode"), p.get("directionText"), p.get("position"),
                 p.get("tdPosition"), p.get("ydPosition"), p.get("closable")))
    if not pos:
        print("     （空仓）")
    print("     ⭐ 昨仓 %d 个（⚠ 可平）· 今仓 %d 个（⚠ 平不掉）" % (len(ys), len(ts)))

    # ⭐ ④ 昨仓平仓 dry-run
    print("  ④ 昨仓平仓【预演】")
    if ys:
        for p in ys:
            c = (p.get("contractCode") or "").split(".")[0]
            d = "sell" if (p.get("direction") or "long") == "long" else "buy"
            out = run(["order", "--symbol", c, "--direction", d, "--offset", "close",
                       "--volume", str(p.get("ydPosition")), "--dry-run", "-y"])
            vd = [l.strip() for l in out.splitlines()
                  if "预演" in l or "拒绝" in l or "不足" in l]
            print("     %s %s ⇒ %s" % (d, c, vd[0] if vd else out[:90]))
            time.sleep(5)
    else:
        print("     ⚠ 无昨仓 ⇒ ⭐ **明天不开新仓前【先盘点】**（⚠ 否则拿不到成交）")

    # ⭐ ⑤ 开新 dry-run
    print("  ⑤ 开新仓【预演】（%s × 1 手 市价）" % a.symbol)
    out = run(["order", "--symbol", a.symbol, "--direction", "buy", "--offset", "open",
               "--volume", "1", "--dry-run", "-y"])
    vd = [l.strip() for l in out.splitlines() if "预演" in l or "拒绝" in l or "超前" in l]
    print("     ⇒ %s" % (vd[0] if vd else out[:120]))

    # ⭐ ⑥ 下一步
    print()
    print("  ── ⭐ 下一步（按判据）──")
    if not pos:
        print("     ⚠ **当前空仓** ⇒ ⭐ 跑 `futures_cup_daily_cycle.py --symbol %s --lots 1`" % a.symbol)
        print("        ⇒ ⭐ 它会【开 1 手】并留过夜（⚠ 今天就有成交）")
    elif ys and not ts:
        print("     ⭐ **有昨仓** ⇒ 跑 `futures_cup_daily_cycle.py --symbol %s --lots 1`" % a.symbol)
        print("        ⇒ ⭐ 它会【平昨仓 → 开新仓 → 留过夜】（⚠ 一次做完）")
    elif ts and not ys:
        print("     ⚠ **只有今仓** ⇒ ⭐ **今天不需要再动**（⚠ 今仓平不掉）")
        print("        ⇒ ⭐ 留过夜 ⇒ **明天它会变昨仓** ⇒ ⭐ 明天跑日循环")
    else:
        print("     ⚠ 混合状态 ⇒ ⭐ **手工核对**（⚠ 见上面的持仓）")
    print()
    print("  ── ⭐ 门坎判据 ──")
    print("     ⭐ 每天跑 `futures_cup_valid_day_tracker.py` ⇒ 看 `tradingDays` 是否 +1")
    print("     ⭐ 当前 1/60（月度 1/10）")
    print("  ── ⭐ 若被拒 ──")
    print("     ⭐ 记下【拒绝理由原文】⇒ ⭐ 这是排查/报平台的证据")
    print()
    print("  预演整体 = %s" % ("⭐ 就绪" if ok else "⚠ 有缺项（见上）"))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
