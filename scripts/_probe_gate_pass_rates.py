# -*- coding: utf-8 -*-
"""**六道闸逐关通过率普查** —— 找出还有没有「恒过」的闸门。

## 为什么做这个
2026-09-20 一天修掉 **6 个「判据在那个场景下永远为真」的闸门**（#149 关 2 量纲 /
#110后 关 3 块长 / `observation_overseas_macro` / 哨兵白名单 / `longrun_sentinel` 终态标记 /
`_fetch_day` 分页静默收工）。**但它们都是「被找到的」** —— **没有任何人系统扫过剩下几道关。**

⇒ 本脚本做那件事：**在同一个 1152 点人口上，逐关量通过率**。通过率≈100% 的 = 该关在当前
人口上**不构成约束**，应当像 #149 那样被当作候选缺陷审。

## 判据（先校准，别拿错的东西当「恒过」）
- **不是**「通过率高就是缺陷」：**软闸（如 gate4 PBO，已文档化为 observe-first、从不 fail）**
  的 100% 是**设计如此**。⇒ 必须**逐关读它的 docstring 判断「设计上该不该拦」**，再下结论。
- 人口口径与 `scripts/_probe_util_tol_scale.py` **一致**（1152 点 = 32 因子×12 干预×3 参数，val 段），
  否则两处数字不可比（`work-style-flip-same-caliber`）。

## 用法
    python scripts/_probe_gate_pass_rates.py            # 全人口
    python scripts/_probe_gate_pass_rates.py --limit 200  # 冒烟
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.agent import constraint_judge as cj  # noqa: E402
from src.agent import param_tuner as pt  # noqa: E402

H = 20


def _cache_list():
    out = []
    for f in sorted(glob.glob("scripts/_rawseries_*_h20_r*.npz")):
        base = os.path.basename(f)[len("_rawseries_"):-len(".npz")]
        mid = base.split("_h20_r")[0]
        parts = mid.rsplit("_", 1)
        if len(parts) == 2:
            out.append((parts[0], parts[1], f))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    market = pt._load_market()
    rows = []
    for fac, dirc, path in _cache_list():
        z = np.load(path, allow_pickle=True)
        net = np.asarray(z["net"], dtype=float)
        dates = pd.DatetimeIndex(z["dates"])
        split = int(len(net) * cj._SPLIT_FRAC)
        net_val = net[split:]
        dates_val = dates[split:]
        for cid, sp in pt.INTERVENTIONS.items():
            for p in (sp["lo"], (sp["lo"] + sp["hi"]) / 2, sp["hi"]):
                try:
                    wf = cj._weight_series(cid, float(p), net, dates, market, H)
                except Exception:
                    continue
                w_val = np.asarray(wf, dtype=float)[split:]
                if len(w_val) < 30:
                    continue
                kf = cj.trial_count(fac, cid) + 1
                try:
                    gates = [
                        cj._gate1_incremental(net_val, w_val, H, kf),
                        cj._gate2_aux(net_val, w_val, H),
                        cj._gate3_keep(w_val, net_val, H),
                        cj._gate4_pbo(net_val * w_val),
                        cj._gate5_signflip(dates_val, net_val * w_val, H),
                        cj._gate6_mechanism(cid, fac, dirc, float(p)),
                    ]
                except Exception as e:  # noqa: BLE001
                    rows.append({"error": f"{type(e).__name__}: {e}"})
                    continue
                rows.append({g["gate"]: bool(g["pass"]) for g in gates})
                if a.limit and len(rows) >= a.limit:
                    break
            if a.limit and len(rows) >= a.limit:
                break
        if a.limit and len(rows) >= a.limit:
            break

    ok = [r for r in rows if "error" not in r]
    print("=" * 78)
    print(f"六关逐关通过率普查 —— 人口 n = {len(ok)}"
          + (f"（冒烟 limit={a.limit}）" if a.limit else ""))
    print("=" * 78)
    if not ok:
        print("  ⚠ 人口为 0 —— npz 缓存或市场数据不可用，本普查无效")
        return 2
    names = [g for g in ok[0]]
    print(f"  {'闸门':<18} {'通过':>6} {'失败':>6} {'通过率':>9}")
    out = {}
    for n in names:
        p = sum(1 for r in ok if r.get(n))
        out[n] = {"pass": p, "fail": len(ok) - p, "rate": round(p / len(ok), 6)}
        flag = "  ← ⚠ 恒过（≈100%，需审）" if p / len(ok) >= 0.99 else ""
        print(f"  {n:<18} {p:>6} {len(ok)-p:>6} {p/len(ok):>9.4%}{flag}")
    print()
    print("  ⚠ 逐关判定（别只看数字）：**软闸（文档化为 observe-first / 从不 fail）的 100% 是设计如此**；")
    print("     硬闸的 100% 才是「恒定过」。⇒ 读各关 docstring 后再下结论。")
    print()
    print("  末关统计（几关失败分布）:")
    for k, v in sorted(Counter(sum(1 for n in names if not r.get(n)) for r in ok).items()):
        print(f"    {k} 关失败: {v} 条")

    with open("scripts/_probe_gate_pass_rates.json", "w", encoding="utf-8") as f:
        json.dump({"n": len(ok), "gates": out}, f, ensure_ascii=False, indent=2)
    print("\n  已写 scripts/_probe_gate_pass_rates.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
