"""#110 复现脚本: `_keep_bootstrap_ci` 的 CI 构造口径(i.i.d. → block)对比 + 块长校准。

背景(09-20 已修 #110): `constraint_judge._keep_bootstrap_ci` 原对 `w` 做 **i.i.d.** 有放回
重采样(`w[rng.integers(0, n, n)]`), 而同模块 `_block_bootstrap_delta` 明写「块长=h,
**保留重叠窗口自相关**」—— 两处自相矛盾。`w` 是强自相关权重序列(见下 τ), i.i.d. 打散持续性
⇒ CI 偏窄 ⇒ `lo >= _KEEP_LO(0.30)` 过松 ⇒ gate3 **误放行**。

**修后**: 出货实现改块 bootstrap, 块长严格复用模块既有约定 `h`(=重叠窗), 并额外校准块长。

本脚本在两件事上给可复现证据:
  (1) **判决影响面**: 32 个 (因子×方向) h20 npz 缓存 × 12 干预 × 3 参数点 = 1152 次
      每次记 i.i.d. 与 block(块长=h) 的 keep/lo/hi 及 gate3 数值判据 ⇒ 翻转条数与方向。
      实测: i.i.d. 通过 872 → block 811; **翻转 61 条, 全部 pass→fail, 0 条反向**
      (方向偏差是**单边宽松**, 正是本模块 fail-closed + 全局 Bonferroni 要防的方向)。
  (2) **块长校准**: 按解析方差 `Var(mean) ≈ p(1−p)·τ/n`(τ=积分自相关时间)比较 bootstrap 半宽。
      实测块长=h 时半宽只有解析 SE 的 **0.58 倍**(覆盖率 17%), 要 ratio≈0.8 需块长 ≈2.4τ ≈80。
      ⇒ 本探针**写作时刻**的出货实现只消除了「同模块两套重采样」的自相矛盾, 未做块长再校准。
      ✅ **该裁决当日已下并已修（2026-09-20, `4ecc16f`）**：块长 `h`(20) → `_BLOCK_BOOTSTRAP_LEN=80`
      （=`2·τ_median`）。**本探针里的「块长 20→80 通过数 320→244」是它的口径，不是我的亲测** ——
      我亲测的是同一个人口(1152 点)下 **811→720、翻转 103 pass→fail + 12 fail→pass（双向）**。
      ⚠ 两数不同源，别混用。
      ⚠ 同一族问题也出现在 `_block_bootstrap_delta`(它同样用块长=h; 未在本轮改, 因它属
      gate1 的既有口径)。

只读 npz 缓存, 不回测、不写生产库。

用法(项目根目录):
  python scripts/_probe_keep_bootstrap.py
  python scripts/_probe_keep_bootstrap.py --no-write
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
N_BOOT = 400
SEED = 1
OUT = "scripts/_probe_keep_bootstrap.json"


def _keep_ci_iid(w: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    """**修前**实现(i.i.d., 逐字复刻自 09-20 之前的 `constraint_judge._keep_bootstrap_ci`)
    —— 保留作 before/after 对照基线, 不是出货代码。"""
    w = np.asarray(w, dtype=float)
    n = len(w)
    rng = np.random.default_rng(seed)
    keeps = np.array([(w[rng.integers(0, n, n)] > 0).mean() for _ in range(n_boot)])
    return float((w > 0).mean()), float(np.percentile(keeps, 2.5)), float(np.percentile(keeps, 97.5))


def _acf(x: np.ndarray, k: int) -> float:
    """滞后 k 的自相关 ρ_k。"""
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    if x.std() < 1e-12 or k >= len(x):
        return 0.0
    return float(np.correlate(x, x, "full")[len(x) - 1 + k] / (x @ x))


def _tau(x: np.ndarray) -> float:
    """积分自相关时间 τ = 1 + 2·Σ_{k≥1} ρ_k(截到首个 ρ_k ≤ 0)。

    「有效样本量 = n/τ」, 故块 bootstrap 的**理想块长 ≈ τ**(均值的去相关尺度)。
    """
    x = np.asarray(x, dtype=float)
    x = x - x.mean()
    if x.std() < 1e-12:
        return 1.0
    n = len(x)
    ac = np.correlate(x, x, "full")[n - 1:] / (x @ x)
    s = 0.0
    for k in range(1, min(600, n)):
        if ac[k] <= 0:
            break
        s += ac[k]
    return 1.0 + 2 * s


def _keep_ci_block(w: np.ndarray, block: int, n_boot: int = N_BOOT, seed: int = SEED):
    """块 bootstrap: 连续 block 个观测一起搬(保留自相关), 与 _block_bootstrap_delta 同族。"""
    w = np.asarray(w, dtype=float)
    n = len(w)
    block = max(1, int(block))
    n_blocks = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    keeps = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(n_blocks):
            start = int(rng.integers(0, max(1, n - block + 1)))
            take = min(block, n - pos)
            idx[pos:pos + take] = np.arange(start, start + take)
            pos += take
        keeps[b] = (w[idx] > 0).mean()
    return float((w > 0).mean()), float(np.percentile(keeps, 2.5)), float(np.percentile(keeps, 97.5))


def _cache_list() -> list[tuple[str, str, str]]:
    out = []
    for f in sorted(glob.glob("scripts/_rawseries_*_h20_r*.npz")):
        base = os.path.basename(f)[len("_rawseries_"):-len(".npz")]
        mid = base.split("_h20_r")[0]
        parts = mid.rsplit("_", 1)
        if len(parts) == 2:
            out.append((parts[0], parts[1], f))
    return out


def run() -> dict:
    market = pt._load_market()
    rows = []
    for fac, dirc, path in _cache_list():
        z = np.load(path, allow_pickle=True)
        net = np.asarray(z["net"], dtype=float)
        dates = pd.DatetimeIndex(z["dates"])
        split = int(len(net) * cj._SPLIT_FRAC)
        wv_net = net[split:]
        for cid, spec in pt.INTERVENTIONS.items():
            for p in (spec["lo"], (spec["lo"] + spec["hi"]) / 2, spec["hi"]):
                try:
                    w_full = cj._weight_series(cid, float(p), net, dates, market, H)
                except Exception as e:  # noqa: BLE001
                    rows.append({"factor": fac, "direction": dirc, "constraint": cid,
                                 "param": float(p), "error": f"{type(e).__name__}: {e}"})
                    continue
                w = np.asarray(w_full, dtype=float)[split:]
                if len(w) == 0:
                    continue
                k0, lo0, hi0 = _keep_ci_iid(w)
                k1, lo1, hi1 = _keep_ci_block(w, H)
                rows.append({
                    "factor": fac, "direction": dirc, "constraint": cid, "param": float(p),
                    "keep": k0, "lo_iid": lo0, "hi_iid": hi0,
                    "lo_blk": lo1, "hi_blk": hi1,
                    "width_iid": hi0 - lo0, "width_blk": hi1 - lo1,
                    # gate3 的两条数值判据
                    "g3_num_iid": bool(lo0 >= cj._KEEP_LO and hi0 <= cj._KEEP_HI),
                    "g3_num_blk": bool(lo1 >= cj._KEEP_LO and hi1 <= cj._KEEP_HI),
                })
    ok = [r for r in rows if "error" not in r]
    n = len(ok)
    w_iid = np.array([r["width_iid"] for r in ok])
    w_blk = np.array([r["width_blk"] for r in ok])
    gi = np.array([r["g3_num_iid"] for r in ok])
    gb = np.array([r["g3_num_blk"] for r in ok])
    s = {
        "n_eval": n, "n_error": len(rows) - n, "block": H, "n_boot": N_BOOT, "KEEP_LO": cj._KEEP_LO,
        "width_iid_median": float(np.median(w_iid)),
        "width_blk_median": float(np.median(w_blk)),
        "width_ratio_median": float(np.median(w_blk / np.where(w_iid > 0, w_iid, np.nan))),
        "width_blk_gt_iid_frac": float((w_blk > w_iid).mean()),
        "gate3_num_pass_iid": int(gi.sum()), "gate3_num_fail_iid": int((~gi).sum()),
        "gate3_num_pass_blk": int(gb.sum()), "gate3_num_fail_blk": int((~gb).sum()),
        "flip_pass_to_fail": int((gi & ~gb).sum()),
        "flip_fail_to_pass": int((~gi & gb).sum()),
        "lo_below_KEEP_LO_iid": int(np.array([r["lo_iid"] for r in ok]).__lt__(cj._KEEP_LO).sum()),
        "lo_below_KEEP_LO_blk": int(np.array([r["lo_blk"] for r in ok]).__lt__(cj._KEEP_LO).sum()),
    }
    flips = [r for r in ok if r["g3_num_iid"] and not r["g3_num_blk"]][:8]
    s["flip_examples"] = [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}
                          for r in flips]

    # (2) 块长校准: bootstrap 半宽 vs 解析 SE = sqrt(p(1-p)*tau/n)
    ws = []
    for fac, dirc, path in _cache_list():
        z = np.load(path, allow_pickle=True)
        net = np.asarray(z["net"], dtype=float)
        dates = pd.DatetimeIndex(z["dates"])
        split = int(len(net) * cj._SPLIT_FRAC)
        for cid, spec in pt.INTERVENTIONS.items():
            try:
                w_full = cj._weight_series(cid, float((spec["lo"] + spec["hi"]) / 2),
                                           net, dates, market, H)
            except Exception:  # noqa: BLE001
                continue
            w = np.asarray(w_full, dtype=float)[split:]
            if len(w):
                ws.append((w > 0).astype(float))
    taus = np.array([_tau(x) for x in ws])
    rho1 = np.array([_acf(x, 1) for x in ws])
    calib = []
    for B in (5, 10, 20, 40, 60, 80, 120):
        ratios = []
        for x in ws:
            n = len(x)
            p = float(x.mean())
            if p <= 0 or p >= 1:
                continue
            se_an = float(np.sqrt(p * (1 - p) * _tau(x) / n))
            _, lo, hi = _keep_ci_block(x, B, n_boot=200)
            if se_an > 1e-12:
                ratios.append((hi - lo) / (2 * 1.96) / se_an)
        r = np.array(ratios)
        calib.append({"block": B, "ratio_median": float(np.median(r)),
                      "ratio_p10": float(np.percentile(r, 10)),
                      "ratio_p90": float(np.percentile(r, 90)),
                      "covered_0.8_1.25_frac": float(((r >= 0.8) & (r <= 1.25)).mean()),
                      "n": int(len(r))})
    s["tau"] = {"median": float(np.median(taus)), "p90": float(np.percentile(taus, 90)),
                "max": float(taus.max()), "n_series": int(len(taus)),
                "rho1_median": float(np.median(rho1))}
    s["calibration"] = calib
    return {"summary": s, "rows": rows}


def main() -> None:
    r = run()
    s = r["summary"]
    print(json.dumps({k: v for k, v in s.items()
                      if k not in ("flip_examples", "calibration", "tau")},
                     ensure_ascii=False, indent=2))
    print(f"\nw>0 指标自相关: rho_1 中位 {s['tau']['rho1_median']:.3f}  |  "
          f"tau 中位 {s['tau']['median']:.1f}  p90 {s['tau']['p90']:.1f}  "
          f"max {s['tau']['max']:.1f}  (n={s['tau']['n_series']})")
    print("\n块长校准(bootstrap 半宽/1.96 ÷ 解析SE sqrt(p(1-p)tau/n); 目标≈1.0):")
    for c in s["calibration"]:
        print(f"  B={c['block']:<4d} ratio中位 {c['ratio_median']:.3f}  "
              f"覆盖[0.8,1.25] {100 * c['covered_0.8_1.25_frac']:.1f}%  (n={c['n']})")
    print("\n翻转样例(i.i.d. 过 → block 判负):")
    for ex in s["flip_examples"]:
        print(" ", ex["factor"], ex["direction"], ex["constraint"], ex["param"],
              f"keep={ex['keep']:.3f} lo_iid={ex['lo_iid']:.4f} lo_blk={ex['lo_blk']:.4f}",
              f"w_iid={ex['width_iid']:.4f} w_blk={ex['width_blk']:.4f}")
    if "--no-write" not in sys.argv:
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
        print(f"\n已写 {OUT}  (rows={len(r['rows'])})")


if __name__ == "__main__":
    main()
