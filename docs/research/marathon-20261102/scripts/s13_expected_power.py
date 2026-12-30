# -*- coding: utf-8 -*-
"""S13 · 开跑前的【期望功效】闸（纯 CPU，无 GPU、无 API、不写库）

team-lead 的需求逐字（teammate-message，2026-11-02）：
  「σ² 按 scaled-inverse-χ²(ν=2, s²) 抽（s = 1.624 pt），对每个 σ 用精确符号翻转置换
   （k=8）模拟功效，再对 σ 取期望。要报两个数：E[power | δ=2.0, k=8] 与 P(power < 0.5)。
   判据：E[power] ≥ 0.70 才开跑。这道闸必须用已知坏样本自证：把 σ 固定到 CI 上界 10.208
   跑一遍，功效必须塌到接近 α（≈0.05）。塌不下来 ⇒ 你的 Monte Carlo 没真的在积分 σ。
   ⛔ 不许拿「模拟 MDE ≈2.0」充当 E[power]（那是同一件事：把 σ 当已知）」

本脚本的形状：
  §1  σ 后验抽样器对不对 —— 用**解析恒等式**对（不是「看起来像」）：
        P(σ < CI 下界) = 0.025、P(σ > CI 上界) = 0.025、中位数 = s/√ln2、E[1/σ] = Γ(1.5)/s
        ⚠ E[1/σ²] = 1/s² 也印，但它**就是尺度参数的定义**，⛔ 不算第四条独立证据
          （team-lead 2026-11-02 订正）
  §2  置换检验器活不活 —— 两条**相反方向**的已知样本：
        (a) 已知必须拒（δ 很大）⇒ 拒绝率必须 ≈ 1.0
        (b) 已知必须不拒（δ = 0）⇒ 拒绝率必须 ≈ α
      ⚠ 只有 (b) 是不够的：一个「永远不拒」的坏检验器在 (b) 上也全绿，
        而它会让 §4 的「σ=10.208 时功效塌到 α」**空转通过**（闸自满足）。
  §3  固定 σ 的两个锚点：σ̂=1.624 ⇒ 必须复现 0.827（s9 已印过的数）；σ=10.208 ⇒ 必须塌到 ≈α
  §4  主闸：σ² ~ scaled-inv-χ²(2, s²)，逐 σ 算功效，再对 σ 取期望 ⇒ E[power]、P(power<0.5)
  §5  积分器忠实性：把后验换成**退化后验**（点质量）⇒ 必须回到该点的功效。
        在 1.624 上跑出 0.827、在 10.208 上跑出 ≈α ⇒ 说明它真的在「过一遍 σ」，
        而 E[power] 与 0.827 的差**就是** σ 不确定性的代价。
  §6  若闸不过 ⇒ 两支候选（k=10/12；或抬高 δ*），各带重算后的**功效**与**预算**

返回码（⚠ rc 必须能被解释，⛔ 不许「非 0 = 有错」一刀切）：
   0  = 闸通过（E[power] ≥ 0.70），可以开跑
  10  = 闸未通过（量具健康，测出来的就是 E[power] < 0.70 ⇒ 不许开跑）
  20  = 量具失效（某条控制没走到它该走的位置）⇒ 本轮的 E[power] **不得**当作判决使用
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys
import time
from fractions import Fraction

import numpy as np

ALPHA = 0.05
K_MAIN = 8
DELTA_STAR = 2.0          # pt
NU = 2.0                  # scaled-inverse-χ² 自由度
SEED = 20261102

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE.parent                              # docs/research/marathon-20261102
S9OUT = HERE / "s9_prereg_design.out.txt"

rc_tool = 0        # 量具失效标记
notes: list[str] = []


def head(t: str) -> None:
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


def check(name: str, ok: bool, got, want: str) -> bool:
    tag = "✓" if ok else "⛔"
    print(f"  {tag} {name:<54} 期望 {want:<26} 复算 {got}")
    if not ok:
        global rc_tool
        rc_tool = 20
        notes.append(name)
    return ok


# ---------------------------------------------------------------- 从 s9 的打印里取常数
def read_s9_constants() -> dict:
    """所有常数都从 s9 的 out.txt **它自己印的那一行**读，⛔ 不手抄。"""
    txt = S9OUT.read_text(encoding="utf-8", errors="replace")

    def grab(pat: str, cast=float):
        m = re.search(pat, txt)
        if not m:
            raise SystemExit(f"⛔ 在 {S9OUT.name} 里找不到 {pat!r} —— 常数来源断了，⛔ 不许手填")
        return cast(m.group(1))

    d = {
        "sigma_hat": grab(r"块间 sd ([\d.]+) pt"),
        "ci_lo": grab(r"\[([\d.]+), [\d.]+\] pt ⇒ 上界"),
        "ci_hi": grab(r"\[[\d.]+, ([\d.]+)\] pt ⇒ 上界"),
        "per_leg_s": grab(r"每腿 ([\d.]+) s = [\d.]+ h"),
        "power_fixed": grab(r"δ= 2\.0 pt  拒绝率= ([\d.]+)"),
        "step_s": grab(r"单腿评测（greedy，1095 题，max_new=4096）：\s+([\d.]+) s"),
    }
    return d


# ---------------------------------------------------------------- 置换检验器
def sign_matrix(k: int) -> np.ndarray:
    idx = np.arange(1 << k, dtype=np.int64)
    return (((idx[:, None] >> np.arange(k)) & 1) * 2 - 1).astype(np.float64)


def perm_p_exact(d: np.ndarray, signs: np.ndarray) -> Fraction:
    """精确符号翻转置换的双侧 p（枚举全部 2^k 个符号向量）。"""
    k = len(d)
    obs = abs(float(d.mean()))
    means = np.abs(signs @ d) / k
    cnt = int((means >= obs - 1e-9).sum())
    return Fraction(cnt, 1 << k)


def power_for_sigmas(sig, delta, k, signs, reps, rng, chunk=512) -> np.ndarray:
    """逐个 σ 算置换检验的功效（每个 σ 独立抽 reps 组 Δ）。"""
    m = 1 << k
    thr = int(math.floor(ALPHA * m + 1e-9))
    out = np.empty(len(sig), dtype=np.float64)
    for i, s in enumerate(sig):
        D = rng.normal(delta, s, size=(reps, k))
        obs = np.abs(D.mean(axis=1))
        cnt = np.empty(reps, dtype=np.int64)
        for a in range(0, reps, chunk):
            b = min(a + chunk, reps)
            fm = np.abs(D[a:b] @ signs.T) / k
            cnt[a:b] = (fm >= obs[a:b, None] - 1e-9).sum(axis=1)
        out[i] = float(np.mean(cnt <= thr))
    return out


def draw_sigma2(rng, n, s2, nu=NU):
    """scaled-inverse-χ²(nu, s²)：σ² = nu·s²/χ²_nu。"""
    return nu * s2 / rng.chisquare(nu, size=n)


def summarize(powers: np.ndarray, reps: int) -> dict:
    m = len(powers)
    between = float(powers.var(ddof=1) / m) if m > 1 else 0.0
    within = float(np.mean(powers * (1 - powers) / reps / m))
    se = math.sqrt(between + within)
    return {
        "E": float(powers.mean()),
        "se": se,
        "se_between": math.sqrt(between),
        "se_within": math.sqrt(within),
        "p_lt_50": float(np.mean(powers < 0.50)),
        "p_lt_45": float(np.mean(powers < 0.45)),
        "p_gt_55": float(np.mean(powers > 0.55)),
        "q05": float(np.quantile(powers, 0.05)),
        "q25": float(np.quantile(powers, 0.25)),
        "q50": float(np.quantile(powers, 0.50)),
        "q75": float(np.quantile(powers, 0.75)),
        "q95": float(np.quantile(powers, 0.95)),
        "m": m,
    }


def budget(k: int, per_leg_s: float) -> dict:
    legs = 2 * k                       # 2 个语料 × k 个新 seed
    sec = legs * per_leg_s
    return {"legs": legs, "sec": sec, "gpu_h": sec / 3600.0, "days": sec / 86400.0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--m-sigma", type=int, default=2000, help="σ 后验抽样个数")
    ap.add_argument("--reps", type=int, default=2000, help="每个 σ 的置换次数")
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()

    t0 = time.time()
    head("§0  输入与版本（⛔ 每个数字都在本行打印出来之后才被引用）")
    print(f"  python {sys.version.split()[0]} · numpy {np.__version__} · {sys.executable}")
    print(f"  seed={a.seed} · M(σ 抽样)={a.m_sigma} · N(每 σ 的置换次数)={a.reps}")
    c = read_s9_constants()
    s_hat, s2 = c["sigma_hat"], c["sigma_hat"] ** 2
    print(f"  常数来源 = {S9OUT.as_posix()}")
    print(f"    σ̂ (块间 sd, df=2)      = {s_hat} pt  ⇒ s² = {s2:.6f}")
    print(f"    σ 的 95% 区间（χ², df=2） = [{c['ci_lo']}, {c['ci_hi']}] pt")
    print(f"    每腿 GPU 时长（greedy）  = {c['per_leg_s']} s = {c['per_leg_s']/3600:.4f} h")
    print(f"    s9 已印的固定 σ 功效      = {c['power_fixed']}（⚠ 那是把 σ 当已知，⛔ 不是 E[power]）")
    print(f"  设计：k={K_MAIN} · δ*={DELTA_STAR} pt · α={ALPHA} · p 地板 = 2/2^k = {2/2**K_MAIN:.6f}")

    rng = np.random.default_rng(a.seed)

    # ------------------------------------------------------------ §1 抽样器对不对
    head("§1  σ 后验抽样器 —— 用【解析恒等式】对，⛔ 不是「看起来像」")
    print("  模型：σ² ~ scaled-inv-χ²(ν=2, s²)  ⇔  σ² = ν·s²/χ²_ν  ⇔  σ² = s²/E, E~Exp(1)")
    print("  解析推论：")
    print(f"    P(σ < {c['ci_lo']}) = P(χ²_2 > νs²/lo²) = 0.025        （CI 端点自己就是 2.5% 分位）")
    print(f"    P(σ > {c['ci_hi']}) = 0.025")
    print(f"    中位数 σ = s/√ln2 = {s_hat/math.sqrt(math.log(2)):.4f} pt")
    print(f"    E[1/σ²] = 1/s² = {1/s2:.6f}   ·   E[1/σ] = Γ(1.5)/s = {math.gamma(1.5)/s_hat:.6f}")
    print("    ⚠ team-lead 2026-11-02 订正：E[1/σ²] = 1/s² **不是独立证据** —— "
          "它就是 scaled-inverse-χ² 的尺度参数定义本身（同一句话的两种写法），")
    print("      ⛔ 不许算成第四条恒等式。真正的独立锚点只有：两个 CI 端点、中位数、E[1/σ]。")
    print("    ⚠ E[σ²] = ∞（ν=2 时 χ² 的倒数的均值发散）⇒ ⛔ 别用 σ² 的样本均值当锚点")
    nchk = 2_000_000
    s2d = draw_sigma2(rng, nchk, s2)
    sd = np.sqrt(s2d)
    print(f"  {nchk} 次抽样的实测：")
    print(f"    P(σ < {c['ci_lo']}) = {np.mean(sd < c['ci_lo']):.5f}   （解析 0.0250）")
    print(f"    P(σ > {c['ci_hi']}) = {np.mean(sd > c['ci_hi']):.5f}   （解析 0.0250）")
    print(f"    中位数            = {np.median(sd):.5f}   （解析 {s_hat/math.sqrt(math.log(2)):.5f}）")
    print(f"    样本 E[1/σ²]      = {np.mean(1.0/s2d):.6f}   （解析 {1/s2:.6f}）")
    print(f"    样本 E[1/σ]       = {np.mean(1.0/sd):.6f}   （解析 {math.gamma(1.5)/s_hat:.6f}）")
    print(f"    样本 P(σ > 3)     = {np.mean(sd > 3):.5f}   · P(σ > 5) = {np.mean(sd > 5):.5f}   "
          f"· P(σ > 10) = {np.mean(sd > 10):.5f}")
    check("P(σ < CI 下界) == 0.025", abs(np.mean(sd < c["ci_lo"]) - 0.025) < 1.5e-3,
          f"{np.mean(sd < c['ci_lo']):.5f}", "≈0.0250")
    check("P(σ > CI 上界) == 0.025", abs(np.mean(sd > c["ci_hi"]) - 0.025) < 1.5e-3,
          f"{np.mean(sd > c['ci_hi']):.5f}", "≈0.0250")
    check("样本中位数 == s/√ln2", abs(np.median(sd) - s_hat / math.sqrt(math.log(2))) < 0.01,
          f"{np.median(sd):.5f}", f"≈{s_hat/math.sqrt(math.log(2)):.4f}")
    check("样本 E[1/σ²] == 1/s²", abs(np.mean(1.0 / s2d) - 1 / s2) < 2e-3,
          f"{np.mean(1.0/s2d):.6f}", f"≈{1/s2:.6f}")

    # ------------------------------------------------------------ §2 检验器活不活
    head("§2  置换检验器 —— 两条【相反方向】的已知样本（⚠ 单向控制会放过「永远不拒」的死检验器）")
    signs8 = sign_matrix(K_MAIN)
    d_rej = np.array([0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0])
    p_rej = perm_p_exact(d_rej, signs8)
    print(f"  (a) 已知必须拒：Δ = {d_rej.tolist()}（全正且互异）⇒ p = {p_rej} = {float(p_rej):.6f}"
          f"  （地板 2/{2**K_MAIN}）")
    check("已知必须拒的最小 p == 2/2^k", p_rej == Fraction(2, 1 << K_MAIN),
          f"{p_rej}", f"{Fraction(2, 1 << K_MAIN)}")
    # ⚠ 我第一版用的是「Δ 全相等」当不拒样本 —— 那是**错的**：全相等的 |翻转均值| 仍随 #正号 变化，
    #   最大值仍只在全 +/全 − 取到 ⇒ p = 2/256（本脚本当场把我这条控制判红了）。
    #   真正的不变情形只有 Δ ≡ 0。故改用「有正有负、均值恰为 0」的样本。
    d_mix = np.array([1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.0, -4.0])
    p_mix = perm_p_exact(d_mix, signs8)
    print(f"  (b) 已知必须不拒：Δ = {d_mix.tolist()}（均值恰为 0）⇒ p = {p_mix}"
          f"（观测统计量是最小值 ⇒ 全部 256 个置换都不更极端）")
    check("均值 0 的混合样本 ⇒ p == 1（检验器不是恒拒）", p_mix == Fraction(1, 1), f"{p_mix}", "1")
    p_zero = perm_p_exact(np.zeros(K_MAIN), signs8)
    print(f"  (c) δ=0 的零向量 ⇒ p = {p_zero}")
    check("全零 ⇒ p == 1", p_zero == Fraction(1, 1), f"{p_zero}", "1")

    # ------------------------------------------------------------ §3 固定 σ 的锚点
    head("§3  固定 σ 的锚点（⚠ 这两行是「把 σ 当已知」的读数，⛔ 不是 E[power]）")
    cal_reps = max(a.reps, 20000)   # 锚点要能分辨 0.827 与 0.816：se ≈ 0.0027
    p_fix = power_for_sigmas(np.array([s_hat]), DELTA_STAR, K_MAIN, signs8, cal_reps, rng)[0]
    print(f"  σ = σ̂ = {s_hat} pt · δ = {DELTA_STAR} pt · k={K_MAIN} · reps={cal_reps} ⇒ 功效 = {p_fix:.4f}")
    print(f"    s9 自己印过的同一个数 = {c['power_fixed']}")
    check("复现 s9 的 0.827（±0.02）", abs(p_fix - c["power_fixed"]) <= 0.02,
          f"{p_fix:.4f}", f"{c['power_fixed']}±0.02")

    p_hi = power_for_sigmas(np.array([c["ci_hi"]]), DELTA_STAR, K_MAIN, signs8, cal_reps, rng)[0]
    print(f"  【已知坏样本·teammate-message 点名】σ = CI 上界 {c['ci_hi']} pt（δ 仍是 {DELTA_STAR}）"
          f"· reps={cal_reps} ⇒ 功效 = {p_hi:.4f}")
    print(f"    读法：σ 涨到 {c['ci_hi']/s_hat:.2f}× ⇒ se = σ/√k = {c['ci_hi']/math.sqrt(K_MAIN):.3f} pt，"
          f"非中心参数 δ/se = {DELTA_STAR/(c['ci_hi']/math.sqrt(K_MAIN)):.3f}")
    check("σ=10.208 时功效塌到 ≈α（≤0.15）", p_hi <= 0.15, f"{p_hi:.4f}", "≤0.15（≈α=0.05）")

    p_big = power_for_sigmas(np.array([s_hat]), 10.0, K_MAIN, signs8, cal_reps, rng)[0]
    print(f"  【反方向控制】σ = σ̂、δ = 10 pt ⇒ 功效 = {p_big:.4f}（若检验器是死的，这里也会是 0）")
    check("大效应处功效 → 1（检验器没死）", p_big >= 0.99, f"{p_big:.4f}", "≥0.99")

    p_null = power_for_sigmas(np.array([s_hat]), 0.0, K_MAIN, signs8, cal_reps, rng)[0]
    print(f"  【尺寸校准】σ = σ̂、δ = 0 ⇒ 拒绝率 = {p_null:.4f}（自身尺寸，应 ≈ α）")
    check("H0 下拒绝率 ≈ α（0.03–0.07）", 0.03 <= p_null <= 0.07, f"{p_null:.4f}", "[0.03, 0.07]")

    # ------------------------------------------------------------ §4 主闸
    head("§4  主闸：σ 的不确定性积分掉之后，E[power | δ=2.0, k=8] 是多少")
    t_main = time.time()
    sig4 = np.sqrt(draw_sigma2(rng, a.m_sigma, s2))
    pw4 = power_for_sigmas(sig4, DELTA_STAR, K_MAIN, signs8, a.reps, rng)
    s4 = summarize(pw4, a.reps)
    print(f"  M(σ 抽样)={s4['m']} · N(每 σ)={a.reps} ⇒ 模拟了 {s4['m']*a.reps:,} 个独立试验 "
          f"× {2**K_MAIN} 个符号向量 = {s4['m']*a.reps*2**K_MAIN:,} 次置换   （{time.time()-t_main:.1f} s）")
    print(f"  σ 抽样的分位（这批具体抽到的）：q05={np.quantile(sig4,0.05):.3f} "
          f"q25={np.quantile(sig4,0.25):.3f} q50={np.quantile(sig4,0.50):.3f} "
          f"q75={np.quantile(sig4,0.75):.3f} q95={np.quantile(sig4,0.95):.3f}")
    print()
    print(f"  ⭐ E[power | δ={DELTA_STAR}, k={K_MAIN}] = {s4['E']:.4f}   ± {s4['se']:.4f} (1 se)"
          f"    [σ 间 {s4['se_between']:.4f} + σ 内 {s4['se_within']:.4f}]")
    print(f"  ⭐ P(power < 0.5) = {s4['p_lt_50']:.4f}")
    print(f"     边界带敏感性：P(power<0.45)={s4['p_lt_45']:.4f} · P(power>0.55)={s4['p_gt_55']:.4f}"
          f" ⇒ 判不清的那一小段质量 = {1-s4['p_lt_45']-s4['p_gt_55']:.4f}")
    print(f"  逐 σ 功效的分位：q05={s4['q05']:.3f} q25={s4['q25']:.3f} q50={s4['q50']:.3f} "
          f"q75={s4['q75']:.3f} q95={s4['q95']:.3f}")
    print(f"  ⚠ 对照（⛔ 不是 E[power]）：把 σ 当已知 = {p_fix:.4f}")
    print(f"  ⇒ σ 不确定性吃掉的功效 = {p_fix - s4['E']:+.4f}（概率单位；⛔ 不是 pt）"
          f"  （{(p_fix - s4['E'])/p_fix*100:.1f}% 相对）")
    check("积分后的 E[power] ≠ 固定 σ 的 0.827（真的在积分 σ）",
          p_fix - s4["E"] > 0.05, f"{p_fix - s4['E']:+.4f}", "> +0.05")

    # ------------------------------------------------------------ §5 积分器忠实性
    head("§5  积分器忠实性：把后验换成【退化后验】（点质量）⇒ 必须回到该点的功效")
    deg = []
    for v in (s_hat, c["ci_hi"]):
        sigd = np.full(400, v)
        pwd = power_for_sigmas(sigd, DELTA_STAR, K_MAIN, signs8, 1000, rng)
        deg.append((v, float(pwd.mean()), float(pwd.std())))
        print(f"  点质量 @ σ={v:<7} ⇒ E[power] = {pwd.mean():.4f} （逐次 sd={pwd.std():.4f}，"
              f"真值应为 {p_fix if v == s_hat else p_hi:.4f}）")
    check("退化 @ σ̂ 回到 0.827", abs(deg[0][1] - p_fix) <= 0.03, f"{deg[0][1]:.4f}", f"{p_fix:.4f}±0.03")
    check("退化 @ CI 上界回到 ≈α", abs(deg[1][1] - p_hi) <= 0.03, f"{deg[1][1]:.4f}", f"{p_hi:.4f}±0.03")
    print("  ⇒ 同一个积分器在两端都取到正确的值 ⇒ §4 的 E[power] 不是「把 σ 当已知」的伪装。")

    # ------------------------------------------------------------ §6 判定
    head("§6  判定（判决词由上面的数【算出来】，⛔ 不是手写）")
    gate = s4["E"] >= 0.70
    print(f"  判据：E[power] ≥ 0.70 才开跑")
    print(f"  实测：E[power] = {s4['E']:.4f}")
    if rc_tool != 0:
        print()
        print("  ⛔ 量具失效（§1–§5 有控制没走到位）：上面所有 E[power] 的读数 **不得** 当作判决使用。")
        for n in notes:
            print(f"      - 未到位：{n}")
        print()
        print(f"RESULT: INSTRUMENT-INVALID  rc=20   耗时 {time.time()-t0:.1f} s")
        return 20

    if gate:
        print(f"  ⇒ PASS：E[power] = {s4['E']:.4f} ≥ 0.70 ⇒ 本设计在 σ 不确定性下仍有足够功效。")
        print()
        print(f"RESULT: GATE-PASS  E[power]={s4['E']:.4f}  P(power<0.5)={s4['p_lt_50']:.4f}  rc=0"
              f"   耗时 {time.time()-t0:.1f} s")
        return 0

    print(f"  ⇒ FAIL：E[power] = {s4['E']:.4f} < 0.70 ⇒ ⛔ 不许开跑。下面是两支候选，由 team-lead 裁。")

    # ------------------------------------------------------------ 候选
    head("§6a  候选 A：k 加大（δ* 不动 = 2.0 pt）")
    print("  记法：腿数 = 2 个语料 × k 个新 seed；每腿 GPU 时长取自 §0（单卡严格排队，⛔ 不并行）")
    b8 = budget(8, c["per_leg_s"])
    print(f"  基准 k= 8：{b8['legs']:>2} 腿 ⇒ {b8['sec']:>9.1f} s = {b8['gpu_h']:6.2f} GPU·h = "
          f"{b8['days']:.2f} 天   · E[power] = {s4['E']:.4f}   ← 现设计")
    cand_a = []
    for k in (10, 12):
        ms, ns = (2000, 2000) if k == 10 else (1500, 1500)   # 候选数要能分辨「在判据线上」与「过线」
        sk = sign_matrix(k)
        sigk = np.sqrt(draw_sigma2(rng, ms, s2))
        t1 = time.time()
        pk = power_for_sigmas(sigk, DELTA_STAR, k, sk, ns, rng)
        st = summarize(pk, ns)
        bk = budget(k, c["per_leg_s"])
        cand_a.append((k, st, bk))
        print(f"  k={k:>2}      ：{bk['legs']:>2} 腿 ⇒ {bk['sec']:>9.1f} s = {bk['gpu_h']:6.2f} GPU·h = "
              f"{bk['days']:.2f} 天   · E[power] = {st['E']:.4f} ± {st['se']:.4f}   "
              f"· P(power<0.5) = {st['p_lt_50']:.3f}   （M={ms}, N={ns}, {time.time()-t1:.0f}s）")
        print(f"        ΔGPU·h 相对 k=8 = {bk['gpu_h']-b8['gpu_h']:+.2f} GPU·h "
              f"（{bk['gpu_h']/b8['gpu_h']:.2f}×）；p 地板 = {2/2**k:.6f}")
        # ⚠ 距判据线 ≤2 se ⇒ 落在线上：⛔ 不能算「通过」，也不能算「不通过」
        gap = st["E"] - 0.70
        band = 2 * st["se"]
        tag = ("落在判据线上（⛔ 不能算通过）" if abs(gap) <= band else
               ("过线" if gap > 0 else "不过线"))
        print(f"        E[power] − 0.70 = {gap:+.4f}，2·se = {band:.4f} ⇒ {tag}")
    print()
    print("  ⚠ 读法：k 加大只买功效，**不改 δ***；语料效应若真实存在且 ≈2 pt，则功效随 k 上升。")

    head("§6b  候选 B：抬高 δ*（k 不动 = 8，预算不变）")
    print("  记法：δ* 是【判据】，不是训练参数 ⇒ 抬高 δ* **不多花一卡时**，代价是只能声称「能检出 ≥ δ* 的效应」")
    grid = [2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0]
    ms, ns = 2000, 2000
    sigb = np.sqrt(draw_sigma2(rng, ms, s2))
    rows = []
    for d in grid:
        pd = power_for_sigmas(sigb, d, K_MAIN, signs8, ns, rng)
        st = summarize(pd, ns)
        rows.append((d, st))
        print(f"  δ* = {d:>3.1f} pt · k={K_MAIN} ⇒ E[power] = {st['E']:.4f} ± {st['se']:.4f}"
              f"   P(power<0.5) = {st['p_lt_50']:.3f}")
    ok = [r for r in rows if r[1]["E"] >= 0.70]
    if ok:
        d_min = min(r[0] for r in ok)
        print(f"  ⇒ 网格上最小的可行 δ* = {d_min} pt（E[power] = "
              f"{[r[1]['E'] for r in rows if r[0]==d_min][0]:.4f}）")
    else:
        d_min = None
        print(f"  ⇒ 网格到 {grid[-1]} pt 仍 < 0.70（⚠ 未核网格外，⛔ 不写成「不可能」）")
    print()
    print(f"RESULT: GATE-FAIL  E[power]={s4['E']:.4f}  P(power<0.5)={s4['p_lt_50']:.4f}  rc=10"
          f"   耗时 {time.time()-t0:.1f} s")
    print("  ⇒ 两支候选见 §6a / §6b，⛔ 本脚本不选、不预注册、不排队、⛔ 不写任何「自动起跑」。")
    return 10


if __name__ == "__main__":
    sys.exit(main())
