# -*- coding: utf-8 -*-
"""A0 的 `z1` **端到端校准**：200 条已知答案的 AR(1) 合成轨迹，量 `z1` 的实际分布。

## 为什么必须做（不是「再多跑几个种子」）

`a0_verdict` 的 branch 2a/2b 全部挂在 `|z1| > 2` 上，而
`z1 = (cos1 − b41) / sd`，`sd = max(1/√N, sd_boot, 1/√N_eff)`（`_s843.sd_floor`）。
⇒ **A0 的误报率完全由「`sd` 估得对不对」决定**，而 `sd` 是三个**下界**取 max，⛔ 没有任何一步量过
「在这个零假设下，`z1` 的经验 sd 是不是 1」。

⚠ 若经验 sd = 2（`sd` 被低估 2×），`|z1|>2` 的误报率就不是 2.3% 而是 **16%** ⇒
A0 会对**纯扩散**数据反复报「ρ 假设有嫌疑」，把 A3 的判决无谓地打上「条件性」，甚至推向 2b。

⭐ 这一条同时是 §6.11(h) 的支点：那里写 `f* = 8·sd/(1−base)`，`sd = 1/√N_eff` ——
**若经验 sd 比 1/√N_eff 大 k 倍，`f*` 也要乘 k**。所以这里量出来的 `k` 直接改 (h) 的可检测下限。

## 判据（预先写死，⛔ 看到结果后再定）

- **结构**：200 条必须**全部**给出有限 `z1`、分支和 = 200、**且 `3-` 至少出现 1 次**
  （「3- 从未端到端到达」是 §6.11 的已知覆盖缺口 —— 这里把它关掉）。
- **正控**：ρ=0.95 的 200 条必须**多数落 2a**（否则量具对真信号失明）。
- **校准（只报不断言通过的阈值）**：报 `sd(z1)` 与 `P(|z1|>2)`；⭐ **判据 = `sd(z1) ∈ [0.7, 1.4]`**，
  出界 ⇒ `f*` 按实测 sd 重标，并写进预注册（⛔ 不许改 `Z_SIG`）。

用法：
    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s851_a0_z1_calibration_20261107.py --n 8      # 先测耗时
    $P -X utf8 scripts/_s851_a0_z1_calibration_20261107.py            # 正式 200 + 200
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import math
import pathlib
import statistics as S
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

REPO = pathlib.Path(__file__).resolve().parents[1]


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / fn)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M = _load("_s848", "_s848_a0_null_shape_gate_20261107.py")
S843 = M.S843
STEPS = [160, 180, 200, 240, 260]      # 与 --synth 用的是同一组步（n=20, gap 40/60）
QUAD = (180, 200, 160, 180, 240, 260)  # a_lo, m_lo, a_hi, m_hi, w, b


def run_one(kind, rho, seed):
    if kind == "ar1":
        traj = S843.synth_ar1(STEPS, rho=rho, seed=seed)
    else:                                   # 正控：定向
        traj = S843.synth_traj("dir", STEPS, seed=seed)
    rec = M.a0_stats(traj, *QUAD, M.N_WIN, M.GAP_LO, M.GAP_HI, M.cut_value())
    # ⭐ 同一份 T1，换用 `sd_iid = 1/√N` 再算一次 z —— 用来把「尺子坏」与「sd 选错分支」分开
    rec["z1_iid"] = (rec["T1"] / rec["sd_iid"]) if (rec.get("T1") is not None and rec.get("sd_iid")) else None
    return rec


def pct(xs, p):
    """经验分位（线性插值），`p` 取 0–100 的浮点。⛔ 不用 `S.quantiles` —— 它的下标必须是 int。"""
    v = sorted(xs)
    h = (len(v) - 1) * p / 100.0
    lo = int(math.floor(h))
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (h - lo)


def summarize(tag, recs, t0):
    z = [r["z1"] for r in recs if r.get("z1") is not None]
    nd = sum(1 for r in recs if r.get("z1") is None)
    br = collections.Counter(r["branch"] for r in recs)
    out = {"tag": tag, "n": len(recs), "n_nd": nd, "branch": dict(br),
           "n_z": len(z), "sec": round(time.time() - t0, 1),
           "z_iid": [r["z1_iid"] for r in recs if r.get("z1_iid") is not None],
           "sd_iid": [r["sd_iid"] for r in recs if r.get("sd_iid")],
           "sd_used": [r["sd1"] for r in recs if r.get("sd1")]}
    if z:
        m, s = S.mean(z), S.pstdev(z)
        qs = [pct(z, p) for p in (2.5, 16, 50, 84, 97.5)]
        out.update(mean_z=m, sd_z=s, q=qs,
                   p_abs_gt2=sum(1 for x in z if abs(x) > 2) / len(z),
                   sd_pr=[r["sd_pr"] for r in recs if r.get("sd_pr")],
                   neff=[r["neff"] for r in recs if r.get("neff")])
    return out


def show(o):
    print("\n=== %s（n=%d，%s s）===" % (o["tag"], o["n"], o["sec"]))
    print("  分支：%s" % dict(sorted(o["branch"].items())))
    if o["n_nd"]:
        print("  ⚠ 不可判 %d 条" % o["n_nd"])
    if not o.get("n_z"):
        print("  ⛔ 一条 z1 都没算出来 ⇒ 不可判")
        return
    m, s = o["mean_z"], o["sd_z"]
    q = o["q"]
    print("  z1：均值 %+.3f · **经验 sd %.3f** · P(|z1|>2) = %.3f" % (m, s, o["p_abs_gt2"]))
    print("  分位（2.5/16/50/84/97.5）：%s   ← 标准正态应为 -1.96/-1.00/0/+1.00/+1.96"
          % " / ".join("%+.2f" % x for x in q))
    print("  均值/SD 的 95%% 区间（n=%d）：均值 ±%.3f · sd ±%.3f"
          % (o["n_z"], 1.96 * s / math.sqrt(o["n_z"]), s * math.sqrt(2.0 / o["n_z"])))
    sdpr = [x for x in o["sd_pr"] if x]
    ne = [x for x in o["neff"] if x]
    zi = o.get("z_iid") or []
    if zi:
        print("  ⭐ 同一份 T1 换成 `sd_iid = 1/√N`：**经验 sd(z1_iid) = %.3f**"
              "  ⇒ 若这一条 ≈1 而上一行 ≪1，则「尺子坏」不在 T1，而在 `sd_floor` 的 max 选错了分支"
              % S.pstdev(zi))
        print("     P(|z1_iid|>2) = %.3f（标准正态应 ≈0.046）"
              % (sum(1 for x in zi if abs(x) > 2) / len(zi)))
    if o.get("sd_used") and o.get("sd_iid"):
        print("  sd 实际采用/`sd_iid` = %.1f×（中位）—— 这个倍数就是被 max 抬上去的量"
              % (S.median(o["sd_used"]) / S.median(o["sd_iid"])))
    if sdpr:
        print("  sd_pr = 1/√N_eff：中位 %.5f · N_eff 中位 %.0f（⇒ 1/√N_eff ≈ 1/√%.0f）"
              % (S.median(sdpr), S.median(ne), 1 / S.median(sdpr) ** 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--rho", type=float, default=0.9)
    ap.add_argument("--out", default=str(REPO / "logs/tmp/_mc4/_s851_a0_z1_calibration.json"))
    a = ap.parse_args()
    if a.n < 2:
        print("⛔ n 太小 ⇒ 不可判")
        return 6

    t0 = time.time()
    print("=== 零假设（AR(1) ρ=%.2f，seed 1000…%d）===" % (a.rho, 1000 + a.n - 1))
    null = [run_one("ar1", a.rho, 1000 + i) for i in range(a.n)]
    o0 = summarize("NULL  AR(1) ρ=%.2f" % a.rho, null, t0)
    show(o0)

    t1 = time.time()
    print("\n=== 正控（定向 dir，seed 5000…%d）===" % (5000 + a.n - 1))
    pos = [run_one("dir", 0.0, 5000 + i) for i in range(a.n)]
    o1 = summarize("POS   dir", pos, t1)
    show(o1)

    # ── 结构判据（这些**必须**成立，⛔ 与校准好坏无关）──────────────────────
    bad = []
    if o0["n_z"] != a.n:
        bad.append("零假设有 %d 条没算出 z1 ⇒ 不可判" % (a.n - o0["n_z"]))
    if sum(o0["branch"].values()) != a.n:
        bad.append("分支总数 %d ≠ %d（判决函数不是总函数？）" % (sum(o0["branch"].values()), a.n))
    if o0["branch"].get("3-", 0) < 1:
        bad.append("⛔ `3-` 一次都没出现 ⇒ §6.11 的覆盖缺口**未关闭**（样本不够或判决函数失明）")
    if o1["branch"].get("2a", 0) + o1["branch"].get("2b", 0) < 0.9 * a.n:
        bad.append("正控（定向）没进 2a/2b 的 >10%% ⇒ 量具对真信号失明")

    print("\n=== 校准读数（供 §6.11(h) 重标 f* 用；⛔ 不改 Z_SIG）===")
    k = o0["sd_z"] if o0.get("sd_z") else float("nan")
    k_iid = S.pstdev(o0["z_iid"]) if o0.get("z_iid") else float("nan")
    print("  经验 sd(z1_采用 sd) = **%.3f**（1.00 = 准）" % k)
    print("  经验 sd(z1_iid)    = **%.3f**（1.00 = 准）" % k_iid)
    print("  按 §6.11(h)：f* = 8·sd_实际/(1−base) ⇒ **必须乘 k** ⇒ f*_修正 = 8·k·sd/(1−base)")
    for neff in (3136, 1000, 196):
        f0 = 8 * (1 / math.sqrt(neff)) / (1 - M.b_at(M.GAP_LO, 0.9))
        print("    N_eff=%-5d  f*(未修) = %5.1f%%   f*(×%.2f) = %5.1f%%"
              % (neff, 100 * f0, k, 100 * f0 * k))
    ok_cal = 0.7 <= k <= 1.4
    print("  判据 sd(z1) ∈ [0.7, 1.4] ⇒ **%s**" % ("通过" if ok_cal else "⛔ 出界 ⇒ f* 与 A0 误报率都要重标"))

    res = {"n": a.n, "rho": a.rho, "null": o0, "pos": o1,
           "k_sd_z": k, "cal_ok": ok_cal, "structural_ok": not bad, "structural_bad": bad}
    pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘 %s" % a.out)
    if bad:
        print("\n⛔ 结构判据未过：")
        for x in bad:
            print("   -", x)
        return 2
    print("\n✅ 结构判据全过（含 `3-` 可达 + 正控落 2a/2b）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
