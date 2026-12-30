# -*- coding: utf-8 -*-
r"""C1 —— 语料腿【冻结预注册】的设计计算（⛔ 零 GPU、零 API、只读）。

本件只做一件事：把 `PREREG-C1-corpus-block-20261102.md` 里出现的**每一个数**当场算出来并打印。
预注册文件的第 §9 节把本件的输出文件当作它自己的证据 —— 判据是「文件里每个数字都能在这一行
找到」，⛔ 不接受「我记得」。

## 它回答什么

(B) 已证：在 tc1095 上，**换语料**（v5→v6）挪动的题数（净 −11）落在**换 seed** 的跨度内
（+29 / −10），所以「每语料 1 个 seed」的设计下语料腿**不可识别**。
(C) 要回答的是**下一步怎么设计才可识别**，以及**要花多少**。

## 关键事实（本件当场复核，⛔ 不转述）

1. **训练在固定 seed 下是逐字节可复现的**：同一 seed、同一语料、重训一次
   （`arms_v6_20261030/s20261019` vs `arms_v6_r1_20261031/s20261019`），
   `adapter_model.safetensors` 的 sha256 **相同**，且逐题判定 **0 翻转**。
   ⇒ 唯一的随机源就是 seed ⇒ 配对区组（同 seed 跨语料）是**纯**对照，没有「重训噪声」这一项。
   ⇒ 也意味着**重跑同一 seed 没有意义**，复制只能来自**新 seed**。
2. 两个语料 **行数相同**（1212）⇒ 同 seed 下 opt steps（227）、warmup（6）、LR 日程**逐项相同**，
   块内只差**行的内容**。这让「块」是干净的。
3. 现有 **3 个已配对的块**（seed 1019/1020/1021 × v5/v6）。⚠ 这三个块我已经看过（F7 用过 1021）
   ⇒ 按本仓「结果划定的子域是循环自证」的规矩，它们**只能当 pilot**（用于估 σ），
   **⛔ 不进确认集**。确认集必须是**新 seed**。

## rc

0 = 算完且断言全过 · 2 = 缺前置 · 4 = 断言不符（设计前提不成立）
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import pathlib
import re
import sys
from fractions import Fraction

import numpy as np
from scipy.stats import t as student_t

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
H = REPO / "logs/tmp/_mc4"
TDIR = REPO / "logs/holdout/tc1095_run_20261026"

# ── 已存在的腿（pilot 与对照），⛔ 一条都不新跑 ──────────────────────────────
LEGS = {
    # name        eval 相对路径                                                        adapter 相对路径
    "v5_s19": ("evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json", "arms_v5_20261026/s20261019"),
    "v5_s20": ("evals_v5n2_20261101/s20261020_tc1095v5n2_arms_v5_n2_20261101.json", "arms_v5_n2_20261101/s20261020"),
    "v5_s21": ("evals_v5n3_20261101/s20261021_tc1095v5n3_arms_v5_n3_20261101.json", "arms_v5_n3_20261101/s20261021"),
    "v6_s19": ("evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json", "arms_v6_20261030/s20261019"),
    "v6_s20": ("evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json", "arms_v6_r2_20261031/s20261020"),
    "v6_s21": ("evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json", "arms_v6_n3_20261101/s20261021"),
    # 两条对照
    "v6_s19_reeval": ("evals_v6_rerun_20261031/s20261019_tc1095r0_arms_v6_20261030.json", "arms_v6_20261030/s20261019"),
    "v6_s19_retrain": ("evals_v6_r1_20261031/s20261019_tc1095r1_arms_v6_r1_20261031.json", "arms_v6_r1_20261031/s20261019"),
}
PILOT_SEEDS = (20261019, 20261020, 20261021)
PILOT_PAIRS = {20261019: ("v5_s19", "v6_s19"), 20261020: ("v5_s20", "v6_s20"), 20261021: ("v5_s21", "v6_s21")}

# `_land_v6n3_20261101.py` 自己印的 1 位小数读数（⚠ 校准用，⛔ 不是输入）
EXPECT_1DP = {"v5_s19": 92.7, "v5_s20": 92.8, "v5_s21": 92.2,
              "v6_s19": 92.1, "v6_s20": 94.8, "v6_s21": 91.2}

# ── 冻结的设计常数（本件只负责**算**它们，⛔ 不选它们）────────────────────────
K_BLOCKS = 8                      # 配对块数 ⇒ 置换检验 p 地板 = 2/2^k
FRESH_SEEDS = [20261110 + i for i in range(K_BLOCKS)]   # 确认集 seed（与 pilot 不相交）
ALPHA = 0.05
POWER = 0.80
DELTA_STAR = 2.0                  # 「值得追的最小语料效应」，单位 = 百分点
N_ITEMS = 1095
N_TRAIN_ROWS = 1212

BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<58} 期望 {exp!r:>16} · 复算 {got!r:>16}")
    if not ok:
        BAD.append(label)


def want_in(label, got, lo, hi):
    ok = lo <= got <= hi
    print(f"  {'✓' if ok else '⛔'} {label:<58} 要求 [{lo}, {hi}] · 复算 {got!r}")
    if not ok:
        BAD.append(label)


def die(c, m):
    print(f"[FATAL] {m}", flush=True)
    sys.exit(c)


def perm_p(diffs) -> Fraction:
    """精确双侧符号翻转置换：统计量 = |mean|，枚举 2^k 个符号赋值。"""
    n = len(diffs)
    obs = abs(sum(diffs))
    cnt = 0
    for signs in itertools.product((1, -1), repeat=n):
        if abs(sum(s * d for s, d in zip(signs, diffs))) >= obs - 1e-12:
            cnt += 1
    return Fraction(cnt, 2 ** n)


def t_mde(k: int, sigma: float, alpha=ALPHA, power=POWER) -> float:
    """配对设计的 MDE（百分点，t 形式）：(t_{1-α/2,k-1} + t_{power,k-1})·σ/√k。

    ⚠ 名字里不许再出现「正态」：本式用的是 t 分位数。正态近似 = 2.801585·σ/√k，另报。
    """
    return (student_t.ppf(1 - alpha / 2, k - 1) + student_t.ppf(power, k - 1)) * sigma / math.sqrt(k)


def sim_mde(k: int, sigma: float, rng, delta_grid, reps=4000) -> dict:
    """固定 RNG 的蒙特卡洛：置换检验在 δ 网格上的拒绝率（α=0.05）。"""
    S = np.array(list(itertools.product((1, -1), repeat=k)), dtype=np.float64)  # (2^k, k)
    out = {}
    for d in delta_grid:
        x = rng.normal(d, sigma, size=(reps, k))            # (reps, k)
        # 每个 rep 与全部 2^k 个符号向量做内积 ⇒ (reps, 2^k)；比较 |Σ| 即可（/k 是同一常数）
        stat = np.abs(x @ S.T)                              # (reps, 2^k)
        obs = np.abs(x.sum(axis=1))[:, None]                # (reps, 1)
        p = (stat >= obs - 1e-12).mean(axis=1)              # 每个 rep 的精确置换 p
        out[d] = float((p <= ALPHA).mean())
    return out


def main() -> int:
    tasks = TDIR / "tasks.jsonl"
    if not tasks.exists():
        die(2, f"缺前置 {tasks}")
    ALL = sorted(json.loads(x)["id"] for x in tasks.read_text(encoding="utf-8").split("\n") if x.strip())
    if len(ALL) != N_ITEMS:
        die(2, f"题集 {len(ALL)} 道（应 {N_ITEMS}）")

    print("=" * 104)
    print("§0  输入与版本（⛔ 每个数字都在本行打印出来之后才被引用）")
    print("=" * 104)
    import scipy
    print(f"  python {sys.version.split()[0]} · numpy {np.__version__} · scipy {scipy.__version__}")
    print(f"  题集 {tasks} · {len(ALL)} 道")
    print(f"  设计常数 k={K_BLOCKS} · α={ALPHA} · power={POWER} · δ*={DELTA_STAR} pt · 确认集 seed={FRESH_SEEDS}")

    # ── §1 腿普查 ──────────────────────────────────────────────────────────
    OK, META = {}, {}
    for name, (ev, arm) in LEGS.items():
        p_ev = H / ev
        if not p_ev.exists():
            die(2, f"缺评测件 {name}: {p_ev}")
        d = json.loads(p_ev.read_text(encoding="utf-8"))
        if d.get("corpus_n") != N_ITEMS:
            die(4, f"{name} corpus_n={d.get('corpus_n')}")
        a0 = list(d["detailed"])[0]
        OK[name] = {r["id"]: bool(r["ok"]) for r in d["detailed"][a0]}
        if set(OK[name]) != set(ALL):
            die(4, f"{name} id 集与题集不同")
        st = json.loads((H / arm / "_ckpt" / "STATE.json").read_text(encoding="utf-8"))
        kk = st["key"]
        META[name] = {
            "seed": kk["seed"],
            "sha": kk["corpus_sha256"]["tasks.jsonl"],
            "base": kk["base_snapshot"],
            "n_train": kk["n_train"],
            "steps": kk["total_opt_steps"],
            # ⚠ seed 本身在 config 里 ⇒ 比「配置相同」时必须把它剔掉，否则每个 seed 都是一份新 config
            "cfg": json.dumps({q: v for q, v in kk["config"].items() if q != "seed"}, sort_keys=True),
            "cfg_seed": kk["config"].get("seed"),
            "elapsed": st["elapsed_s"],
            "acc": 100.0 * sum(OK[name].values()) / N_ITEMS,
            "adapter": arm,
        }

    print("\n" + "=" * 104)
    print("§1  腿普查（每条腿的 seed / 语料 sha / 配置，全部从它自己的 STATE.json 读）")
    print("=" * 104)
    for n, m in META.items():
        print(f"  {n:15s} seed={m['seed']} sha={m['sha'][:12]}… acc={m['acc']:7.3f}% "
              f"n_train={m['n_train']} steps={m['steps']} train={m['elapsed']:9.1f}s")
    print(f"\n  语料 v5 sha256（全量）= {META['v5_s19']['sha']}")
    print(f"  语料 v6 sha256（全量）= {META['v6_s19']['sha']}")
    print(f"  base_snapshot          = {META['v5_s19']['base']}")
    print(f"  config（剔除 seed）     = {META['v5_s19']['cfg']}")

    print("\n  ── 结构前提 ──")
    want("A1 八条腿的 id 集都 == 题集 1095", sorted({len(v) for v in OK.values()}), [N_ITEMS])
    want("A2 v5 三条腿语料 sha 相同", len({META["v5_s19"]["sha"], META["v5_s20"]["sha"], META["v5_s21"]["sha"]}), 1)
    want("A3 v6 三条腿语料 sha 相同", len({META["v6_s19"]["sha"], META["v6_s20"]["sha"], META["v6_s21"]["sha"]}), 1)
    want("A4 v5 与 v6 语料 sha 不同", META["v5_s19"]["sha"] != META["v6_s19"]["sha"], True)
    want("A5 八条腿 base_snapshot 相同", len({m["base"] for m in META.values()}), 1)
    want("A6 八条腿 config 相同", len({m["cfg"] for m in META.values()}), 1)
    want("A7 八条腿 n_train 相同", sorted({m["n_train"] for m in META.values()}), [N_TRAIN_ROWS])
    want("A8 八条腿 total_opt_steps 相同（⇒ 同 seed 下日程一致）",
         sorted({m["steps"] for m in META.values()}), [227])
    want("A9 三个 pilot seed 都存在", sorted({META[a]["seed"] for a, _ in PILOT_PAIRS.values()}), sorted(PILOT_SEEDS))

    # ── §2 两条对照：seed 是否足以决定 adapter ──────────────────────────────
    print("\n" + "=" * 104)
    print("§2  对照 —— 「重训噪声」这一项到底存不存在（⛔ 假设，当场量）")
    print("=" * 104)
    w1 = H / META["v6_s19"]["adapter"] / "adapter_model.safetensors"
    w2 = H / META["v6_s19_retrain"]["adapter"] / "adapter_model.safetensors"
    for p in (w1, w2):
        if not p.exists():
            die(2, f"缺权重 {p}")
    h1 = hashlib.sha256(w1.read_bytes()).hexdigest()
    h2 = hashlib.sha256(w2.read_bytes()).hexdigest()
    print(f"  同 seed 同语料重训：")
    print(f"    原   {w1.relative_to(H)}  {w1.stat().st_size} B  sha256={h1[:16]}…")
    print(f"    重训 {w2.relative_to(H)}  {w2.stat().st_size} B  sha256={h2[:16]}…")
    want("C1 两份 adapter 权重逐字节相同", h1 == h2, True)

    for a, b, tag in (("v6_s19", "v6_s19_reeval", "重评（同 adapter）"),
                      ("v6_s19", "v6_s19_retrain", "重训（同 seed 同语料）")):
        up = sum(1 for i in ALL if OK[b][i] and not OK[a][i])
        dn = sum(1 for i in ALL if OK[a][i] and not OK[b][i])
        print(f"  {tag:18s} 逐题翻转 升{up}/降{dn} · acc {META[a]['acc']:.3f}% vs {META[b]['acc']:.3f}%")
        want(f"C2 {tag} 逐题判定完全一致", (up, dn), (0, 0))

    print("  ⇒ 读法：本流水线在固定 seed 下**逐字节可复现**，重评也确定。")
    print("     故 seed 是**唯一**随机源 ⇒ 块内差的方差只含 seed 方差，不含重训/评测噪声。")
    print("     ⚠ 反过来：**重跑同一 seed 拿不到新信息**，复制只能来自新 seed。")

    # ── §3 pilot 的三个配对块 ──────────────────────────────────────────────
    print("\n" + "=" * 104)
    print("§3  pilot 配对块（⚠ 已看过 ⇒ 只用来估 σ，⛔ 不进确认集）")
    print("=" * 104)
    print(f"  {'seed':10s} {'v5 acc':>9s} {'v6 acc':>9s} {'Δ pt':>9s} {'升':>4s} {'降':>4s} {'净':>5s} {'符号':>4s}")
    diffs = []
    for s in PILOT_SEEDS:
        a, b = PILOT_PAIRS[s]
        up = sum(1 for i in ALL if OK[b][i] and not OK[a][i])
        dn = sum(1 for i in ALL if OK[a][i] and not OK[b][i])
        d = META[b]["acc"] - META[a]["acc"]
        diffs.append(d)
        print(f"  {s:10d} {META[a]['acc']:8.3f}% {META[b]['acc']:8.3f}% {d:+9.3f} {up:4d} {dn:4d} {up-dn:+5d} "
              f"{'+' if d > 0 else '-':>4s}")
    p3 = perm_p(diffs)
    print(f"  三个块自己的置换检验：p = {p3} = {float(p3):.3f}（k=3 的地板就是 0.25 ⇒ ⛔ 结构上判不出）")
    # 三个块符号不一致（−,+,−）且 |Σ| 很小 ⇒ 8 个符号赋值**全部**不小于观测值 ⇒ p = 1。
    # 这不是「效应为零」，是「3 块连地板 0.25 都到不了」。
    want("A9b pilot 三块的置换 p == 1（连地板 0.25 都到不了）", p3, Fraction(1))

    mean_d = sum(diffs) / len(diffs)
    sd_d = math.sqrt(sum((x - mean_d) ** 2 for x in diffs) / (len(diffs) - 1))
    se_d = sd_d / math.sqrt(len(diffs))
    tc = student_t.ppf(0.975, len(diffs) - 1)
    print(f"\n  块均值 {mean_d:+.3f} pt · 块间 sd {sd_d:.3f} pt（df={len(diffs)-1}）· "
          f"95% t 区间 [{mean_d-tc*se_d:+.3f}, {mean_d+tc*se_d:+.3f}] pt")
    from scipy.stats import chi2
    lo_sig = sd_d * math.sqrt((len(diffs) - 1) / chi2.ppf(0.975, len(diffs) - 1))
    hi_sig = sd_d * math.sqrt((len(diffs) - 1) / chi2.ppf(0.025, len(diffs) - 1))
    print(f"  σ̂ 自己的 95% 区间（χ², df=2）：[{lo_sig:.3f}, {hi_sig:.3f}] pt "
          f"⇒ 上界是下界的 {hi_sig/lo_sig:.1f} 倍")
    print(f"  ⇒ 3 个块只把语料效应夹到约 ±4 pt —— 这是**信息不足**，不是「零效应」。")
    print(f"  δ* = {DELTA_STAR} pt 换算成题数 = {DELTA_STAR/100*N_ITEMS:.1f} 道 / {N_ITEMS}")
    print(f"  δ*/σ̂ = {DELTA_STAR/sd_d:.2f} 倍")

    print("\n  ── 百分数读数与 `_land_v6n3_20261101.py` 自己印的 1 位小数对齐 ──")
    for n, e in EXPECT_1DP.items():
        want(f"A10 {n} 的 acc 四舍五入到 1 位", round(META[n]["acc"], 1), e)

    # ── §4 设计：k、地板、MDE ─────────────────────────────────────────────
    print("\n" + "=" * 104)
    print("§4  设计常数 —— 为什么 k 必须 ≥ 6，以及 k=8 能检出多大的效应")
    print("=" * 104)
    print("  精确符号翻转置换的 p 地板 = 2 / 2^k（全同号时的最小值）：")
    for k in (3, 4, 5, 6, 8, 10, 12, 23):
        floor = 2 / 2 ** k
        shown = f"{floor:.6f}" if floor >= 1e-4 else f"{floor:.3e}"
        print(f"    k={k:2d}  地板 p={shown:>10s}  {'✅ < α' if floor < ALPHA else '⛔ ≥ α ⇒ 结构上永远判不出'}")

    def tfloor(k):
        return 2 / 2 ** k
    want("A11 k=5 的置换地板 ≥ α（⇒ 5 块结构上不可判）", tfloor(5) < ALPHA, False)
    want("A12 k=6 的置换地板 < α", tfloor(6) < ALPHA, True)

    print(f"\n  用 pilot 的块间 sd σ̂={sd_d:.3f} pt（df=2，⚠ 极不稳）算 t(k−1) 形式的 MDE（⛔ 不是正态近似）：")
    mde = {}
    for k in (6, 8, 10, 12, 16, 23):
        mde[k] = t_mde(k, sd_d)
        print(f"    k={k:2d}  MDE={mde[k]:.3f} pt   （{'✅ ≤ δ*' if mde[k] <= DELTA_STAR else '⛔ > δ*'}）")
    want("A13 MDE 随 k 单调下降", all(mde[a] > mde[b] for a, b in zip(sorted(mde), sorted(mde)[1:])), True)

    print(f"\n  置换检验自己的 MDE（固定 RNG 模拟，k={K_BLOCKS}，reps=4000）：")
    rng = np.random.default_rng(20261102)
    grid = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0]
    power_at = sim_mde(K_BLOCKS, sd_d, rng, grid)
    for d in grid:
        print(f"    δ={d:4.1f} pt  拒绝率={power_at[d]:6.3f}")
    want_in("A14 H0 下置换检验的拒绝率 ≈ α（自身尺寸校准）", power_at[0.0], 0.03, 0.07)
    sim_m = next((d for d in grid if power_at[d] >= POWER), float("inf"))
    print(f"  ⇒ 置换检验在 k={K_BLOCKS} 下的 MDE(80%) ≈ {sim_m:.1f} pt（网格分辨率 0.5 pt）")

    print("\n  ── 置换检验的负控（已知会红 / 已知恒等）──")
    want("A15 八个同值正差 ⇒ p = 2/256", perm_p([1.0] * 8), Fraction(2, 256))
    want("A16 全零差 ⇒ p = 1", perm_p([0.0] * 8), Fraction(1))
    want("A17 符号翻转不改变 p（对称性）", perm_p([2.0, 2.0, -1.0, 2.0, 2.0, 2.0, 2.0, 2.0]),
         perm_p([-2.0, -2.0, 1.0, -2.0, -2.0, -2.0, -2.0, -2.0]))
    want("A18 四个正四个负 ⇒ 不显著（已知空样本必须不红）", perm_p([1, 1, 1, 1, -1, -1, -1, -1]) > ALPHA, True)

    # ── §5 GPU 预算 ────────────────────────────────────────────────────────
    print("\n" + "=" * 104)
    print("§5  GPU 预算（训练时长取自 STATE.json；评测时长取自 chain 日志自己印的那一行）")
    print("=" * 104)
    train_max = max(m["elapsed"] for m in META.values())
    train_src = max(META.items(), key=lambda kv: kv[1]["elapsed"])[0]
    print(f"  单腿训练：max {train_max:.1f} s = {train_max/3600:.4f} h（来自 {train_src}，{len(META)} 条腿取最大）")

    evals = []
    for lg in sorted(H.glob("*.log")):
        for m in re.finditer(r"\[评测\] rc=0 · ([\d.]+) s", lg.read_text(encoding="utf-8", errors="replace")):
            evals.append((lg.name, float(m.group(1))))
    if len(evals) < 3:
        die(2, f"评测时长只找到 {len(evals)} 条（应 ≥3）")
    for nm, v in evals:
        print(f"  单腿评测（greedy，1095 题，max_new=4096）：{v:9.1f} s   ← {nm}")
    eval_max = max(v for _, v in evals)
    print(f"  ⇒ 取最大 {eval_max:.1f} s = {eval_max/3600:.4f} h")

    legs = 2 * K_BLOCKS
    per_leg = train_max + eval_max
    per_leg3 = train_max + 3 * eval_max
    total = legs * per_leg
    total3 = legs * per_leg3
    print(f"\n  腿数 = 2 个语料 × {K_BLOCKS} 个新 seed = {legs} 条（⚠ 全部是新 seed，pilot 三条不复用）")
    print(f"  greedy 评测：  每腿 {per_leg:.1f} s = {per_leg/3600:.3f} h ⇒ 合计 {total:.0f} s = {total/3600:.2f} GPU·h")
    print(f"  majority@3：   每腿 {per_leg3:.1f} s = {per_leg3/3600:.3f} h ⇒ 合计 {total3:.0f} s = {total3/3600:.2f} GPU·h")
    print(f"  单卡严格排队（⛔ 不并行）：{total/86400:.2f} 天（greedy）/ {total3/86400:.2f} 天（majority@3）")
    for kk in (23,):
        l2, t2 = 2 * kk, 2 * kk * per_leg
        print(f"  若把分辨率压到 MDE≈1.0 pt（k={kk}）：{l2} 腿 ⇒ {t2:.0f} s = {t2/3600:.2f} GPU·h "
              f"= {t2/86400:.2f} 天（单卡 greedy）")
    print(f"  生成次数：{legs} 腿 × {N_ITEMS} 题 × 1（greedy）= {legs*N_ITEMS} 次；"
          f"× 3（majority@3）= {legs*N_ITEMS*3} 次")
    want("A19 预算恒等式（腿数×每腿 == 合计）", abs(total - legs * per_leg) < 1e-6, True)
    want("A20 预算下界（⛔ 不许塌到 0）", total > 0, True)

    # ── §6 确认集 seed 的新鲜度 ────────────────────────────────────────────
    print("\n" + "=" * 104)
    print("§6  确认集 seed 必须与盘上任何已用 seed 不相交（⛔ 不许把 pilot 当确认）")
    print("=" * 104)
    used = set()
    for st in H.glob("arms_*/s*/_ckpt/STATE.json"):
        try:
            used.add(json.loads(st.read_text(encoding="utf-8"))["key"]["seed"])
        except Exception:
            pass
    print(f"  盘上已用训练 seed（{len(used)} 个）：{sorted(used)}")
    print(f"  确认集 seed（{len(FRESH_SEEDS)} 个）：{FRESH_SEEDS}")
    want("A21 确认集与已用 seed 交集为空", sorted(set(FRESH_SEEDS) & used), [])
    want("A22 确认集与 pilot seed 交集为空", sorted(set(FRESH_SEEDS) & set(PILOT_SEEDS)), [])

    print("\n" + "=" * 104)
    if BAD:
        print(f"RESULT: FAIL —— {len(BAD)} 条断言不符：{BAD}")
        for b in BAD:
            print(f"  ⛔ {b}")
        return 4
    print("RESULT: PASS —— 设计前提全部成立；上面的每个数就是预注册文件可以引用的数")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
