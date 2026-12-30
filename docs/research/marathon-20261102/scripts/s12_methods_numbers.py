# -*- coding: utf-8 -*-
"""方法节的三个数 —— 每条主张一个可复算的入口。

    python -X utf8 docs/research/marathon-20261102/scripts/s12_methods_numbers.py --claim 1
    python -X utf8 docs/research/marathon-20261102/scripts/s12_methods_numbers.py --claim 2
    python -X utf8 docs/research/marathon-20261102/scripts/s12_methods_numbers.py --claim 3
    python -X utf8 docs/research/marathon-20261102/scripts/s12_methods_numbers.py --all

⛔ 零 GPU · 零 API · 只读（唯一写动作：无）。
⛔ 不产生新判据：三个数都已在别处出现过，本件只是把它们**从零重算一遍**并自证。
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import math
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
ALPHA = 0.05


def die(code: int, msg: str) -> None:
    print(f"⛔ {msg}")
    raise SystemExit(code)


# ─────────────────────────────────────────────────────────────────────────────
# 主张 1：精确符号翻转置换检验的 p 地板 = 2/2^k
# ─────────────────────────────────────────────────────────────────────────────
def perm_p(diffs) -> tuple[float, int, int]:
    """返回 (p, 命中数, 2^k)。统计量 T = |Σ d|，双侧。"""
    d = [float(x) for x in diffs]
    obs = abs(sum(d))
    k = len(d)
    hit = 0
    for s in itertools.product((1, -1), repeat=k):
        if abs(sum(si * di for si, di in zip(s, d))) >= obs - 1e-12:
            hit += 1
    return hit / 2 ** k, hit, 2 ** k


def claim1() -> int:
    print("=" * 78)
    print("主张 1 · 置换检验的 p 地板 = 2/2^k（定理 + 反例 + 正控）")
    print("=" * 78)
    print("定理：T = |Σ s_i d_i|，观测向量 s=(+1,…,+1) 与它的反向 (-1,…,-1) 都使 |Σ| = |Σd|")
    print("      ⇒ 命中数 ≥ 2 ⇒ p ≥ 2/2^k。与效应大小无关。\n")

    print("① 全等差分（效应任意大）下穷举枚举：")
    print(f"   {'k':>2} {'2^k':>6} {'命中':>4} {'p':>10} {'≤α=0.05?':>9}")
    ok = True
    for k in range(1, 13):
        for scale in (1.0, 1e9):          # 效应大小扫两个量级
            p, hit, tot = perm_p([scale] * k)
            if k in (1, 2, 3, 4, 5, 6, 8, 10, 12) and scale == 1e9:
                print(f"   {k:>2} {tot:>6} {hit:>4} {p:>10.6f} {str(p <= ALPHA):>9}")
            if abs(p - 2 / tot) > 1e-12:
                ok = False
        # 尺度不变：p 必须与 magnitude 无关
        if perm_p([1.0] * k)[0] != perm_p([1e9] * k)[0]:
            die(11, f"k={k} 的 p 随效应大小变了 ⇒ 不是纯排列量")
    if not ok:
        die(10, "全等差分下 p ≠ 2/2^k")
    print("   ↑ 尺度 1 与 1e9 逐位相同 ⇒ p 与效应大小无关（唯一决定它的是 k 和符号格局）\n")

    print("② 反例（k=5）：无论效应多大都到不了 0.05")
    p5, hit5, tot5 = perm_p([1e9] * 5)
    print(f"   d = [1e9]*5 ⇒ 命中 {hit5}/{tot5} ⇒ p = {p5:.6f} > α = 0.05 ⇒ **结构性不可能**")
    if not p5 > ALPHA:
        die(12, "k=5 反例不成立")
    print(f"   ⇒ k ≤ 5 的全部情形：p ≥ 2/2^5 = 0.0625 > 0.05（k 更小只会更大）\n")

    print("③ 正控（k=8）：同样的全等差分，p 到得了 0.05 以下")
    p8, hit8, tot8 = perm_p([1.0] * 8)
    print(f"   d = [1]*8 ⇒ 命中 {hit8}/{tot8} ⇒ p = {p8:.7f} ≤ α ⇒ 可达")
    if not p8 <= ALPHA:
        die(13, "k=8 正控不成立 ⇒ 判据可能恒红")
    print()

    print("④ 非全等差分不会更小（随机抽样 200 组，逐组枚举）：")
    rng = np.random.default_rng(20261102)
    worst = {}
    for k in (3, 5, 8):
        ps = []
        for _ in range(200):
            d = rng.normal(0, 1.6, size=k)
            ps.append(perm_p(d)[0])
        worst[k] = (min(ps), 2 / 2 ** k)
        print(f"   k={k}: 200 组里最小 p = {min(ps):.6f} · 地板 2/2^k = {2/2**k:.6f}"
              f" {'✅ 不低于地板' if min(ps) >= 2/2**k - 1e-12 else '⛔ 低于地板'}")
        if min(ps) < 2 / 2 ** k - 1e-12:
            die(14, f"k={k} 出现低于地板的 p ⇒ 地板不是下界")
    print("\n✅ 主张 1 全部断言通过")
    return 0


# ─────────────────────────────────────────────────────────────────────────────
# 主张 2：max-of-k-controls 规则的假阳性率 = 1/(k+1)
# ─────────────────────────────────────────────────────────────────────────────
def rule_fpr_mc(k: int, ctrl_draw, trt_draw, reps: int) -> float:
    """对照与处理**分别**抽样 —— ⚠ 早先两处共用一个 draw，位移被同时加到两边，
    于是「真效应」一节打印出三条同样的 0.33，而句子还写着「上升」。已按行修掉。"""
    ctrl = ctrl_draw(size=(reps, k))
    trt = trt_draw(size=reps)
    return float((trt > ctrl.max(axis=1)).mean())


def claim2() -> int:
    print("=" * 78)
    print("主张 2 · 「处理 > k 个对照的最大值」的 FPR = 1/(k+1)（与 n、与效应大小无关）")
    print("=" * 78)
    print("推导：H0 下 k+1 个统计量可交换 ⇒ 每个成为最大者的概率相同 = 1/(k+1)。")
    print("      规则只在处理组是最大者时开火 ⇒ FPR = 1/(k+1)。无 tie 时精确。\n")

    rng = np.random.default_rng(20261102)
    R = 200_000
    print(f"① 连续分布（正态，无 tie）· R={R}")
    print(f"   {'k':>2} {'1/(k+1)':>9} {'MC':>9} {'差':>9}")
    for k in (1, 2, 3, 5, 10):
        fpr = rule_fpr_mc(k,
                          lambda size: rng.normal(0, 1, size=size),
                          lambda size: rng.normal(0, 1, size=size), R)
        print(f"   {k:>2} {1/(k+1):>9.4f} {fpr:>9.4f} {fpr-1/(k+1):>+9.4f}")
        if abs(fpr - 1 / (k + 1)) > 0.006:
            die(20, f"k={k} 的 MC 与 1/(k+1) 不符")
    print()

    print("② 与 n 无关（同一个 k=2，样本量差 1000 倍）")
    print("   ⚠ 离散分布有 tie；规则是**严格大于**才开火 ⇒ FPR ≤ 1/(k+1)，n 越小 tie 越多、越保守")
    for n in (10, 10_000):
        ctrl = rng.binomial(n, 0.3, size=(R, 2))
        trt = rng.binomial(n, 0.3, size=R)
        f = float((trt > ctrl.max(axis=1)).mean())
        tie = float((trt == ctrl.max(axis=1)).mean())
        print(f"   n={n:>6}: FPR = {f:.4f} · P(处理与最大对照相等) = {tie:.4f}"
              f" · 上界 1/(k+1) = 0.3333")
    print("   ⇒ 两个 n 的 FPR 都不 > 1/3，偏离量由 tie 解释（n 小时 tie 大）\n")

    print("③ 真效应存在时开火率必须上升（否则规则恒假，判据无意义）")
    rates = []
    for shift in (0.0, 1.0, 3.0):
        f = rule_fpr_mc(2,
                        lambda size: rng.normal(0, 1, size=size),
                        lambda size, s=shift: rng.normal(s, 1, size=size), R)
        rates.append(f)
        print(f"   处理组位移 {shift:>3.1f} sd: 开火率 = {f:.4f}")
    # ⚠ 判决句由数决定，不是我手写
    rise = rates[0] < rates[1] < rates[2] and rates[2] > 0.95
    print(f"   ⇒ {rates[0]:.4f} → {rates[1]:.4f} → {rates[2]:.4f}："
          f"{'单调上升且 3 sd 时接近必开火 ✅ 规则既非恒真也非恒假' if rise else '⛔ 没升 ⇒ 本节不成立'}")
    if not rise:
        die(21, "真效应下开火率没上升 ⇒ 「规则非恒假」不能成立")
    print()

    print("④ 落到本项目：k=2（两条同语料异 seed 对照）⇒ FPR = 1/3 = 0.3333")
    print("   ⚠ 这正是 §5.12 R1 规则（C189）与 §4.6 抗遗忘面地板（C145）共用的形状。")
    print("\n✅ 主张 2 全部断言通过")
    return 0


# ─────────────────────────────────────────────────────────────────────────────
# 主张 3：同 seed 重跑字节级复现 —— **n=1**
# ─────────────────────────────────────────────────────────────────────────────
def digest(p: pathlib.Path, alg: str) -> str:
    h = hashlib.new(alg)
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def claim3() -> int:
    print("=" * 78)
    print("主张 3 · 固定 seed 下训练与解码逐位复现 ⇒ 随机性只来自 seed —— **n = 1 个 seed**")
    print("=" * 78)
    PAIRS = [
        ("A/A（magnet_v2 原跑 vs 独立重跑）",
         REPO / "logs/tmp/_mc4/distill_v2_magnet_v2_arm_7b/s20261019/adapter_model.safetensors",
         REPO / "logs/tmp/_mc4/arms_aa_20261026/s20261019/adapter_model.safetensors", "md5"),
        ("v6 vs v6_r1（同语料同 seed 重跑）",
         REPO / "logs/tmp/_mc4/arms_v6_20261030/s20261019/adapter_model.safetensors",
         REPO / "logs/tmp/_mc4/arms_v6_r1_20261031/s20261019/adapter_model.safetensors", "sha256"),
    ]
    for name, a, b, alg in PAIRS:
        if not (a.exists() and b.exists()):
            die(30, f"缺文件：{a if not a.exists() else b}")
        da, db = digest(a, alg), digest(b, alg)
        same = da == db
        print(f"\n{name}")
        print(f"  {alg}(A) = {da}  {a.stat().st_size:,} B")
        print(f"  {alg}(B) = {db}  {b.stat().st_size:,} B")
        print(f"  ⇒ {'逐字节相同 ✅' if same else '⛔ 不同'}")
        if not same:
            die(31, f"{name} 未复现")

    print("\n解码侧（两臂的原始输出逐字节相同）：")
    raws = [REPO / "logs/tmp/_mc4/_raw/s20261019_tc1095_distill_v2_magnet_v2_arm_7b/details_raw.jsonl",
            REPO / "logs/tmp/_mc4/_raw/s20261019_tc1095_arms_aa_20261026/details_raw.jsonl"]
    hs = [digest(p, "sha256") for p in raws]
    print(f"  sha256 = {hs[0][:16]}… / {hs[1][:16]}… · {raws[0].stat().st_size:,} B ×2")
    if hs[0] != hs[1]:
        die(32, "原始输出不同 ⇒ 解码侧不确定")

    print("\n负控（已知不同的两臂，判据必须变红）：")
    v6 = REPO / "logs/tmp/_mc4/arms_v6_20261030/s20261019/adapter_model.safetensors"
    v5 = REPO / "logs/tmp/_mc4/arms_v5_20261026/s20261019/adapter_model.safetensors"
    if v5.exists():
        d6, d5 = digest(v6, "sha256"), digest(v5, "sha256")
        print(f"  sha256(v6)={d6[:16]}…  sha256(v5)={d5[:16]}… ⇒ "
              f"{'不同 ✅（判据不是恒真）' if d6 != d5 else '⛔ 相同 ⇒ 判据恒真，作废'}")
        if d6 == d5:
            die(33, "负控未变红")
    else:
        print(f"  ⚠ 缺 {v5} ⇒ 负控未跑（未核），⛔ 不许把本句读成「判据已验证非恒真」")

    print("\n⭐ 计数（这一节唯一要记住的数）：")
    print("   n_replicates = 2（两对独立同 seed 重跑，各自逐字节相同）")
    print("   n_seeds      = 1（全部在 seed 20261019）")
    print("   ⇒ 可以写：「在这个 seed 上，训练与解码没有可观测的 run-to-run 噪声」。")
    print("   ⛔ 不许写：「复现性已确立 / reproducibility established」——")
    print("      一个 seed 分不开 seed 与语料，也测不到 seed 之间的复现性。")
    print("\n✅ 主张 3 全部断言通过")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claim", type=int, choices=(1, 2, 3))
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    fns = {1: claim1, 2: claim2, 3: claim3}
    todo = [1, 2, 3] if (a.all or a.claim is None) else [a.claim]
    for i in todo:
        fns[i]()
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
