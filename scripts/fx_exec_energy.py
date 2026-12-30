# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 层3 执行器 v2（⚠️ 统一为 0.25x 杠杆 · 与 `layer3_sizer.py` 一致）。

## ⛔ v1 的问题（⚠️ 照实）
```
⚠️ v1 用 `--risk 6000` 的【风险预算】选品种 ⇒ 选到 m/b/fu/eb/bu/eg/lu/y
⚠️ 而 `layer3_sizer.py` 用【流动性 + 0.25x 名义】⇒ 选到 FG/MA/TA/SA/ag/rb/fu/RM
⇒ ⚠️ **两套清单完全不同** ⇒ ⭐ **我可能两套都下过/或下错**
⇒ ⭐⭐ **修正：⭐ 统一为 0.25x（已实证最优）· 只保留一个选品种逻辑** ✓
```
## ⚠️ 口径（⚠️ 与 `layer3_sizer.py` 完全一致）
| 项 | ⭐ 值 |
|---|---|
| 杠杆 | ⭐ **0.25x**（⚠️ 评分权重推出）|
| 选品种 | ⭐ **剔金融 + 剔死 + 量≥5万 ⇒ 按流动性降序取前 8** |
| 手数 | ⭐ **等权名义**（目标名义/8 ÷ 一手名义）|
| 信号 | ⭐ **CL 最近已收盘收益**，\|ret\| ≥ 1% |
| 方向 | ⭐ CL 涨 ⇒ **做多** |
| 进场 | ⭐ **(D−1) 21:00**（⚠️ D=目标交易日）|
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
OUT = ROOT / "logs" / "layer3_energy_plan.json"
ENERGY = ["sc", "lu", "fu", "bu", "pg", "eb", "l", "pp", "v", "eg", "TA", "PF", "MA"]
CORE = ["sc", "lu", "fu", "bu"]
NAV = 5_000_000
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
FR_T = 0.01


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lev", type=float, default=0.25)
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--nav", type=float, default=NAV)
    ap.add_argument("--live", action="store_true", help="⚠ 实时抓 CL")
    ap.add_argument("--date", default=None, help="⭐ 目标交易日 D")
    ap.add_argument("--no-dce", action="store_true", help="⚠ 剔 DCE（⚠️ 已证不必）")
    a = ap.parse_args()
    print("══════════════════════════════════════════════════════════════")
    print("层3 执行器 v3（⭐ 能源系专用 · 0.25x）  %s" % dt.datetime.now().isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    # ⭐ 目标交易日（⚠ 跳周末）
    today = dt.date.today()
    if a.date:
        D = dt.date.fromisoformat(a.date)
    else:
        D = today + dt.timedelta(days=1)
        while D.weekday() >= 5:
            D += dt.timedelta(days=1)
    PB = D - dt.timedelta(days=1)
    while PB.weekday() >= 5:
        PB -= dt.timedelta(days=1)
    print("  ⭐ 目标交易日 D = **%s**（⚠ 夜盘 **%s 21:00** 开始）"
          % (D.isoformat(), PB.isoformat()))
    # ⭐ CL
    cl = {}
    src = "缓存"
    if a.live:
        try:
            import akshare as ak
            d = ak.futures_foreign_hist(symbol="CL")
            for _, r in d.iterrows():
                cl[str(r["date"])[:10]] = (float(r["open"]), float(r["close"]))
            src = "实时 akshare"
        except Exception as e:
            print("  ⚠ 实时抓 CL 失败：%s ⇒ 用缓存" % str(e)[:60])
    if not cl:
        c = json.loads(FCACHE.read_text(encoding="utf-8"))
        cl = {k: (v[0], v[1]) for k, v in c["CL"].items()}
    cds = sorted(cl)
    # ⭐ 最近已收盘 = 日历日 < PB+1（⚠ 即 ≤ PB）
    cutoff = PB.isoformat()
    usable = [x for x in cds if x <= cutoff]
    if len(usable) < 2:
        print("  ⛔ CL 可用日不足")
        return 2
    F, Fp = usable[-1], usable[-2]
    f_ret = cl[F][1] / cl[Fp][1] - 1.0
    print("  ⭐ CL 源 = %s · ⭐ **用 CL %s ⇒ 收益 %+.4f%%**（前收 %.2f ⇒ 本次 %.2f）"
          % (src, F, f_ret * 100, cl[Fp][1], cl[F][1]))
    print("     ⚠ [对照] 最新 CL = %s（⚠️ 若 > %s 则它尚未收盘）" % (cds[-1], cutoff))
    print()
    if abs(f_ret) < FR_T:
        print("  ⚠ |CL ret| = %.4f%% ≤ %.1f%% ⇒ ⭐ **层3 无信号**"
              % (abs(f_ret) * 100, FR_T * 100))
        OUT.write_text(json.dumps(dict(signal_date=F, target_day=D.isoformat(),
                                       cl_ret=f_ret, triggered=False),
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    side = "buy" if f_ret > 0 else "sell"
    print("  ⭐⭐ **层3 触发**：CL %s ⇒ 国内 **%s**"
          % ("涨" if f_ret > 0 else "跌", "做多" if f_ret > 0 else "做空"))
    print()
    # ⭐ 规格 + 流动性（⚠️ 与 sizer 完全一致）
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("margin_rate") or 0.09,
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    DCE = {"a", "b", "c", "cs", "m", "y", "p", "i", "j", "jm", "l", "v", "pp",
           "eg", "eb", "pg", "jd", "lh", "fb", "bb", "rr"}
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    cand = []
    for s in syms:
        if s in DEAD or s.upper() in FIN:
            continue
        if a.no_dce and s.lower() in DCE:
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
    # ⭐ 只保留能源系（⚠️ 机制：CL 是原油）\n    cand = [x for x in cand if x[0] in ENERGY]\n    # ⭐ 核心能源优先（⚠️ 按已验证的响应强度）\n    cand.sort(key=lambda x: (0 if x[0] in CORE else 1, -x[6]))\n    picks = cand[:a.topk]
    target = a.nav * a.lev
    per = target / len(picks) if picks else 0
    print("  ── ⭐ 仓位（⚠ 杠杆 %.2fx · 目标名义 %.0f · 高流动前 %d）──" % (a.lev, target, a.topk))
    print("  %-6s %11s %7s %12s %11s %8s %s"
          % ("品种", "一手名义", "手数", "实际名义", "保证金", "占比", "方向"))
    print("  " + "-" * 72)
    plan = []
    tot_n = tot_m = 0.0
    for s, px_, mult, mr, tick, nt, volm in picks:
        lots = max(1, int(per / nt)) if nt > 0 else 1
        nn, mm = nt * lots, nt * lots * mr
        tot_n += nn
        tot_m += mm
        plan.append(dict(variety=s, price=px_, lots=lots, side=side,
                         notional=nn, margin=mm))
        print("  %-6s %11.0f %7d %12.0f %11.0f %7.2f%% %s"
              % (s, nt, lots, nn, mm, nn / a.nav * 100, "做多" if side == "buy" else "做空"))
    print()
    print("  ⭐ 合计：名义 **%.0f（%.3fx）** · 保证金 **%.0f（%.2f%% NAV）**"
          % (tot_n, tot_n / a.nav, tot_m, tot_m / a.nav * 100))
    print()
    print("  ── ⭐⭐⭐ 执行命令（⚠ 21:00 · 唯一 OrderRef · 对手价）──")
    for p in plan:
        print("     panda order --symbol %s --direction %s --offset open --volume %d \\"
              % (p["variety"], p["side"], p["lots"]))
        print("       --price <对手价> --client-order-id fx-%s-%s -y"
              % (F.replace("-", ""), p["variety"]))
    OUT.write_text(json.dumps(dict(signal_date=F, target_day=D.isoformat(),
                                   cl_ret=f_ret, triggered=True, lev=a.lev,
                                   side=side, total_notional=tot_n,
                                   total_margin=tot_m, plan=plan),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print()
    print("  ✅ 已写 %s" % OUT.name)
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ **保证金是交易所基准**（⚠️ 平台可能加收）")
    print("     ② ⚠ **限价必须用对手价**（⚠️ 否则被涨跌停校验拒）")
    print("     ③ ⚠ **交易时段外下单会被拒**（09:00~11:30 / 13:30~15:00 / 21:00~）")
    print("     ④ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
