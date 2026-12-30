# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 波动率目标的【实用器】（⚠️ 一键算目标手数）。

## ⭐ 用途（⚠️ 每次层3 触发时跑）
```
⭐ 层3 触发 ⇒ ⭐ **跑本器** ⇒ ⭐ 得到【目标手数】⇒ ⭐ 执行
```
## ⚠️ 规则（⚠️ 已 OOS 验证）
```
⭐ 缩放因子 f = clip(中位波动 / 当前波动, 0.5, 2.0)
⭐ 手数 = round(基础手数 × f)
⭐ 基础手数：⭐ `lu` 11 · `fu` 14（⚠️ = 0.25x 等权）
```
## ⚠️ 口径（⚠️ 严格）
| 项 | ⭐ 值 |
|---|---|
| 波动 | ⭐ **CL 的 20 日收益标准差** |
| ⭐ 中位 | ⭐ **滚动全样本的中位**（⚠️ 用历史 ⇒ 实盘可用）|
| ⭐ 当前 | ⭐ **截至【信号日】= PB**（⚠️ 无前视）|
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
OUT = ROOT / "logs" / "vol_target_plan.json"
BASE = {"lu": 11, "fu": 14}
PX = {"lu": 5391, "fu": 4390}
NAV = 5_000_000
MULT = 10
CLIP = (0.5, 2.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lu-px", type=float, default=PX["lu"])
    ap.add_argument("--fu-px", type=float, default=PX["fu"])
    a = ap.parse_args()
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    cds2 = sorted(cl)
    # ⭐ 逐日 20 日波动（⚠️ 用【当日及之前】⇒ 无前视）
    vol = {}
    for i in range(20, len(cds2)):
        rs = [cl[cds2[k]] for k in range(i - 20, i)]
        m = sum(rs) / len(rs)
        vol[cds2[i]] = math.sqrt(sum((x - m) ** 2 for x in rs) / (len(rs) - 1))
    vd = sorted(vol)
    # ⭐ 当前 = 信号日（⚠️ PB = 目标交易日 − 1 · 跳周末）
    today = dt.date.today()
    D = today + dt.timedelta(days=1)
    while D.weekday() >= 5:
        D += dt.timedelta(days=1)
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    cand = [x for x in vd if x <= PB.isoformat()]
    cur_d = cand[-1] if cand else vd[-1]
    cur = vol[cur_d]
    # ⭐ 中位（⚠️ 用【截至信号日】的历史 ⇒ 无前视）
    hist = sorted(vol[x] for x in vd if x <= cur_d)
    med = hist[len(hist) // 2]
    f = min(CLIP[1], max(CLIP[0], med / cur if cur else 1.0))
    print("══════════════════════════════════════════════════════════════")
    print("层3 波动率目标（⚠️ 已 OOS 验证）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    print("  ⭐ 目标交易日 D = **%s** · ⭐ 信号日 PB = **%s**" % (D.isoformat(), PB.isoformat()))
    print()
    print("  ── ⭐ 波动率口径（⚠ 无前视）──")
    print("     ⭐ 用 = **CL %s 的 20 日波动**" % cur_d)
    print("     ⭐ 当前 = **%.5f**" % cur)
    print("     ⭐ 历史中位（截至 %s）= **%.5f**" % (cur_d, med))
    print("     ⭐ **缩放因子 f = clip(%.5f/%.5f, %.1f, %.1f) = %.3f**"
          % (med, cur, CLIP[0], CLIP[1], f))
    print()
    # ⭐ 手数
    print("  ── ⭐⭐ 目标手数 ──")
    print("     %-5s %10s %12s %12s %12s %12s"
          % ("品种", "基础手数", "目标手数", "价格", "名义", "保证金"))
    tot_n = tot_m = 0.0
    plan = {}
    OFF = {"lu": 0.18, "fu": 0.18}
    for v, b in BASE.items():
        px = a.lu_px if v == "lu" else a.fu_px
        lots = max(1, round(b * f))
        nt = px * MULT * lots
        mg = nt * OFF[v]
        tot_n += nt
        tot_m += mg
        plan[v] = lots
        print("     ⭐ %-4s %10d %12d %12.0f %12.0f %12.0f" % (v, b, lots, px, nt, mg))
    print("     ⭐ **合计** %10s %12s %12s %12.0f %12.0f" % ("", "", "", tot_n, tot_m))
    print()
    print("  ── ⭐ 资金占比 ──")
    print("     ⭐ 名义 **%.0f（%.3fx NAV）** · 保证金 **%.0f（%.2f%% NAV）**"
          % (tot_n, tot_n / NAV, tot_m, tot_m / NAV * 100))
    print()
    print("  ── ⭐⭐⭐ 执行命令 ──")
    for v, lots in plan.items():
        sym = {"lu": "lu2701", "fu": "fu2701"}[v]
        print("     panda order --symbol %s --direction <buy|sell> --offset open "
              "--volume %d --price <对手价> --client-order-id fx-%s -y" % (sym, lots, v))
    OUT.write_text(json.dumps(dict(ts=dt.datetime.now().isoformat(), D=D.isoformat(),
                                   PB=PB.isoformat(), cur_date=cur_d, cur_vol=cur,
                                   median_vol=med, factor=f, lots=plan,
                                   notional=tot_n, margin=tot_m),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 已写 %s" % OUT.name)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **中位用【截至信号日】的历史**（⚠️ 实盘会随时间漂移）")
    print("     ② ⚠ **手数取整有误差**（⚠️ 基础手数越大误差越小）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
