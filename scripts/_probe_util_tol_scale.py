"""#149 量纲探针 + 修法裁决证据: `_UTIL_TOL=0.02`(Sharpe 平台容差)被用作**每期收益均值**容差。

背景: `constraint_judge._UTIL_TOL` **派生自** `param_tuner.TOL["sharpe"]`(**Sharpe 量纲**),
唯一使用点在 `_gate2_aux`: `pass_ = net_fc >= net_f - _UTIL_TOL`, 其中 `net_f`/`net_fc` 是
**每期 excess_net 的均值**(收益量纲)。量纲不匹配 ⇒ 若观测到的「恶化幅度」|Δ| 全 < 0.02,
本关就**恒真**(形同虚设)。

⚠ **口径标注**(两个 |中位| 数不是冲突, 是**不同人口**):
  · 本脚本人口(1152 点 = 32 因子×12 干预×3 参数, **val 段**)中位 |net_F| ≈ **6.3e-3**
  · 总账 #149 的 **4.33e-3** = **全 32 因子**(每因子整段 `net` 均值, 不分组)的中位 |均值|
    —— 已复现一致(`median(abs(mean(net)))` = 0.00433, 同口径 30/32 因子 |均值| ≤ 0.02)。
  引用任一数时须带人口标签, 否则会被读成互相矛盾。

**09-20 状态: ✅ 已裁并已修（同日 `7b5ec10`, 选 OPT-A）。**
- 第一轮只做了「去漂移」、未改判决行为（当时标「待裁」，因为三条候选修法都是**新阈值的取值选择**
  且**全部翻转判决**；按铁律「改动会翻转判决 ⇒ 停手报裁决」）。
- **⇒ 裁决已下：选 OPT-A（同量纲）**，出货实现改为 `sharpe_FC >= sharpe_F - _UTIL_TOL`。
  判决影响面：已注册 5 trial 的 `failed_gate` **无 `2_aux`** ⇒ **0 翻转**。
- ⚠ **本脚本的 OPT0 现在不是「现行」**（它是写作时刻的口径）—— 见下 options 处的标注。

本脚本在全人口上扫, 一次给出三件证据(不写生产库, 只读 npz 缓存):
  (1) **现行口径实测**: 32 个 (因子×方向) h20 npz 缓存 × 12 干预 × 3 参数点(lo/mid/hi) = 1152 次
      记 net_f / net_fc(均在 judge 真正用的 **val 段**) 与 Δ = net_fc − net_f
      ⇒ 现行判据通过率 / Δ 分布 / 容差相对量级。
  (2) **同口径 before/after 翻转数**: 每个候选修法用**同一批 1152 个 (net, net_fc, Δ, sharpe)**
      重算, 直接给 pass/fail 条数 —— 跨口径的两数只能叫口径变化, 故此处严格同口径。
  (3) **已注册判决影响**: `constraint_trials.json` 现有 5 条 trial 的 status/failed_gate,
      用于判定修法会不会动**已落库的判决**。

实测结论(2026-09-20):
  · ⚠ **OPT0 = 本探针写作时刻的出货口径**（`net_fc >= net_f - tol`，收益量纲）。
    它**当时**标着「现行」，但**同日 `7b5ec10` 已改**为 OPT-A ⇒ **现在它不是现行**，本行是历史切片。
  · OPT0(abs-net tol=0.02): **1151/1152 通过(99.913%)**, 唯一 FAIL 的 |Δ|=0.0202 只差 1% 越线。
  · OPT-A 改用**容差所属的量纲**(Sharpe): 236 FAIL(79.5% 通过) —— 最贴合常量自述含义, 但与 gate1 部分重叠。
  · OPT-B 零容差点值不恶化: 413 FAIL(64.1%)。
  · OPT-C 相对容差(如 5%/10%/20% |net_F|): 1009/951/900 FAIL —— 相对口径在 net_F 趋 0 时病态, 不推荐。
  · **已注册 5 条 trial 全为 T0, 且无一因 gate2 失败 ⇒ 三案对已落库判决均 0 翻转**。

用法(项目根目录):
  python scripts/_probe_util_tol_scale.py
  python scripts/_probe_util_tol_scale.py --no-write
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import constraint_judge as cj
from src.agent import param_tuner as pt

H = 20
OUT = "scripts/_probe_util_tol_scale.json"


def _cache_list() -> list[tuple[str, str, str]]:
    """扫 h20 的 rawseries 缓存, 返回 [(factor, direction, path)]。"""
    out = []
    for f in sorted(glob.glob("scripts/_rawseries_*_h20_r*.npz")):
        base = os.path.basename(f)[len("_rawseries_"):-len(".npz")]
        mid = base.split("_h20_r")[0]
        parts = mid.rsplit("_", 1)
        if len(parts) != 2:
            continue
        out.append((parts[0], parts[1], f))
    return out


def run() -> dict:
    caches = _cache_list()
    market = pt._load_market()
    rows = []
    for fac, dirc, path in caches:
        z = np.load(path, allow_pickle=True)
        net = np.asarray(z["net"], dtype=float)
        dates = pd.DatetimeIndex(z["dates"])
        split = int(len(net) * cj._SPLIT_FRAC)
        net_val = net[split:]
        for cid, spec in pt.INTERVENTIONS.items():
            params = [spec["lo"], (spec["lo"] + spec["hi"]) / 2, spec["hi"]]
            for p in params:
                try:
                    w_full = cj._weight_series(cid, float(p), net, dates, market, H)
                except Exception as e:  # noqa: BLE001
                    rows.append({"factor": fac, "direction": dirc, "constraint": cid,
                                 "param": float(p), "error": f"{type(e).__name__}: {e}"})
                    continue
                w_val = np.asarray(w_full, dtype=float)[split:]
                f = net_val[~np.isnan(net_val)]
                fc = (net_val * w_val)[~np.isnan(net_val)]
                net_f = float(f.mean()) if len(f) else float("nan")
                net_fc = float(fc.mean()) if len(fc) else float("nan")
                d = net_fc - net_f
                rows.append({
                    "factor": fac, "direction": dirc, "constraint": cid, "param": float(p),
                    "net_F": net_f, "net_FC": net_fc, "delta": d,
                    "keep": float((w_val > 0).mean()),
                    # 现行判据(旧口径): net_fc >= net_f - _UTIL_TOL
                    "gate2_old_pass": bool(net_fc >= net_f - cj._UTIL_TOL),
                    # 若容差取 0(=纯不恶化)
                    "gate2_zero_tol_pass": bool(net_fc >= net_f),
                    # Sharpe 量纲口径(与 _UTIL_TOL 注释自述的量纲一致)
                    "sharpe_F": cj._sharpe(net_val),
                    "sharpe_FC": cj._sharpe(net_val * w_val),
                })
    ok = [r for r in rows if "error" not in r]
    deltas = np.array([r["delta"] for r in ok], dtype=float)
    netfs = np.array([r["net_F"] for r in ok], dtype=float)
    old_pass = np.array([r["gate2_old_pass"] for r in ok])
    zero_pass = np.array([r["gate2_zero_tol_pass"] for r in ok])

    def _q(a, q):
        return float(np.nanpercentile(a, q))

    res = {
        "n_eval": len(ok), "n_error": len(rows) - len(ok),
        "n_factors": len({(r["factor"], r["direction"]) for r in ok}),
        "n_constraints": len({r["constraint"] for r in ok}),
        "UTIL_TOL": cj._UTIL_TOL,
        "net_F": {"median": _q(netfs, 50), "p05": _q(netfs, 5), "p95": _q(netfs, 95),
                  "min": float(np.nanmin(netfs)), "max": float(np.nanmax(netfs)),
                  "n_abs_gt_tol": int((np.abs(netfs) > cj._UTIL_TOL).sum())},
        "delta": {"median": _q(deltas, 50), "p05": _q(deltas, 5), "p95": _q(deltas, 95),
                  "min": float(np.nanmin(deltas)), "max": float(np.nanmax(deltas)),
                  "n_below_neg_tol": int((deltas < -cj._UTIL_TOL).sum())},
        "gate2_old_pass_rate": float(old_pass.mean()),
        "gate2_old_fail_n": int((~old_pass).sum()),
        # 容差相对量级: 0.02 相当于「中位 |net_F| 的多少倍」/「Δ 的多少倍」
        "tol_over_median_abs_netF": (cj._UTIL_TOL / abs(_q(np.abs(netfs), 50))
                                     if _q(np.abs(netfs), 50) else None),
        "tol_over_p05_abs_delta": (cj._UTIL_TOL / abs(_q(np.abs(deltas), 95))
                                   if _q(np.abs(deltas), 95) else None),
        "gate2_zero_tol_fail_n": int((~zero_pass).sum()),
    }
    worst = sorted(ok, key=lambda r: r["delta"])[:5]
    res["worst_delta"] = [{k: (round(v, 6) if isinstance(v, float) else v)
                           for k, v in r.items()} for r in worst]

    # ── (2) 同口径 before/after: 每条候选修法用**同一批 1152 行**重算 pass/fail ──
    dnet = np.array([r["delta"] for r in ok], dtype=float)
    shr = np.array([r["sharpe_FC"] - r["sharpe_F"] for r in ok], dtype=float)
    absf = np.abs(np.array([r["net_F"] for r in ok], dtype=float))
    options = [{
        "id": "OPT0", "label": "现行: abs-net tol=0.02(= _UTIL_TOL, Sharpe 量纲误用)",
        "pass_kind": "net_fc >= net_f - 0.02",
        "n_pass": int(old_pass.sum()), "n_fail": int((~old_pass).sum()),
    }, {
        "id": "OPT-A", "label": "改用容差所属量纲(Sharpe): sharpe_FC >= sharpe_F - TOL['sharpe']",
        "pass_kind": "sharpe-unit", "n_pass": int((shr >= -cj._UTIL_TOL).sum()),
        "n_fail": int((shr < -cj._UTIL_TOL).sum()),
    }, {
        "id": "OPT-B", "label": "零容差点值不恶化: net_fc >= net_f",
        "pass_kind": "zero-tol", "n_pass": int((dnet >= 0).sum()),
        "n_fail": int((dnet < 0).sum()),
    }]
    for rt in (0.05, 0.10, 0.20):
        p = np.abs(dnet) <= rt * absf
        options.append({"id": f"OPT-C{int(rt * 100)}",
                        "label": f"相对容差 |Δ| <= {rt:.0%}·|net_F|",
                        "pass_kind": "relative", "n_pass": int(p.sum()),
                        "n_fail": int((~p).sum())})
    for o in options:
        o["pass_rate"] = round(o["n_pass"] / len(ok), 6)
    res["fix_options"] = options

    # ── (2b) 「全 32 因子」口径(不分组, 每因子整段 net 均值) —— 总账 #149 的 4.33e-3 出处 ──
    # 与本脚本主口径(1152 点 val 段)是**两个不同人口**; 一起输出以免两数被读成互相矛盾。
    perfactor = np.array([float(np.nanmean(np.asarray(np.load(p, allow_pickle=True)["net"],
                                                     dtype=float)))
                          for _, _, p in _cache_list()])
    res["caliber_per_factor"] = {
        "n_factors": int(len(perfactor)),
        "median_abs_mean": float(np.median(np.abs(perfactor))),
        "max_signed_mean": float(perfactor.max()),
        "n_abs_mean_gt_tol": int((np.abs(perfactor) > cj._UTIL_TOL).sum()),
        "note": "总账 #149 的「中位 0.00433 / 最大 0.0277 / 30-32 个」属本口径(绝对值中位)",
    }

    # ── (3) 已注册判决影响面 ──
    try:
        with open(r"<EXCLUDED_DATA_ROOT>\database\constraint_trials.json", encoding="utf-8") as f:
            tj = json.load(f)
        res["registered_trials"] = {
            "n": len(tj),
            "n_failed_on_gate2": sum(1 for t in tj if "2_aux" in (t.get("failed_gate") or "")),
            "statuses": sorted({t.get("status") for t in tj}),
            "note": "gate2 从未出现在 failed_gate ⇒ 三案对已落库判决均 0 翻转",
        }
    except (OSError, json.JSONDecodeError) as e:
        res["registered_trials"] = {"error": f"{type(e).__name__}: {e}"}
    return {"summary": res, "rows": rows}


def main() -> None:
    r = run()
    s = r["summary"]
    print(json.dumps({k: v for k, v in s.items() if k not in ("fix_options", "worst_delta")},
                     ensure_ascii=False, indent=2))
    print("\n同口径 before/after(同一批 %d 个评估点, 只换判据):" % s["n_eval"])
    for o in s["fix_options"]:
        print(f"  {o['id']:<8s} pass {o['n_pass']:>4d} / fail {o['n_fail']:>4d}  "
              f"({100 * o['pass_rate']:.3f}% 通过)  {o['label']}")
    c = s["caliber_per_factor"]
    print(f"\n[另一口径] 全 {c['n_factors']} 因子(每因子整段 net 均值, 不分组): "
          f"中位|均值| {c['median_abs_mean']:.5f} · 最大 signed {c['max_signed_mean']:.5f} · "
          f"|均值|>tol 的 {c['n_abs_mean_gt_tol']} 个")
    print("已注册判决影响:", json.dumps(s["registered_trials"], ensure_ascii=False))
    if "--no-write" not in sys.argv:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        print(f"\n已写 {OUT}  (rows={len(r['rows'])})")


if __name__ == "__main__":
    main()
