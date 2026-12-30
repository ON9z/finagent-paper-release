# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 实测滑点：⭐ 用真实盘口价差替代假设的 2 bps（⚠ 不打印凭据）。

## 为什么（⚠ 这是唯一还能实测的东西）
⭐ 我的规格假设滑点 **2 bps** ⇒ ⚠ **那是【假设】** ✓
⭐ 而 `panda quote <symbol>` **能取到实时买一/卖一** ⇒ ⭐ **可以实测** ✓
⚠ **而盘口数据与柜台是否受理无关**（⚠ 行情是独立服务）⇒ ⭐ **现在就能做** ✓
"""
from __future__ import annotations

import argparse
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
# ⭐ A 路线 16 腿的合约提示（⚠ 信号日 2026-09-30）
LEGS = ["bu2612", "AP610", "sp2610", "lc2610", "SA610", "SH610", "CF611", "ss2610",
        "pg2610", "eg2610", "v2610", "MA610", "fu2610", "br2610", "ru2610", "nr2610"]


def quote(sym: str) -> dict | None:
    p = subprocess.run([PANDA, "quote", sym, "--json"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=40)
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    try:
        d = json.loads(out)
    except Exception:
        return None
    return (d.get("data") if isinstance(d, dict) else None) or None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sleep", type=float, default=0.6)
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 实测滑点：用真实盘口价差替代假设的 2 bps")
    print("═" * 100)
    print("  ⭐ 做法：⭐ 取买一/卖一 ⇒ ⭐ 半价差 / 中间价 = 【单边滑点】")
    print("  ⚠ 我的规格假设 **2 bps**（⚠ 单边）⇒ ⭐ 看实测是否成立")
    print()
    print("  %-9s %10s %10s %10s %12s %s"
          % ("合约", "买一", "卖一", "中间价", "单边(bps)", "判定"))
    print("  " + "─" * 70)
    rows, ok, miss = [], 0, 0
    for sym in LEGS:
        d = quote(sym)
        if not d:
            print("  %-9s ⚠ 取不到" % sym)
            miss += 1
            time.sleep(a.sleep)
            continue
        # ⭐ 从返回里找买一/卖一（⚠ 字段名不猜：先打印键）
        b1 = None
        a1 = None
        for k in ("bid1", "bidPrice1", "b1", "bid", "bidPrice"):
            if k in d and d[k]:
                b1 = float(d[k])
                break
        for k in ("ask1", "askPrice1", "a1", "ask", "askPrice"):
            if k in d and d[k]:
                a1 = float(d[k])
                break
        if not b1 or not a1:
            print("  %-9s ⚠ 无买一卖一（⚠ 键：%s）" % (sym, ",".join(list(d)[:8])))
            miss += 1
            time.sleep(a.sleep)
            continue
        mid = (b1 + a1) / 2.0
        half = (a1 - b1) / 2.0
        bps = half / mid * 10000.0
        rows.append((sym, b1, a1, mid, bps))
        ok += 1
        print("  %-9s %10.1f %10.1f %10.1f %12.2f %s"
              % (sym, b1, a1, mid, bps, "⭐ ≤2bps" if bps <= 2 else "⚠ >2bps"))
        time.sleep(a.sleep)
    print()
    print("  ── ⭐⭐⭐ 汇总 ──")
    if rows:
        bs = sorted(r[4] for r in rows)
        n = len(bs)
        print("     ⭐ 成功 **%d** / 16 个 · 缺失 **%d**" % (ok, miss))
        print("     ⭐ 单边滑点（bps）：最小 **%.2f** · 中位 **%.2f** · 最大 **%.2f** · 均值 **%.2f**"
              % (bs[0], bs[n // 2], bs[-1], sum(bs) / n))
        over = sum(1 for x in bs if x > 2.0)
        print("     ⭐ **>2 bps 的个数 = %d / %d（%.0f%%）**" % (over, n, 100.0 * over / n))
        print()
        print("     ⇒ %s" % ("⭐⭐ **假设的 2 bps 成立**（⚠ 多数在 2 bps 内）"
                             if over <= n * 0.3 else
                             "⚠ **2 bps 假设偏乐观**（⚠ 多数超 2 bps）⇒ ⭐ 需上调滑点假设"))
    else:
        print("     ⛔ **全部取不到** ⇒ ⚠ 无法实测")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **盘口是【瞬时】的**（⚠ 实际成交有滑移）")
    print("     ② ⚠ 只测 1 次/合约（⛔ 非统计量）")
    print("     ③ ⛔ 本器不下单（⚠ 下单必须过 `order_gate`）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
