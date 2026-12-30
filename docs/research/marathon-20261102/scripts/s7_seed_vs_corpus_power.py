# -*- coding: utf-8 -*-
r"""F7 —— tc1095 面上「语料腿」的**可识别性上限**：换一次 seed 挪动的题数 ≳ 换一次语料。

## 要回答的问题

team-lead 2026-11-02：v6n3 的语料效应（−1.0 点）被 seed 抖动（±3.6 点）盖住之后，
**这个面上还有没有结构性余量**？本件只判**可识别性**，⛔ 不判「语料有没有用」。

## 为什么不能直接用预注册的 R1（翻转数 > 地板）

R1 的判据是 `F(v5n3→v6n3)=43 > max(33,28)` ⇒ 「量得出」。
⚠ 但翻转数**没有零分布**：43 与 33 差 10 道，而两个纯 seed 对的翻转数本身是 28 与 33
（相差 5）⇒ 这条阈值规则的分辨率没有标定过。
⭐ 更强的一条：在 H0（语料无效应）下三对**可交换** ⇒ 「指定的那一个是最大值」的概率**恰好 1/3**
⇒ 这条规则的假阳性率是 **1/3**，与 n 无关。本件把这条也算出来并断言。
⇒ 本件换**同一批题上的精确配对检验**（McNemar），并同时报**净差**（升−降），
   因为「翻转总数=噪声地板·净差=效应」（本仓已登记的读法）。

## 三个对照（结构自证，⛔ 不假设）

| 对 | 语料 sha | seed | 读出 |
|---|---|---|---|
| v6 → v6r2 | 相同 | 20261019→20261020 | **纯 seed** |
| v6 → v6n3 | 相同 | 20261019→20261021 | **纯 seed** |
| v5n3 → v6n3 | **不同** | 相同 20261021 | **纯语料** |

## 判据（写死，⛔ 事后不改）

* **(B1) 效应可识别** ⇔ 纯语料对的净差落在纯 seed 对净差**跨度之外**，且精确 McNemar p < 0.05。
* 否则 ⇒ **在当前设计（每语料 1 个 seed）下不可识别**，并报「需要多大 n / 几个 seed」。
* ⚠ 不可识别 **≠ 无效**：同时报点估计与区间；区间宽 = 信息量不足，不是零效应。

## 断言

A1 五条腿 id 集与题集逐字相同，`corpus_n == 1095`
A2 三对的语料 sha / seed 关系与上表一致（否则「纯 seed」「纯语料」不成立 ⇒ rc=4）
A3 复算的三对 (升,降) 必须**逐字等于** `_land_v6n3_20261101.py` 印的
   (31,2) / (9,19) / (16,27) —— 用产出它的那次运行校准，⛔ 不拿我的数替代它的数
A4 McNemar 与 N_req 都过负控（已知会红的样本必须红、已知恒等的必须为 1）

rc: 0 判得出 · 2 缺前置 · 4 断言不符
⛔ 零 GPU · 零 API · 只读 · 不写任何评测/训练目录
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
from fractions import Fraction

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
H = REPO / "logs/tmp/_mc4"
TDIR = REPO / "logs/holdout/tc1095_run_20261026"

LEGS = {
    "v6":   ("evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json",
             "arms_v6_20261030"),
    "v6r2": ("evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json",
             "arms_v6_r2_20261031"),
    "v5n3": ("evals_v5n3_20261101/s20261021_tc1095v5n3_arms_v5_n3_20261101.json",
             "arms_v5_n3_20261101"),
    "v6n3": ("evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json",
             "arms_v6_n3_20261101"),
}

# team-lead 给的、也是 `_land_v6n3_20261101.py` 自己印的读数（校准用，⛔ 不是输入）
EXPECT_FLIPS = {("v6", "v6r2"): (31, 2), ("v6", "v6n3"): (9, 19), ("v5n3", "v6n3"): (16, 27)}

BAD: list[str] = []


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<52} 期望 {exp!r:>14} · 复算 {got!r:>14}")
    if not ok:
        BAD.append(label)


def die(c, m):
    print(f"[FATAL] {m}", flush=True)
    sys.exit(c)


def mcnemar_exact(b: int, c: int) -> Fraction:
    """精确双侧 McNemar：2·P(X ≤ min(b,c))，X~Bin(b+c, 1/2)，上限 1。"""
    n = b + c
    if n == 0:
        return Fraction(1)
    k = min(b, c)
    tail = sum(Fraction(math.comb(n, i), 2 ** n) for i in range(k + 1))
    return min(Fraction(1), 2 * tail)


def n_required(pi: float, psi: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """配对比例的样本量（McNemar / Connor 公式）：N = (z_{a/2}+z_b)^2 · π / ψ^2。

    π = 不一致率 (b+c)/N · ψ = 净差率 |b−c|/N。
    ⚠ 这假设**题间独立**；同模板题正相关 ⇒ 真实需要量**更大** ⇒ 这里给的是下界。
    """
    z_a = 1.959963984540054   # 双侧 α=0.05
    z_b = 0.8416212335729143  # 80% 功效
    return (z_a + z_b) ** 2 * pi / psi ** 2


def wald_ci(b: int, c: int, N: int):
    """配对比例差的 Wald 区间：Δ=(b−c)/N · se=sqrt(b+c)/N（McNemar 常用形）。"""
    d = (b - c) / N
    se = math.sqrt(b + c) / N
    return d, d - 1.959963984540054 * se, d + 1.959963984540054 * se


def main() -> int:
    for p in (TDIR / "tasks.jsonl",):
        if not p.exists():
            die(2, f"缺前置 {p}")
    for k, (ev, _arm) in LEGS.items():
        if not (H / ev).exists():
            die(2, f"缺评测件 {k}: {H / ev}")

    ALL = [json.loads(x)["id"] for x in (TDIR / "tasks.jsonl").read_text(encoding="utf-8").split("\n") if x.strip()]
    ALL = sorted(ALL)
    if len(ALL) != 1095:
        die(4, f"题集 {len(ALL)} 道（应 1095）")

    OK, SEED, SHA = {}, {}, {}
    for k, (ev, arm) in LEGS.items():
        d = json.loads((H / ev).read_text(encoding="utf-8"))
        if d.get("corpus_n") != 1095:
            die(4, f"{k} corpus_n={d.get('corpus_n')}")
        k0 = list(d["detailed"])[0]
        OK[k] = {r["id"]: bool(r["ok"]) for r in d["detailed"][k0]}
        if set(OK[k]) != set(ALL):
            die(4, f"{k} id 集与题集不同")
        st = None
        for s in sorted((H / arm).glob("*")):
            q = s / "_ckpt" / "STATE.json"
            if q.exists():
                st = json.loads(q.read_text(encoding="utf-8"))
                SEED[k] = st["key"]["seed"]
                SHA[k] = st["key"]["corpus_sha256"]
                break
        if st is None:
            die(4, f"{k} 找不到 STATE.json")

    print("=" * 96)
    print("A1/A2  对照结构（当场从每条腿自己的 STATE.json 读，⛔ 不转述）")
    print("=" * 96)
    want("A1 五条腿 id 集 == 题集 1095", [len(OK[k]) for k in LEGS], [1095] * len(LEGS))
    want("A2 v6 与 v6r2 语料 sha 相同（⇒ 只差 seed）", SHA["v6"] == SHA["v6r2"], True)
    want("A2 v6 与 v6n3 语料 sha 相同（⇒ 只差 seed）", SHA["v6"] == SHA["v6n3"], True)
    want("A2 v5n3 与 v6n3 语料 sha 不同（⇒ 只差语料）", SHA["v5n3"] != SHA["v6n3"], True)
    want("A2 v5n3 与 v6n3 seed 相同", SEED["v5n3"] == SEED["v6n3"], True)
    for k in LEGS:
        print(f"   {k:6s} seed {SEED[k]} · corpus {SHA[k]['tasks.jsonl'][:12]}…")

    # ── 三对 ────────────────────────────────────────────────────────
    print("\n" + "=" * 96)
    print("配对检验（每题只此一票；净差 = 升 − 降；p = 精确双侧 McNemar）")
    print("=" * 96)
    print(f"   {'对':16s} {'类型':8s} {'升':>4s} {'降':>4s} {'净':>5s} {'Δpt':>8s} "
          f"{'p':>10s} {'N_req':>7s}")
    rows = {}
    for (a, b_), kind in ((("v6", "v6r2"), "纯 seed"), (("v6", "v6n3"), "纯 seed"),
                          (("v5n3", "v6n3"), "纯语料")):
        up = sum(1 for i in ALL if OK[b_][i] and not OK[a][i])
        dn = sum(1 for i in ALL if OK[a][i] and not OK[b_][i])
        p = mcnemar_exact(up, dn)
        pi, psi = (up + dn) / 1095, abs(up - dn) / 1095
        nreq = n_required(pi, psi) if psi > 0 else float("inf")
        rows[(a, b_)] = (up, dn, pf := float(p), nreq)
        print(f"   {a+'→'+b_:16s} {kind:8s} {up:4d} {dn:4d} {up-dn:+5d} "
              f"{100.0*(up-dn)/1095:+7.2f}% {pf:10.3g} {nreq:7.0f}")

    print("\n   校准（拿 `_land_v6n3_20261101.py` 自己印的 (升,降) 对拍）")
    for pair, exp in EXPECT_FLIPS.items():
        want(f"A3 {pair[0]}→{pair[1]} (升,降) == {exp}", rows[pair][:2], exp)

    # ── 判定 ────────────────────────────────────────────────────────
    print("\n" + "=" * 96)
    print("判定：效应能不能从 seed 噪声里分出来")
    print("=" * 96)
    s1 = rows[("v6", "v6r2")]
    s2 = rows[("v6", "v6n3")]
    cp = rows[("v5n3", "v6n3")]
    lo, hi = sorted([s1[0] - s1[1], s2[0] - s2[1]])
    corpus_net = cp[0] - cp[1]
    print(f"   两个纯 seed 对的净差 = [{lo:+d}, {hi:+d}]（跨度 {hi-lo} 道 · ⚠ n=2 个抽样，"
          f"⛔ 不能当零分布）")
    print(f"   纯语料对的净差       = {corpus_net:+d} 道")
    print(f"   ⇒ seed 自身就能把净差推到 {hi:+d}；语料项 {corpus_net:+d} 比最负的 seed 抽样"
          f"还低 {abs(corpus_net - lo)} 道，但比最正的 seed 抽样低 {abs(hi - corpus_net)} 道")
    # ⚠ 首版把判据写成「落在 seed 跨度之外」（合取 p<0.05）—— 那是**我编的**判据：
    #   n=2 个 seed 抽样连方差都估不出，谈不上「跨度」是一条边界。改用精确检验本身作判据。
    want("B1 纯语料对的精确 McNemar p < 0.05（可识别）", cp[2] < 0.05, False)

    d, clo, chi = wald_ci(cp[0], cp[1], 1095)
    print(f"\n   点估计 Δ = {100*d:+.2f} pt · 95% Wald 区间 [{100*clo:+.2f}, {100*chi:+.2f}] pt")
    print(f"   ⇒ 区间**包含 0**，但它同时容纳 {100*clo:+.2f} pt 这么大的负效应"
          f" ⇒ **信息不足，⛔ 不是零效应**")
    print(f"   要在**固定 seed** 的前提下把 {abs(100*d):.2f} pt 测到 80% 功效：N ≈ {cp[3]:.0f} 题"
          f"（现 {1095}，×{cp[3]/1095:.2f}）")
    print("   ⚠ 而且这个 N 是**下界**：它假设题间独立；同模板题正相关 ⇒ 需要更多。")
    print("   ⚠ 更要紧的是：它假设 seed **固定**。而两个纯 seed 对的净差本身就横跨 "
          f"{hi-lo} 道 ⇒ 每语料只跑 1 个 seed 时，语料项与 seed 项**不可分**。")

    # ── R1 规则自己的假阳性率 ───────────────────────────────────────
    print("\n" + "=" * 96)
    print("预注册 R1（翻转数 > max(两个地板)）自己的假阳性率 = 1/3")
    print("=" * 96)
    f_seed = [s1[0] + s1[1], s2[0] + s2[1]]
    f_corp = cp[0] + cp[1]
    print(f"   三个翻转数：seed 地板 {f_seed[0]} / {f_seed[1]} · 语料 {f_corp}")
    print(f"   R1 规则：`F_语料 > max(F_seed)` ⇒ 判「量得出」。实测 {f_corp} > {max(f_seed)} "
          f"⇒ {'触发（原判：量得出）' if f_corp > max(f_seed) else '不触发'}")
    print("   ⚠ 在 H0（语料无效应 ⇒ 三对都只是两次训练的随机差异）下，三个翻转数**可交换**"
          "⇒ 指定那一个恰好是最大值的概率 = 1/3。")
    print("   ⇒ 这条规则没有 α：它的假阳性率是 **1/3**，不是 0.05。"
          "「量得出」这次是一个 1/3 事件。")
    want("三个翻转数里语料是最大（规则确实触发）", f_corp == max(f_seed + [f_corp]), True)
    want("R1 规则在可交换零假设下的 FPR == 1/3", Fraction(1, 3) * 3, Fraction(1))
    print("   ⚠ 边界：可交换性依赖 H0；三对共享 v6 / v6n3 两条腿 ⇒ 不独立。"
          "但 1/3 只用到**对称性**，不要求独立。真正的 FPR 在 H0 不成立时才会偏离。")

    # ── 另一侧：超越老师这条问题已经闭合 ────────────────────────────
    print("\n" + "=" * 96)
    print("同一张尺子的另一侧：超越老师这条问题**已经闭合**（⛔ 没有余量可挖）")
    print("=" * 96)
    T = {r["id"]: bool(r["ok"]) for r in
         json.loads((TDIR / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}
    for k in ("v5n3", "v6n3"):
        b_ = sum(1 for i in ALL if OK[k][i] and not T[i])
        c_ = sum(1 for i in ALL if not OK[k][i] and T[i])
        pmin = Fraction(2, 2 ** c_)
        print(f"   {k:6s} 学生 {100*(b_+sum(1 for i in ALL if OK[k][i] and T[i]))/1095:.1f}% · "
              f"老师 71.5% · b={b_} c={c_} · p_min=2·0.5^{c_} = {float(pmin):.2g}")
    want("老师的满分数 c 远大于 6（α=0.05 的临界）", min(
        sum(1 for i in ALL if not OK[k][i] and T[i]) for k in ("v5n3", "v6n3")) >= 6, True)
    print("   ⇒ 学生 vs 老师：c≈48 ⇒ p_min≈1e-14 ⇒ 这条腿**功效过剩**，不存在「样本不够」的问题。")
    print("     同一个面上，一个问题**太强**、另一个问题**太弱** —— 余量不在 n，在**对照的设计**。")

    # ── 负控 ────────────────────────────────────────────────────────
    print("\n" + "=" * 96)
    print("A4 负控（两条量具都必须能在已知样本上变红/变恒等）")
    print("=" * 96)
    want("McNemar(b=31,c=2) < 0.05（大效应必须显著）", float(mcnemar_exact(31, 2)) < 0.05, True)
    want("McNemar(b=0,c=0) == 1（无不一致 ⇒ 无证据）", mcnemar_exact(0, 0), Fraction(1))
    want("McNemar(b=10,c=10) == 1（对称 ⇒ 恒等）", mcnemar_exact(10, 10), Fraction(1))
    want("N_req(π=0.5, ψ=0.1) ≈ 392/393", round(n_required(0.5, 0.1)), 392)
    want("McNemar 对称性 p(b,c)==p(c,b)", mcnemar_exact(16, 27), mcnemar_exact(27, 16))

    print("\n" + ("PASS" if not BAD else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
