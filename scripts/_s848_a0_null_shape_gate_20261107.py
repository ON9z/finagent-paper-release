# -*- coding: utf-8 -*-
"""S848 —— **A0 闸**：零模型的「形状」校准（零 GPU · 预注册 §6.10(c)）

## 它回答什么
A3 的主判据拿 `momentum_baseline(n, gap, rho=0.9)` 当扩散基线。这个基线**依赖一个假设**：
步方向的动量是 **β1 = 0.9 的 AR(1)**。若真实的 ρ 比 0.9 大，基线会被算低，
而真实数据里的 cos 会「看起来比基线高」⇒ **把纯扩散读成有定向**。
⇒ A0 问：**实测的 cos-vs-gap 衰减形状，支不支持 ρ=0.9？**

## 为什么不用「比值 r = cos(61)/cos(41)」（⚠ 2026-11-07 22:5x 自发改正）
预注册 §6.10(c) 原写 `r := cos(61)/cos(41)` 并给阈值（0.90 ⇒ 0.122 / 0.95 ⇒ 0.358）。
⚠ **那是错的**：`cos(41)` 的抽样 sd ≈ 0.02，而它的零期望只有 **0.0046**
⇒ 分母 **|mean|/sd = 0.23**，比值分布**在 0 附近爆炸**（Cauchy 型、无均值、方差无穷）。
任何「r > 0.35」的阈值在纯零模型下都会以一个**不随样本量下降**的频率误开火。
⛔ 这和我在 §6.10(c) 批评红队的「排序那半条几乎由噪声决定」是**同一个病**，我犯了第二次。

⇒ 改用**两个线性统计量**（比值只作为并列展示，⛔ 不进判据）：

    T1 = cos(min_lag 41) − b41        b41 = momentum_baseline(20, 40, rho=0.9)
    T2 = cos(min_lag 41) − cos(min_lag 61)

- `T1` 是**信号探测**：零模型下 E[T1]=0。（⚠ 它对「ρ 错」与「有定向」**同时**敏感。）
- `T2` 是**形状判别**：
    · 纯扩散 ρ=0.90 ⇒ E[T2] = b41 − b61 = **+0.00406**
    · 纯扩散 ρ=0.95 ⇒ E[T2] = **+0.04405**   （慢衰减 ⇒ 远窗被抬高得少 ⇒ 差变大）
    · 有定向       ⇒ 两窗都 →1      ⇒ E[T2] ≈ **0**
  ⇒ 两个方向**相反**，这正是它能分开二者的原因。

## 判据（**四值** · 写在见到任何 P843 数据之前）
    branch 1    |z1| < 2                    ⇒ 零模型与数据自洽 ⇒ A3 基线可信，照常判。
    branch 2a   z1 > 2 且 T2 > cut          ⇒ 形状 = **慢衰减（ρ 错）** ⇒ A3 判决**必须标条件性**，
                                              且**先查 β1**（⛔ 不许据此宣布 A2）。
    branch 2b   z1 > 2 且 T2 ≤ cut          ⇒ 形状 = **不随 gap 衰减** ⇒ 与定向相容。
                                              ⚠ A0 **不是** A2 的判据 ⇒ 只记下，A3 仍照跑。
    branch 3−   z1 < −2                     ⇒ **低于**零基线 ⇒ 同样是零模型不符（向下的方向）
                                              ⇒ A3 标条件性。⛔ 不许因为「负的很安全」就并入 branch 1。
    branch nd   增量为零 / sd 缺失 / 块集合不一致 ⇒ **不可判**（⛔ 不是 branch 1）。
    cut = 0.5 × (b41(0.95) − b61(0.95))

## 量具同源（准则 32）
`cos_between` / `block_terms` / `momentum_baseline` / `select_triples` / `sd_floor`
**全部 import 自 `_s843`**，⛔ 本文件不重写任何估计量 —— 否则 A0 与 A3 的数是两把不同的尺子。

用法：
    python scripts/_s848_a0_null_shape_gate_20261107.py --selftest
    python scripts/_s848_a0_null_shape_gate_20261107.py --synth            # 已知答案的对照
    python scripts/_s848_a0_null_shape_gate_20261107.py --real --traj logs/tmp/_mc4/_traj_C
"""
import argparse
import importlib.util
import json
import math
import pathlib
import sys

import torch

# ⚠ 控制台是 GBK 时，`chk()` 打印的 ✓/✗ 会让 print 抛 UnicodeEncodeError
#   ⇒ 自证在**第一条断言**上就崩，rc=1 —— 而「rc=1」与「某条检查没过」在只读返回码的调用方眼里**同形**
#   （实测 2026-11-07 23:1x：PYTHONIOENCODING=gbk 下 `--selftest` 一条检查都没跑）。⛔ 靠「记得加 -X utf8」不算修。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # 老 Python / 被重定向成非 TextIOWrapper 时静默放行（不影响判定）
    pass

REPO = pathlib.Path(__file__).resolve().parents[1]
N_WIN = 20                 # 与 §6.10 的窗口一致（四元组 n = m − a）
GAP_LO, GAP_HI = 40, 60    # min_lag 41 / 61
RHO0 = 0.9                 # 唯一的先验：bnb PagedAdamW8bit 的 betas[0] 默认值（已读，见 §6.10(b)）
RHO_HI = 0.95              # 「形状判别」的对照假设（cut 由它定义）
Z_SIG = 2.0                # 信号探测阈值（**时间序**上先于 T2）
ABS_TRIG = 0.10            # ⭐ 与 z 检验**并集**的绝对触发线（红队独立提出，见 §6.11(g)）
                           #    理由：sd 实测跨 0.018–0.032（1.8×）⇒ 纯 z 检验的阈值会随它移动；
                           #    绝对线对 sd 免疫。二者盲区**互补** ⇒ 取并集 = **单向收紧**。


def _load_s843():
    p = REPO / "scripts/_s843_trajectory_diffusion_20261107.py"
    spec = importlib.util.spec_from_file_location("_s843", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S843 = _load_s843()


# ───────────────────────── 统计量 ─────────────────────────
def aligned_terms(ua: dict, ub: dict):
    """每块 `(k, ⟨a,b⟩, ‖a‖², ‖b‖²)`，**按同一份排序**返回。
    ⚠ 两个统计量（T1/T2）必须能**逐块配对**重抽 ⇒ 需要一个可核对的 key 列
      （`_s843.block_terms` 只回三元组，排序相同但**无法断言**对齐）。"""
    keys = sorted(set(ua) & set(ub))
    out = []
    for k in keys:
        a, b = ua[k], ub[k]
        d = float((a * b).sum())
        n1 = float((a * a).sum())
        n2 = float((b * b).sum())
        out.append((k, d, n1, n2))
    return out


def cos_from_terms(t):
    d = sum(x[1] for x in t)
    n1 = sum(x[2] for x in t)
    n2 = sum(x[3] for x in t)
    if n1 <= 0 or n2 <= 0:
        return None
    return d / math.sqrt(n1 * n2)


def joint_boot(ta, tb, reps=400, seed=17):
    """**同一批 block 索引**同时作用在两对上 ⇒ cos1−cos2 的重抽 sd。

    ⚠ 两对的 `u₂` 是**同一个**（共享末端窗口）⇒ 两个 cos 强相关，
      拿 `√(sd1²+sd2²)` 当差的 sd 会**高报**（它们不是独立的）。
      ⇒ 必须**联合**重抽：同一次抽样里同时算两个 cos，再相减。
    ⚠ 与 `_s843.boot_sd` 一样，它只抓**块间**异质，⛔ 不抓块内低维（那是 `sd_pr` 的事）。
    """
    n = len(ta)
    if n < 8 or n != len(tb):
        return None
    A = torch.tensor([[x[1], x[2], x[3]] for x in ta], dtype=torch.float64)
    B = torch.tensor([[x[1], x[2], x[3]] for x in tb], dtype=torch.float64)
    g = torch.Generator().manual_seed(seed)
    idx = torch.randint(0, n, (reps, n), generator=g)
    sa, sb = A[idx].sum(1), B[idx].sum(1)
    ca = sa[:, 0] / (sa[:, 1] * sa[:, 2]).sqrt()
    cb = sb[:, 0] / (sb[:, 1] * sb[:, 2]).sqrt()
    return {"sd_T2": float((ca - cb).std(unbiased=True)),
            "sd_c1": float(ca.std(unbiased=True)),
            "sd_c2": float(cb.std(unbiased=True))}


def b_at(gap, rho=RHO0, n=N_WIN):
    return S843.momentum_baseline(n, gap, rho)


def cut_value():
    """`cut = 0.5 × (b41(ρ_hi) − b61(ρ_hi))` —— 由**对照假设**定义，⛔ 不看数据。"""
    return 0.5 * (b_at(GAP_LO, RHO_HI) - b_at(GAP_HI, RHO_HI))


# ───────────────────────── 判决（四值，**总函数**） ─────────────────────────
def a0_verdict(cos1, cos2, sd1, T2, z1, cut, abs_trig=ABS_TRIG):
    """⛔ 每个输入都必须落到一个分支上 —— 判决表不许是偏函数（准则：verdict 必须 total）。

    ⚠ 触发条件是**并集**：`z1 > 2` **或** `cos1 > 0.10`。两支各有对方没有的覆盖：
      · 纯 z 检验：sd 被高报时（实测跨 1.8×）阈值跟着漂 ⇒ 会漏。
      · 纯绝对线：**漏掉 ρ=0.95**（cos=0.0687 < 0.10，而它已是零基线的 14.9×）⇒ 也会漏。
    并集只会**更难**判「自洽」⇒ 单向收紧，⛔ 不放松任何既有判据。
    """
    if cos1 is None or cos2 is None:
        return "nd", "不可判：增量为零/缺失（⛔ 这**不是**「零模型自洽」）"
    if sd1 is None or sd1 <= 0:
        return "nd", "不可判：sd 缺失/为 0（块数不足或能量为 0）"
    sig = (z1 is not None and z1 > Z_SIG) or (cos1 > abs_trig)
    if sig:
        if T2 > cut:
            return "2a", ("形状 = 慢衰减（ρ 可能 > %.2f）⇒ A3 判决标**条件性**；先查 β1"
                          % RHO0)
        return "2b", "形状 = 不随 gap 衰减 ⇒ 与定向相容（⚠ A0 不是 A2 判据，只记下）"
    if z1 is not None and z1 < -Z_SIG:
        return "3-", "**低于**零基线 ⇒ 零模型不符（向下）⇒ A3 判决标**条件性**"
    return "1", "零模型与数据自洽 ⇒ A3 基线可信，照常判"


# ───────────────────────── 一个 (Q_lo, Q_hi) 对 ─────────────────────────
def a0_stats(snaps, a_lo, m_lo, a_hi, m_hi, w, b, n, gap_lo, gap_hi, cut):
    """cos1 与 cos2 **共享** `u₂ = A(b) − A(w)`。"""
    def u(lo, hi):
        return {k: snaps[hi][k].double() - snaps[lo][k].double() for k in snaps[lo]}
    u2 = u(w, b)
    u1a, u1b = u(a_lo, m_lo), u(a_hi, m_hi)
    ta, tb = aligned_terms(u1a, u2), aligned_terms(u1b, u2)
    if [x[0] for x in ta] != [x[0] for x in tb]:
        raise SystemExit("⛔ 两对的块 key 未对齐 ⇒ 联合重抽无效，abort")
    cos1, cos2 = cos_from_terms(ta), cos_from_terms(tb)
    rec = {"quad_lo": [a_lo, m_lo, w, b], "quad_hi": [a_hi, m_hi, w, b],
           "n": n, "gap_lo": gap_lo, "gap_hi": gap_hi,
           "b41": b_at(gap_lo), "b61": b_at(gap_hi),
           "cos1": cos1, "cos2": cos2}
    if cos1 is None or cos2 is None:
        rec.update(T1=None, T2=None, z1=None, sd1=None, branch="nd", verdict="不可判")
        return rec
    u1ref = u1a
    N = sum(v.numel() for v in u1ref.values())
    s1 = S843.sd_floor(u1a, u2, N)
    jb = joint_boot(ta, tb) or {}
    T1 = cos1 - rec["b41"]
    T2 = cos1 - cos2
    z1 = T1 / s1["sd"] if s1["sd"] else None
    br, txt = a0_verdict(cos1, cos2, s1["sd"], T2, z1 if z1 is not None else 0.0, cut)
    rec.update(T1=T1, T2=T2, z1=z1, sd1=s1["sd"], sd_iid=s1["sd_iid"],
               sd_boot=s1["sd_boot"], sd_pr=s1["sd_pr"], neff=s1["neff"],
               **jb, branch=br, verdict=txt,
               ratio=(cos1 / cos2 if cos2 not in (None, 0.0) else None),
               ratio_null=(rec["b41"] / rec["b61"]))
    return rec


def find_pairs(steps):
    """从 `_s843.select_triples` 里挑出 **(gap=40, gap=60) 共用同一个 u₂、同一个 n** 的对。"""
    tri = S843.select_triples(steps, GAP_LO)
    by = {}
    for a, m, w, b, n, gap in tri:
        if n != N_WIN:
            continue
        by.setdefault((w, b, n), {})[gap] = (a, m)
    out = []
    for (w, b, n), d in sorted(by.items()):
        if GAP_LO in d and GAP_HI in d:
            out.append((d[GAP_LO][0], d[GAP_LO][1], d[GAP_HI][0], d[GAP_HI][1], w, b, n))
    return out


def print_rec(rec, cut):
    print("  四元组 lo = %s   hi = %s   (n=%d, gap %d/%d)"
          % (rec["quad_lo"], rec["quad_hi"], rec["n"], rec["gap_lo"], rec["gap_hi"]))
    print("    零基线 b41=%.6f  b61=%.6f   比值 null=%.4f"
          % (rec["b41"], rec["b61"], rec["ratio_null"]))
    if rec["cos1"] is None:
        print("    cos1/cos2 = None ⇒ %s" % rec["verdict"])
        return
    print("    cos(41)=%+.5f   cos(61)=%+.5f   实测比值=%.4f"
          % (rec["cos1"], rec["cos2"], rec["ratio"] if rec.get("ratio") is not None else float("nan")))
    print("    T1=%+.5f  sd=%.2e (1/√N %.2e / boot %s / PR %.2e N_eff %.0f) ⇒ z1=%+.2f"
          % (rec["T1"], rec["sd1"], rec["sd_iid"],
             ("%.2e" % rec["sd_boot"]) if rec.get("sd_boot") is not None else "不可判",
             rec["sd_pr"], rec["neff"], rec["z1"]))
    if rec.get("sd_T2") is not None:
        print("    T2=%+.5f  联合重抽 sd=%.2e ⇒ **%.2f sd**  (cut=%.4f)"
              % (rec["T2"], rec["sd_T2"], rec["T2"] / rec["sd_T2"], cut))
    else:
        print("    T2=%+.5f  (联合重抽 sd 不可得)" % rec["T2"])
    print("    ⇒ 分支 **%s**：%s" % (rec["branch"], rec["verdict"]))


# ───────────────────────── 自检（外部不变量） ─────────────────────────
def selftest():
    bad = 0

    def chk(ok, msg):
        nonlocal bad
        print(("  ✓ " if ok else "  ✗ ") + msg)
        if not ok:
            bad += 1

    print("=== 自检 ①：基线必须复现已接受的值（_s845 表 / §6.10(d)）===")
    chk(abs(b_at(40) - 0.004626) < 5e-6, "b41(ρ=0.9) = %.6f （对照 0.00463）" % b_at(40))
    chk(abs(b_at(60) - 0.000562) < 5e-6, "b61(ρ=0.9) = %.6f （对照 0.00056）" % b_at(60))

    print("\n=== 自检 ②：形状判别的两个方向必须相反（这是 A0 存在的全部理由）===")
    d0 = b_at(GAP_LO, RHO0) - b_at(GAP_HI, RHO0)
    d5 = b_at(GAP_LO, RHO_HI) - b_at(GAP_HI, RHO_HI)
    chk(d5 > 5 * d0, "ρ=0.95 的 Δ=%.5f 必须远大于 ρ=0.90 的 Δ=%.5f" % (d5, d0))
    print("     ρ     b41        b61        Δ=b41−b61")
    for rho in (0.85, 0.88, 0.90, 0.91, 0.92, 0.95, 0.99):
        print("     %.2f  %.6f   %.6f   %.6f" % (rho, b_at(GAP_LO, rho), b_at(GAP_HI, rho),
                                                 b_at(GAP_LO, rho) - b_at(GAP_HI, rho)))
    cut = cut_value()
    print("     cut = 0.5×Δ(0.95) = %.4f" % cut)

    print("\n=== 自检 ③：判决函数必须是**总函数**（每个输入都落到一个分支）===")
    for args, want in (
            ((None, 0.0, 0.02, 0.0, 0.0, cut), "nd"),
            ((0.01, 0.005, 0.02, 0.005, 0.3, cut), "1"),
            ((0.50, 0.20, 0.02, 0.30, 24.0, cut), "2a"),
            ((0.50, 0.49, 0.02, 0.01, 24.0, cut), "2b"),
            ((-0.05, -0.01, 0.02, -0.04, -2.5, cut), "3-"),
            # ⭐ 并集中的**绝对线**那一支：z 只有 0.6（⛔ 不过 2），但 cos1=0.12 > 0.10 仍必须触发
            ((0.12, 0.118, 0.02, 0.002, 0.6, cut), "2b")):
        got = a0_verdict(*args)[0]
        chk(got == want, "输入 ⇒ 分支 %s（应 %s）" % (got, want))

    print("\n=== 自检 ④：**已知坏样本**必须让它变红（准则 10）===")
    traj = S843.synth_ar1([160, 180, 200, 240, 260], rho=0.9, nblocks=196, seed=5)
    rec = a0_stats(traj, 180, 200, 160, 180, 240, 260, N_WIN, GAP_LO, GAP_HI, cut)
    print("   [纯 AR(1) ρ=0.90 合成]  cos1=%+.5f cos2=%+.5f z1=%+.2f T2=%+.5f ⇒ 分支 %s"
          % (rec["cos1"], rec["cos2"], rec["z1"], rec["T2"], rec["branch"]))
    chk(rec["branch"] in ("1", "3-"), "ρ=0.90 ⇒ 不许判成 2a/2b（得 %s）" % rec["branch"])
    traj5 = S843.synth_ar1([160, 180, 200, 240, 260], rho=0.95, nblocks=196, seed=5)
    rec5 = a0_stats(traj5, 180, 200, 160, 180, 240, 260, N_WIN, GAP_LO, GAP_HI, cut)
    print("   [纯 AR(1) ρ=0.95 合成]  cos1=%+.5f cos2=%+.5f z1=%+.2f T2=%+.5f ⇒ 分支 %s"
          % (rec5["cos1"], rec5["cos2"], rec5["z1"], rec5["T2"], rec5["branch"]))
    chk(rec5["branch"] == "2a", "ρ=0.95 ⇒ **必须**落到 2a（得 %s）" % rec5["branch"])

    print("\n=== 自检 ⑤：「没跑」不等于「通过」（冻结臂必须报不可判）===")
    fr = S843.synth_traj("frozen", [160, 180, 200, 240, 260], nblocks=32)
    recf = a0_stats(fr, 180, 200, 160, 180, 240, 260, N_WIN, GAP_LO, GAP_HI, cut)
    chk(recf["branch"] == "nd", "冻结（增量为 0）⇒ 分支 %s（必须 nd）" % recf["branch"])

    print("\n%s（%d 项失败）" % ("✅ 自检全绿" if bad == 0 else "⛔ 自检红灯", bad))
    return 0 if bad == 0 else 1


# ───────────────────────── 合成对照：**先量这个闸的力** ─────────────────────────
def synth(reps=8):
    cut = cut_value()
    print("=== A0 的实测力：已知答案的合成轨迹 × %d seeds（零 GPU）===" % reps)
    print("cut = %.4f · Z=%.1f · 窗口 n=%d · gap %d/%d\n" % (cut, Z_SIG, N_WIN, GAP_LO, GAP_HI))
    print("%-24s %8s %8s %8s %8s   %s" % ("样本", "cos1", "cos2", "z1", "T2", "分支分布"))
    kinds = [("ar1 ρ=0.90", "ar1", 0.90), ("ar1 ρ=0.92", "ar1", 0.92),
             ("ar1 ρ=0.95", "ar1", 0.95), ("dir（定向）", "dir", None),
             ("diff（iid 扩散）", "diff", None), ("frozen（冻结）", "frozen", None)]
    rows = []
    for name, kind, rho in kinds:
        cs, zs, t2s, brs = [], [], [], []
        for s in range(reps):
            steps = [160, 180, 200, 240, 260]
            if kind == "ar1":
                traj = S843.synth_ar1(steps, rho=rho, nblocks=196, seed=100 + s)
            else:
                traj = S843.synth_traj(kind, steps, nblocks=196, seed=100 + s)
            rec = a0_stats(traj, 180, 200, 160, 180, 240, 260, N_WIN, GAP_LO, GAP_HI, cut)
            brs.append(rec["branch"])
            if rec["cos1"] is not None:
                cs.append(rec["cos1"]); zs.append(rec["z1"]); t2s.append(rec["T2"])
        from collections import Counter
        cnt = Counter(brs)
        agg = " ".join("%s×%d" % (k, v) for k, v in sorted(cnt.items()))
        print("%-24s %8s %8s %8s %8s   %s"
              % (name,
                 ("%+.5f" % (sum(cs) / len(cs))) if cs else "-",
                 "", ("%+.2f" % (sum(zs) / len(zs))) if zs else "-",
                 ("%+.5f" % (sum(t2s) / len(t2s))) if t2s else "-", agg))
    return 0


# ───────────────────────── 真实数据 ─────────────────────────
def real(traj_dir):
    s840 = S843._load840()
    traj = pathlib.Path(traj_dir)
    if not traj.is_absolute():
        traj = REPO / traj
    steps = sorted(int(p.name.split("_")[1]) for p in traj.glob("step_*") if p.is_dir())
    print("轨迹 checkpoint =", steps)
    need = max(steps) - 100 if steps else 0
    if len(steps) < 5:
        print("⛔ 少于 5 份快照 ⇒ A0 **不可判**（需要 a/m/w/b 四个锚点，且 gap 40 与 60 各一个）。")
        print("   现有 %d 份。⛔ 这不是「零模型自洽」，是「还没跑」。rc=3" % len(steps))
        return 3
    snaps = {}
    for s in steps:
        d = traj / ("step_%d" % s)
        st = json.loads((d / "STATE.json").read_text(encoding="utf-8"))
        if int(st["opt_step"]) != s:
            print("⛔ step_%d 的 STATE.json 说 opt_step=%d ⇒ 存档错位，A0 不可判。rc=4"
                  % (s, int(st["opt_step"])))
            return 4
        _, P = s840.load(d)
        snaps[s] = {k: v["A"] for k, v in P.items() if v.get("A") is not None}
        del P
        if not snaps[s]:
            print("⛔ step_%d 载入 0 块 ⇒ 故障，⛔ 不是「臂冻结」。rc=6" % s)
            return 6
        print("  已载入 step_%d（%d 块）" % (s, len(snaps[s])))

    cut = cut_value()
    pairs = find_pairs(steps)
    print("\n可用 (gap40, gap60) 共用末端窗的对：%d 个" % len(pairs))
    if not pairs:
        print("⛔ 没有共用 u₂ 的 (40,60) 对 ⇒ A0 **不可判**。rc=3")
        return 3
    print("\n=== A0 判决（cut=%.4f）===" % cut)
    branches = []
    out = []
    for a_lo, m_lo, a_hi, m_hi, w, b, n in pairs:
        rec = a0_stats(snaps, a_lo, m_lo, a_hi, m_hi, w, b, n, GAP_LO, GAP_HI, cut)
        print_rec(rec, cut)
        branches.append(rec["branch"])
        out.append(rec)
    print("\n=== 汇总 ===")
    uniq = sorted(set(branches))
    if len(uniq) == 1:
        print("  所有对一致 ⇒ 分支 **%s**" % uniq[0])
    else:
        print("  ⚠ 各对**不一致**：%s ⇒ A0 判为**不可判**（⛔ 不许挑对己方有利的那一个）"
              % {k: branches.count(k) for k in uniq})
    p = REPO / "logs/tmp/_mc4/_s848_a0_gate.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  → %s" % p)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--synth", action="store_true")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--traj", default="logs/tmp/_mc4/_traj_C")
    ap.add_argument("--reps", type=int, default=8)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.synth:
        return synth(a.reps)
    if a.real:
        return real(a.traj)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
