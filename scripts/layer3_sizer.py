# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 仓位计算器【修正版】（⚠️ 只用层3 验证过的品种）。

## ⛔ 我上一版的错误（⚠️ 照实）
```
⛔ 我按"一手名义最便宜"选品种 ⇒ ⭐ 结果选出 TF/T/TL（**国债期货**）
⚠️ 但 ⚠️ **国债期货与 CL（原油）信号无关** ⇒ ⭐ 那是【没有依据】的仓位
⇒ ⭐ **修正：⭐ 只用层3 的验证品种**（⚠️ 我验证用的是【全部商品】）✓
```
## ⚠️ 正确的选法
| # | 规则 |
|---|---|
| **1** | ⭐ **剔金融期货**（IC/IF/IH/T/TF/TS/TL/IM）|
| **2** | ⭐ **剔死品种** + **量≥5 万** |
| **3** | ⭐ **按【流动性】排序**（⚠️ 因高流动层 IR 最高 = 2.30）|
| **4** | ⭐ **等权分配名义** |
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
NAV = 5_000_000
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
DCE = {"a","b","c","cs","m","y","p","i","j","jm","l","v","pp","eg","eb","pg","jd","lh","fb","bb","rr"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lev", type=float, default=0.25)
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--nav", type=float, default=NAV)
    ap.add_argument("--maxlots", type=int, default=500)
    ap.add_argument("--exdce", action="store_true", help="⚠ 排除 DCE（实测开仓被拒）")
    a = ap.parse_args()
    print("⭐⭐⭐⭐⭐ 层3 仓位计算器（⚠ 只用商品 · 高流动性优先 · %.2fx）" % a.lev)
    print("═" * 104)
    target = a.nav * a.lev
    print("  ⭐ NAV = %.0f ⇒ ⭐ **目标名义 = %.0f 元**" % (a.nav, target))
    print()
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("margin_rate") or 0.09,
                        x.get("contract_multiplier") or 1,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    cand = []
    for s in syms:
        if s in DEAD or s.upper() in FIN:
            continue
        if a.exdce and s.lower() in DCE:
            continue
        r = list(mc.execute(
            "SELECT trade_date, close, volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)))
        if not r or not r[0][1]:
            continue
        v = [x[2] for x in r if x[2]]
        volm = sum(v) / len(v) if v else 0.0
        if volm < 50000:
            continue
        mr, mult, tick = spec.get(s, (0.09, 10, 1))
        cand.append((s, r[0][1], mult, mr, tick, r[0][1] * mult, volm))
    mc.close()
    cand.sort(key=lambda x: -x[6])       # ⭐ 流动性降序（⚠️ 高流动层 IR 最高）
    print("  ⭐ 候选（⚠ 剔金融 · 剔死 · 量≥5万）= **%d** 个" % len(cand))
    print()
    print("  ── ⭐ 高流动性前 16（⭐ 按验证过的高流动层 IR=2.30）──")
    print("  %-5s %10s %7s %8s %11s %11s %11s"
          % ("品种", "价格", "乘数", "保证金", "一手名义", "一手保证金", "流动性"))
    print("  " + "-" * 74)
    for s, px_, mult, mr, tick, nt, volm in cand[:16]:
        print("  %-5s %10.1f %7.0f %7.1f%% %11.0f %11.0f %11.0f"
              % (s, px_, mult, mr * 100, nt, nt * mr, volm))
    print()
    picks = cand[:a.topk]
    per = target / len(picks) if picks else 0
    print("  ── ⭐⭐ 构造 %.2fx 组合（⚠ 高流动前 %d · 等权名义 %.0f/品种）──"
          % (a.lev, a.topk, per))
    print("  %-5s %11s %7s %12s %11s %9s %9s"
          % ("品种", "一手名义", "手数", "实际名义", "保证金", "占比", "手数上限"))
    print("  " + "-" * 72)
    tot_n = tot_m = 0.0
    plan = []
    for s, px_, mult, mr, tick, nt, volm in picks:
        lots = max(1, int(per / nt)) if nt > 0 else 1
        # ⚠️ 手数上限（⚠️ 防超仓）
        lots = min(lots, a.maxlots)
        nn = nt * lots
        mm = nn * mr
        tot_n += nn
        tot_m += mm
        plan.append((s, lots, nn, mm))
        print("  %-5s %11.0f %7d %12.0f %11.0f %8.2f%% %9d"
              % (s, nt, lots, nn, mm, nn / a.nav * 100, a.maxlots))
    print()
    print("  ⭐ 合计：名义 **%.0f 元（%.3fx）** · 保证金 **%.0f 元（%.2f%% NAV）**"
          % (tot_n, tot_n / a.nav, tot_m, tot_m / a.nav * 100))
    print("  ⭐ 校验：目标 %.0f ⇒ 实际 %.0f ⇒ ⭐ **偏差 %+.1f%%**"
          % (target, tot_n, (tot_n / target - 1) * 100 if target else 0))
    print()
    print("  ── ⭐⭐⭐ 执行清单（⚠ 层3 · 21:00 · 方向由 CL 决定）──")
    for s, lots, nn, mm in plan:
        print("     ⭐ `%s` ⇒ **%d 手**（名义 %.0f）" % (s, lots, nn))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **保证金率是交易所基准**（⚠️ 平台可能加收）")
    print("     ② ⚠ **未含日内浮亏缓冲**")
    print("     ③ ⚠ **等权名义**（⚠️ 未按 σ 风险平价）")
    print("     ④ ⛔ 本器不下单")
    # ⭐ 落盘
    (ROOT / "logs" / "layer3_position_plan.json").write_text(
        json.dumps(dict(lev=a.lev, target_notional=target, total_notional=tot_n,
                        total_margin=tot_m, plan=[dict(variety=s, lots=l,
                                                       notional=n, margin=m)
                                                  for s, l, n, m in plan]),
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 已写 logs/layer3_position_plan.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
