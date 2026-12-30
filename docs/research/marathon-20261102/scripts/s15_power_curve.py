# -*- coding: utf-8 -*-
"""S15 · 功效曲线：E[power] 对 k（买 leg）与对 ν（买 df）（纯 CPU）

team-lead 的需求逐字（teammate-message，2026-11-02）：
  §一「以后每次报功效都要带「**哪个检验器**」——置换版 0.8243 / t 版 0.8463，⛔ 别混着引。」
  §五「最便宜的杠杆你没试：ν，不是 k。0.8243 → 0.6245 这 0.1998 全部是 ν=2 买的；
      k 从 8 加到 12 只买回一半（0.751）。」
  §六「**E[power] 对 k 的曲线：k = 8 / 10 / 12 / 16**，每格带 ±se 与 **P(power<0.5)**。」
      「**「够用」的定义先定死**：我提 **E[power] ≥ 0.80 @ δ=2.0**，⛔ 维持 2 pt 主张不变。」

返回码：
   0  = 曲线算完，所有控制到位
  20  = 量具失效（控制没走到位）⇒ 曲线不得用于决策
  21  = 两个检验器的次序反了（置换版竟然比 t 版更有功效）⇒ 我的实现有错
  22  = 低功效端不单调（随 k 增大 E[power] 下降）⇒ 实现有错
"""
from __future__ import annotations

import math
import sys
import time

import numpy as np
from scipy.stats import nct, t as tdist

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import s13_expected_power as S13   # ⚠ 只 import 函数；s13 的 main 有 __main__ 守卫，不会跑

ALPHA = 0.05
DELTA = 2.0
NU0 = 2.0
SEED = 20261102

rc_tool = 0
notes: list[str] = []


def head(t: str) -> None:
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


def check(name: str, ok: bool, got, want: str, code: int = 20) -> bool:
    print(f"  {'✓' if ok else '⛔'} {name:<52} 期望 {want:<22} 复算 {got}")
    if not ok:
        global rc_tool
        rc_tool = code
        notes.append(name)
    return ok


def power_k(sig, delta, k, signs, Z, chunk):
    """D = δ + σ·Z，Z 是**同一批**标准正态（公共随机数 ⇒ 曲线内逐格配对可比）。"""
    m = 1 << k
    thr = int(math.floor(ALPHA * m + 1e-9))
    M, reps = Z.shape[0], Z.shape[1]
    out = np.empty(M, dtype=np.float64)
    for i in range(M):
        D = delta + sig[i] * Z[i, :, :k]
        obs = np.abs(D.mean(axis=1))
        cnt = np.empty(reps, dtype=np.int64)
        for a in range(0, reps, chunk):
            b = min(a + chunk, reps)
            fm = np.abs(D[a:b] @ signs.T) / k
            cnt[a:b] = (fm >= obs[a:b, None] - 1e-9).sum(axis=1)
        out[i] = float(np.mean(cnt <= thr))
    return out


def main() -> int:
    t0 = time.time()
    head("§0  输入（常数全部从 s9 自己印的那一行读，⛔ 不手抄）")
    # ⚠ 本脚本依赖 scipy；主解释器 3.14 里**没有** scipy（2026-11-02 实测：ModuleNotFoundError）
    #    ⇒ 必须用 3.11.9 跑。rc 读数要挂解释器，⛔ 不写「python 跑过了」了事。
    import platform
    print(f"  解释器 {sys.version.split()[0]} · {sys.executable}")
    print(f"  numpy {np.__version__} · platform {platform.platform()}")
    c = S13.read_s9_constants()
    s_hat = c["sigma_hat"]
    s2 = s_hat ** 2
    per_leg = c["per_leg_s"]
    print(f"  σ̂ = {s_hat} pt（df=2）· CI=[{c['ci_lo']}, {c['ci_hi']}] · 每腿 {per_leg:.1f} s "
          f"= {per_leg/3600:.4f} h")
    print(f"  δ* = {DELTA} pt · α = {ALPHA} · 种子 {SEED}")
    print(f"  ⚠ 腿数 = 2 个语料 × k 个新 seed（单卡严格排队，⛔ 不并行）")

    rng = np.random.default_rng(SEED)

    # ------------------------------------------------------------ §1 检验器口径
    head("§1  ⭐ 检验器口径（team-lead §一）：同一个 σ 下，置换版 vs t 版是两个数")
    signs8 = S13.sign_matrix(8)
    M_cal, N_cal = 2000, 4000
    Z_cal = rng.standard_normal((M_cal, N_cal, 16))
    sig_cal = np.full(M_cal, s_hat)
    p_perm = power_k(sig_cal, DELTA, 8, signs8, Z_cal, 512).mean()
    se_t = s_hat / math.sqrt(8)
    ncp = DELTA / se_t
    crit = float(tdist.ppf(1 - ALPHA / 2, 7))
    p_t = float(nct.sf(crit, 7, ncp) + nct.cdf(-crit, 7, ncp))
    ach = math.floor(ALPHA * 256) / 256
    print(f"  σ = σ̂ = {s_hat} · k=8 · δ={DELTA}")
    print(f"    [置换版] 精确符号翻转（k=8，全部 256 个符号向量）⇒ 功效 = {p_perm:.4f}"
          f"（M={M_cal}, N={N_cal}）")
    print(f"    [t 版  ] 单样本 t，df=7，非中心参数 {ncp:.4f}，临界值 {crit:.4f} ⇒ 功效 = {p_t:.4f}")
    print(f"    差 = {p_t - p_perm:+.4f} —— ⭐ 根因是 **α 的可达格点不同**：")
    print(f"      置换 k=8 的 p 只能是 j/256 ⇒ 拒绝域最大只到 floor(0.05×256)/256 = {ach:.5f}")
    print(f"      t 检验能用满 α = {ALPHA}；两把尺差 {ALPHA - ach:+.5f} ⇒ 功效差同阶。")
    check("置换版的 α 可达值 == 12/256", abs(ach - 12 / 256) < 1e-12, f"{ach:.6f}", "0.046875")
    check("置换版功效 ≤ t 版（粗糙的 α 网格不该更有利）", p_perm <= p_t + 1e-3,
          f"{p_perm:.4f} vs {p_t:.4f}", "置换 ≤ t", code=21)

    # δ=0 的尺寸：置换版应 ≈ 12/256，t 版 ≈ 0.05
    Z0 = rng.standard_normal((4000, 2000, 16))
    p0_perm = power_k(np.full(4000, s_hat), 0.0, 8, signs8, Z0, 512).mean()
    print(f"    [尺寸] δ=0：置换版拒绝率 = {p0_perm:.4f}（理论 = {ach:.5f}）；t 版 = {ALPHA}")
    check("置换版 δ=0 的拒绝率 ≈ 12/256", abs(p0_perm - ach) <= 0.01, f"{p0_perm:.4f}",
          f"≈{ach:.5f}")

    # ------------------------------------------------------------ §2 k 曲线
    head("§2  E[power] 对 k（k = 8/10/12/16）：⚠ 曲线内用【公共随机数】(同一批 σ 与同一批试验)")
    M, N = 1000, 500
    sig = np.sqrt(S13.draw_sigma2(rng, M, s2))
    Z = rng.standard_normal((M, N, 16))     # ⭐ 公共随机数：k 曲线与 ν 曲线都用这一批
    print(f"  M(σ 抽样)={M} · N(每 σ 的试验数)={N} ⇒ 每格 {M*N:,} 个独立试验")
    print(f"  σ 抽样分位：q05={np.quantile(sig,0.05):.3f} q50={np.quantile(sig,0.50):.3f} "
          f"q95={np.quantile(sig,0.95):.3f}")
    print()
    print(f"  {'k':>3} {'腿':>4} {'GPU·h':>8} {'天':>5} {'α可达':>8} "
          f"{'E[power]':>9} {'±se':>7} {'P(<0.5)':>8} {'q05':>6} {'q50':>6} {'vs 0.80':>9} {'vs 0.70':>9}")
    rows = []
    for k in (8, 10, 12, 16):
        sk = S13.sign_matrix(k)
        chunk = min(256, max(8, int(2e7 // (1 << k))))
        t1 = time.time()
        pk = power_k(sig, DELTA, k, sk, Z, chunk)
        st = S13.summarize(pk, N)
        legs = 2 * k
        gpu_h = legs * per_leg / 3600.0
        ach_k = math.floor(ALPHA * (1 << k)) / (1 << k)
        g80, g70 = st["E"] - 0.80, st["E"] - 0.70
        rows.append({"k": k, "E": st["E"], "se": st["se"], "p50": st["p_lt_50"],
                     "q05": st["q05"], "q50": st["q50"], "legs": legs, "gpu_h": gpu_h,
                     "ach": ach_k, "g80": g80, "g70": g70})
        print(f"  {k:>3} {legs:>4} {gpu_h:>8.2f} {gpu_h/24:>5.2f} {ach_k:>8.5f} "
              f"{st['E']:>9.4f} {st['se']:>7.4f} {st['p_lt_50']:>8.4f} "
              f"{st['q05']:>6.3f} {st['q50']:>6.3f} {g80:>+9.4f} {g70:>+9.4f}"
              f"   ({time.time()-t1:.0f}s)")
    # 控制：k 增大，E[power] 必须单调不减（否则实现有错）
    mono = all(rows[i + 1]["E"] >= rows[i]["E"] - 2 * (rows[i]["se"] + rows[i + 1]["se"])
               for i in range(len(rows) - 1))
    check("E[power] 随 k 单调（容差 = 2·se 之和）", mono,
          " ".join(f"{r['E']:.3f}" for r in rows), "单调不减", code=22)

    # ------------------------------------------------------------ §3 ν 曲线
    head("§3  E[power] 对 ν（买 df）：s² 固定，只把 χ² 的自由度抬高")
    print("  模型：σ² = ν·s²/χ²_ν。ν=2 时 χ²_2 的倒数尾部极重 ⇒ 积分把功效往下拽。")
    print("  买 df 的成本：每多 1 个 pilot 块 = 2 条腿（v5 一条 + v6 一条）")
    print()
    print(f"  {'ν':>3} {'对应 pilot 块数':>14} {'额外腿':>7} {'额外 GPU·h':>11} {'E[power]':>9} "
          f"{'±se':>7} {'P(<0.5)':>8}")
    # ⚠ ν=2 那一格**必须复用** §2 的 sig/Z —— 否则同一格在这张表与上一张表里会是两个数
    #   （两个 M=1000 抽样可以差 1.8 se，读起来像矛盾）。
    print("  [高精度基线] ν=2 用 M=20000 再算一遍，作为本表的锚点：")
    sig_hip = np.sqrt(S13.draw_sigma2(rng, 20000, s2))
    Z_hip = rng.standard_normal((20000, N, 16))
    p_hip = power_k(sig_hip, DELTA, 8, signs8, Z_hip, 256)
    st_hip = S13.summarize(p_hip, N)
    print(f"    M=20000, N={N} ⇒ E[power] = {st_hip['E']:.4f} ± {st_hip['se']:.4f} · "
          f"P(<0.5) = {st_hip['p_lt_50']:.4f}")
    print("  ⚠ 下面 ν 表与 §2 的 k=8 行是**同一格**（复用同一批抽样）⇒ 两处必然相等。")
    print()
    nu_rows = []
    for nu in (2, 4, 6, 8, 10, 12):
        sigv = sig if nu == 2 else np.sqrt(nu * s2 / rng.chisquare(nu, size=M))
        pv = power_k(sigv, DELTA, 8, signs8, Z, 256)
        st = S13.summarize(pv, N)
        blocks = nu + 1              # 块间 sd 的 df = 块数 − 1 ⇒ 块数 = ν+1
        extra_legs = max(0, int(round(2 * (blocks - 3))))   # 现状 = 3 块
        nu_rows.append({"nu": nu, "E": st["E"], "se": st["se"], "p50": st["p_lt_50"],
                        "legs": extra_legs, "gpu_h": extra_legs * per_leg / 3600.0})
        print(f"  {nu:>3} {blocks:>14.0f} {extra_legs:>7} {extra_legs*per_leg/3600:>11.2f} "
              f"{st['E']:>9.4f} {st['se']:>7.4f} {st['p_lt_50']:>8.4f}")
    check("E[power] 随 ν 单调不减", all(nu_rows[i + 1]["E"] >= nu_rows[i]["E"] - 2 *
                                        (nu_rows[i]["se"] + nu_rows[i + 1]["se"])
                                        for i in range(len(nu_rows) - 1)),
          " ".join(f"{r['E']:.3f}" for r in nu_rows), "单调不减", code=22)
    print(f"  ⭐ ν → ∞ 时 σ 固定在 s = {s_hat}，功效上确界 = 固定 σ 的 {p_perm:.4f}"
          f"（§1 那个置换版读数）⇒ **只买 df 的天花板就是它**。")

    # ------------------------------------------------------------ §3b (ν,k) 组合
    head("§3b  两轴组合：在哪一格、花多少卡时，才拿到干净的 E[power] ≥ 0.80")
    print("  成本 = 确认集 2k 腿 + pilot 补 df 的 2(ν−2) 腿；⚠ 本网格用 M=700, N=350（se 略大，另标）")
    print()
    print(f"  {'ν':>3} {'k':>3} {'确认腿':>7} {'pilot 腿':>9} {'总 GPU·h':>10} {'E[power]':>9} "
          f"{'±se':>7} {'判定':>22}")
    Mg, Ng = 700, 350
    Zg = rng.standard_normal((Mg, Ng, 16))
    grid_rows = []
    for nu in (2, 4, 8):
        sigg = np.sqrt(nu * s2 / rng.chisquare(nu, size=Mg))
        for k in (12, 16):
            sk = S13.sign_matrix(k)
            pg = power_k(sigg, DELTA, k, sk, Zg, min(256, max(8, int(2e7 // (1 << k)))))
            stg = S13.summarize(pg, Ng)
            legs_conf, legs_pilot = 2 * k, max(0, 2 * (nu - 2))
            tot = (legs_conf + legs_pilot) * per_leg / 3600.0
            gap = stg["E"] - 0.80
            tag = ("落在判据线上（⛔ 不算通过）" if abs(gap) <= 2 * stg["se"] else
                   ("过线" if gap > 0 else "不过线"))
            grid_rows.append({"nu": nu, "k": k, "gpu_h": tot, "E": stg["E"], "se": stg["se"],
                              "pass": gap > 0 and gap > 2 * stg["se"]})
            print(f"  {nu:>3} {k:>3} {legs_conf:>7} {legs_pilot:>9} {tot:>10.2f} "
                  f"{stg['E']:>9.4f} {stg['se']:>7.4f} {tag:>22}")
    # 决策格用**主精度**（M=1000, N=500）重算一次 —— 网格那格是 M=700,N=350，
    # ⚠ 同一个量在两种精度下会差 ~1.5 个合并 se（下面打出来），⛔ 不许拿网格的粗格子排序。
    head("§3c  决策格用主精度重算：(ν=4, k=12) vs (ν=2, k=16)")
    print("  两格的**总卡时**相近（140.76 vs 160.87 GPU·h）⇒ 谁更划算必须同精度比。")
    pv4 = np.sqrt(4 * s2 / rng.chisquare(4, size=M))
    p412 = power_k(pv4, DELTA, 12, S13.sign_matrix(12), Z, 256)
    s412 = S13.summarize(p412, N)
    k16 = next(r for r in rows if r["k"] == 16)
    g412 = 0.80
    gap412 = s412["E"] - g412
    tag412 = ("落在判据线上（⛔ 不算通过）" if abs(gap412) <= 2 * s412["se"] else
              ("过线" if gap412 > 0 else "不过线"))
    tag16 = ("落在判据线上（⛔ 不算通过）" if abs(k16["g80"]) <= 2 * k16["se"] else
             ("过线" if k16["g80"] > 0 else "不过线"))
    print(f"    (ν=4, k=12)：E = {s412['E']:.4f} ± {s412['se']:.4f}，差 {gap412:+.4f}，"
          f"2·se={2*s412['se']:.4f} ⇒ {tag412}   总 {rows[2]['gpu_h']+4*per_leg/3600:.2f} GPU·h")
    print(f"    (ν=2, k=16)：E = {k16['E']:.4f} ± {k16['se']:.4f}，差 {k16['g80']:+.4f}，"
          f"2·se={2*k16['se']:.4f} ⇒ {tag16}   总 {k16['gpu_h']:.2f} GPU·h")
    # ⚠ 「同一格」的抽样噪声：⛔ 不许用**一次**再抽的实现去估地板（一次可以碰巧差 0.1 se，
    #   也可以碰巧差 1.6 se —— 我这一轮先后就见过这两种）。要**重复几次**量它。
    print("  [噪声地板] 把 (ν=2, k=12) 这一格独立重跑 5 次（每次重抽 σ 与 Z，M=1000, N=500）：")
    reps_cell, reps_se = [], []
    for _ in range(5):
        sv = np.sqrt(S13.draw_sigma2(rng, M, s2))
        Zv = rng.standard_normal((M, N, 16))
        stv = S13.summarize(power_k(sv, DELTA, 12, S13.sign_matrix(12), Zv, 256), N)
        reps_cell.append(stv["E"])
        reps_se.append(stv["se"])
        print(f"    {stv['E']:.4f}（该次自报 se {stv['se']:.4f}）")
    sd_rep = float(np.std(reps_cell, ddof=1))
    se_med = float(np.median(reps_se))
    print(f"    5 次读数 sd = {sd_rep:.4f}；5 次自报 se 的中位数 = {se_med:.4f}"
          f"  ⇒ 比值 {sd_rep/se_med:.2f}（≈1 ⇒ 自报 se 不是假的；⚠ 5 个点估 sd 本身很粗）")
    d_between = s412["E"] - k16["E"]
    se_between = math.hypot(s412["se"], k16["se"])
    print(f"  两格之差 = {d_between:+.4f}，合并 se = {se_between:.4f} ⇒ {d_between/se_between:.1f} se；"
          f"而**同格重复**的 sd = {sd_rep:.4f} ⇒ 两格之差 = {abs(d_between)/sd_rep:.1f} 个同格噪声 sd")
    print("    ⚠ 若这条比值 < 2，⛔ 不许宣称「这一格比那一格更划算」，只能说「这一格离判据线更远」。")

    ok_cells = [r for r in grid_rows if r["pass"]]
    if ok_cells:
        best = min(ok_cells, key=lambda r: r["gpu_h"])
        print(f"  ⇒ 网格里最便宜的**干净过线**格：ν={best['nu']}, k={best['k']} "
              f"⇒ {best['gpu_h']:.2f} GPU·h（E={best['E']:.4f}）")
    else:
        print("  ⇒ 网格里没有一格干净过线（⚠ 未核网格外，⛔ 不写成「不可能」）")

    # ------------------------------------------------------------ §4 判定
    head("§4  判定（判据由 team-lead 钉：E[power] ≥ 0.80 @ δ=2.0；⛔ 移动靶不算）")
    if rc_tool != 0:
        print("  ⛔ 量具失效：上面的曲线不得用于决策。")
        for n in notes:
            print(f"      - 未到位：{n}")
        print(f"RESULT: INSTRUMENT-INVALID  rc={rc_tool}   耗时 {time.time()-t0:.1f} s")
        return rc_tool
    print(f"  判据：E[power] ≥ 0.80；⚠ 距线 ≤2·se 记「落在判据线上」，⛔ 不算通过")
    reach_k = None
    for r in rows:
        tag = ("落在判据线上（⛔ 不能算通过）" if abs(r["g80"]) <= 2 * r["se"] else
               ("过线" if r["g80"] > 0 else "不过线"))
        print(f"    k={r['k']:>2}：E={r['E']:.4f} ± {r['se']:.4f}，差 {r['g80']:+.4f}，"
              f"2·se={2*r['se']:.4f} ⇒ {tag}")
        if reach_k is None and r["g80"] > 0 and r["g80"] > 2 * r["se"]:
            reach_k = r["k"]
    print(f"  ⇒ 网格上第一个**干净过线**的 k = {reach_k if reach_k else '无（到 k=16 仍未干净过线）'}")
    reach_nu = None
    for r in nu_rows:
        if r["E"] - 0.80 > 2 * r["se"]:
            reach_nu = r
            break
    print(f"  ⇒ ν 曲线上第一个干净过线：ν={reach_nu['nu']}（E={reach_nu['E']:.4f}，"
          f"额外 {reach_nu['legs']} 腿 = {reach_nu['gpu_h']:.2f} GPU·h）"
          if reach_nu else "  ⇒ ν 曲线到 ν=12 仍未干净过线")
    print()
    print("  ⚠ 两条通路都只是「模型内的算术」：ν 曲线的 s² 固定为 1.624² —— "
          "多买 df 后 σ̂ 的**点估计本身**也会动，⛔ 本曲线不含这一项。")
    print(f"RESULT: CURVE-OK  rc=0   耗时 {time.time()-t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
