# -*- coding: utf-8 -*-
"""四臂主出口（trend 精确置换）的**功效 / 最小可检测效应（MDE）** —— 只读 · 零 GPU。

═══ 为什么需要它（Goal①：本应是对的，却导致失败）═══
主出口 = `T = Σ c_j · score(L_j)`，`trend_p` 对 4 个臂分数做 4!=24 精确置换。
冻结件只证明了**地板 1/24=0.0417 < α**（可达性），⛔ 从未算过**功效**（A5 §6.2 逐字承认）。
⇒ 若真实的换序效应小于本实验的 MDE，运行约 96 GPU·h 后会得到「无峰」，
   而这个「无峰」会**读成『顺序不重要』** —— 其实只是**测不到**。

═══ 噪声模型（⛔ 不是我拍的，来源逐条写出）═══
· `σ_seed = 0.0280`：**实测**，来自 `four_arm_verdict.py:121-126` 记录的
  `hard_ruler_v1` 48 题上**同一个模型** 5 个 seed 的 strict 成功率
  (0.4167/0.4167/0.4792/0.4167/0.4167, n=5)。⚠ 它是**下界参考**（题级共同成分会更大）。
· 6 个 seed 平均 ⇒ `σ_arm = σ_seed/√6`。
· ⚠ **假设**：6 个 seed 是 6 次独立重跑 ⇒ `Var(score) = σ_seed²/6`。
  ⛔ 这个假设没有实测支撑；σ_seed 本身是 n=5 的估计（自由度 4，~35% 相对误差）。
· ⚠⚠ **两个方向都存在，且指向相反**（⛔ 不许只挑一边）：
  - 若 seed 效应**跨臂共同**（同 seed ⇒ 同初始化 ⇒ 同一偏移），它在 `T=Σc·score` 里被 `Σc=0` 抵消
    ⇒ 0.01143 **高估**了对比噪声 ⇒ 真实功效**更高**；
  - 若存在**臂×题**交互（不同训练让不同题翻面），它⛔ 不被「同一模型 5 seed」测到
    ⇒ 0.01143 **低估** ⇒ 真实功效**更低**（生产者 `four_arm_verdict.py:121-126` 的注释取这一方向）。
  ⇒ **方向未知** ⇒ 本件的 MDE 只读成**数量级**，⛔ 不是一位小数。

═══ 判据（准则 10：两个方向都喂）═══
· 真零效应 A=0 ⇒ 拒绝率应 ≈ 精确 α 上界 1/24 = 4.17%（⛔ 不是 5%）—— 这是**必须绿**的那一半。
· 已知大效应 A=0.06 ⇒ 拒绝率应高（⛔ 若也是 4%，说明模拟或检验接错了）。
"""
import importlib.util
import math
import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]   # docs/marathon/ ⇒ 仓根
spec = importlib.util.spec_from_file_location("_fv_power", ROOT / "docs" / "marathon" / "four_arm_verdict.py")
m = importlib.util.module_from_spec(spec)
sys.modules["_fv_power"] = m
spec.loader.exec_module(m)

C = m.C_FROZEN
SIGMA_SEED = 0.0280
SIGMA_ARM = SIGMA_SEED / math.sqrt(6)
SIGMA_T = SIGMA_ARM * math.sqrt(sum(x * x for x in C))
TRIALS = 20000
ALPHA = 0.05
rng = random.Random(20261017)


def power_for(delta_T, trials=TRIALS):
    """给**对比值** `Δ_T = Σ c·μ`（accuracy 单位），返回 trend 检验的拒绝率。

    ⭐ 备择假设取 `μ = Δ_T · c`（c 已归一化 ‖c‖=1 ⇒ Σc·μ = Δ_T）——
      这样功效只依赖一个数（Δ_T），⛔ 不依赖我替它挑的峰形；峰形只在下节的**换算**里出现。
    """
    mu = [delta_T * cj for cj in C]
    hit = 0
    for _ in range(trials):
        sc = [mu[j] + rng.gauss(0.0, SIGMA_ARM) for j in range(4)]
        p, _n = m.trend_p(sc, C)
        if p < ALPHA:
            hit += 1
    return hit / trials


print("=== 四臂 trend 主出口 · 功效 ===")
print("σ_seed=%.4f（实测 n=5 · 下界参考） · σ_arm=σ_seed/√6=%.5f · σ_T=%.5f"
      % (SIGMA_SEED, SIGMA_ARM, SIGMA_T))
print("（每个点 %d 次模拟；α=%.2f；精确地板 1/24=%.4f）" % (TRIALS, ALPHA, 1 / 24))
print()
print("%-14s %-10s %s" % ("Δ_T(accuracy)", "z=Δ_T/σ_T", "power"))
for d in (0.0, 0.005, 0.010, 0.015, 0.020, 0.025, 0.030, 0.040, 0.050, 0.060):
    pw = power_for(d)
    print("%-14.3f %-10.2f %.3f%s" % (d, d / SIGMA_T, pw,
                                     "   ← 零效应（应≈1/24=0.042）" if d == 0 else ""))

print()
print("=== 换算成【峰幅】（峰值臂 − 两端臂，accuracy）===")
print("⚠ 换算是**形状依赖**的：下面用两种形状各算一次（⛔ 不是唯一答案）")
for name, shape in (("A 单峰@L31 [0,.35,1,.85]", [0.0, 0.35, 1.0, 0.85]),
                    ("B 陡峰@L31   [0,.15,1,.30]", [0.0, 0.15, 1.0, 0.30])):
    coef = sum(cj * sj for cj, sj in zip(C, shape))
    print("  %s ⇒ Δ_T = %.4f × 峰幅（Σc·shape=%.4f）" % (name, coef, coef))
    for amp in (0.02, 0.03, 0.04, 0.05, 0.08, 0.10):
        d = coef * amp
        pw = power_for(d, trials=8000)
        print("     峰幅 %.2f ⇒ Δ_T=%.4f ⇒ power≈%.2f" % (amp, d, pw))

print()
print("=== 绑定的那一比：L31 − L48 的差 D（accuracy）===")
print("形状族 μ ∝ [0, D/2, D, D/2]（峰在 L31）· 每个 D 用 8000 次模拟")
print("%-10s %-14s %-14s" % ("D", "σ_arm=0.0114(悲观)", "σ_arm=0.0040(若共同 seed 效应抵消后)"))
rng2 = random.Random(7)
for D in (0.005, 0.010, 0.015, 0.020, 0.030, 0.050):
    outs = []
    for sg in (SIGMA_ARM, 0.0040):
        hit = 0
        mu = [0.0, D / 2, D, D / 2]
        for _ in range(8000):
            sc = [mu[j] + rng2.gauss(0.0, sg) for j in range(4)]
            p, _n = m.trend_p(sc, C)
            if p < ALPHA:
                hit += 1
        outs.append(hit / 8000)
    print("%-10.3f %-14.3f %-14.3f" % (D, outs[0], outs[1]))
print()
print("⚠ 两个 σ 都不是实测：0.0114 = σ_seed/√6（σ_seed 实测，但折算假设未测 ⇒ 方向未知）;")
print("   0.0040 = 纯假设。⇒ 本表只给**数量级**，真正的 σ 是【臂×seed 交互】，从未测过。")
print("   0.0114 的两个方向：跨臂共同的 seed 偏移被 Σc=0 抵消 ⇒ 高估；臂×题 交互未被测到 ⇒ 低估。")
