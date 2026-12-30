# -*- coding: utf-8 -*-
"""量 `PR_u`（增量的**参与比**）—— **按 `d_in` 分两类**报分布。零 GPU，只读 safetensors。

## 它为什么必须现在量

`_s843` 的 A3 主判据拿 `cos` 打 z 值，而 z 的分母（抽样 sd）取决于**增量的有效维数**：

    N_eff = Σ_b PR_b ,   sd ≈ 1/√N_eff

文件头里那个 `1/√N`（N = 18,120,704）是**满秩各向同性**的假想值 ⇒ ⛔ 拿它报 z 会把「1.5 sd」说成「200 sd」。

⚠⚠ **2026-11-07 23:0x 订正（原句是错的，逐字保留在下方）**：原句写
「真实增量住在低维子空间，实测可差 75–170 倍」—— **后半句是估计量的地板，不是数据的性质**：
每块是 `(r=16, d_in)` ⇒ 单块参与比 `PR_b ≤ 16` ⇒ `N_eff = Σ PR_b ≤ 196×16 = 3136`
⇒ `sd_pr ≥ 1/√3136 = 0.01786`，**与数据无关**；而 `sd_iid = 1/√N = 2.35e-4`
⇒ 比值 **≥ 76 恒成立**：纯白增量也给同一个数。⇒ 「低维子空间」这一步**没有任何测量支持**。
实测（`_s851`，200 条已知答案的 AR(1) ρ=0.9 轨迹）：`sd(z1)` 用 max 尺子 = **0.116**，
同一份 `T1` 换 `sd_iid` = **1.045**；比值正好等于 **`√(16·d_in/PR_b)`**（合成件差 <0.2%）。
⇒ ⭐ 本脚本真正该报的是**这个比值本身**（见下面的分组表），⛔ 不是「发现低维」。
详见预注册 §6.11(h)(i)。

⚠ 本脚本**只报分布，不改任何判据**（判据在冻结的预注册里；这里给的是它的输入参数）。

## 为什么按 `d_in` 分两类

每个 LoRA 块是 `(r=16, d_in)`：`d_in = 3584`（q/k/v/o/gate/up）与 `d_in = 18944`（down_proj，28 块）。
**两类块每块**最多只能有 `min(16, d_in)` 个奇异值，但**能量的分布**未必一样 ——
若 `down_proj` 的增量接近秩 1 而其余接近满秩，池化的 `N_eff` 会被 28 块**单独**决定。
⇒ ⛔ 只报一个池化 PR 会把这件事盖住（[[work-style-two-denominators-both-correct]] 同族）。

## 自证（⛔ 少一条不许读真实数据）

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s849_pr_u_by_din_20261107.py --selftest
    $P -X utf8 scripts/_s849_pr_u_by_din_20261107.py --traj logs/tmp/_mc4/_traj_C

自证用例给的**是已知答案**，且第 ④ 条必须**变红**（同一份快照 ⇒ 增量为 0 ⇒ 报「不可判」，
⛔ 不是报 `PR=0` 然后继续算 `N_eff=0` ⇒ `sd=inf`）。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import pathlib
import statistics as S
import sys

import torch

REPO = pathlib.Path(__file__).resolve().parents[1]


def _load840():
    p = REPO / "scripts/_s840_adapter_pairwise_20261107.py"
    spec = importlib.util.spec_from_file_location("_s840_pr", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── 估计量 ─────────────────────────
def pr_block(u: torch.Tensor) -> float:
    """单块参与比 `(Σσ²)² / Σσ⁴`。秩 1 ⇒ 1；满秩各向同性 ⇒ min(shape)。"""
    a = u if u.dim() == 2 else u.reshape(u.shape[0], -1)
    sv = torch.linalg.svdvals(a.double())
    s2 = float((sv * sv).sum())
    s4 = float(((sv * sv) ** 2).sum())
    if s4 <= 0:
        return 0.0
    return s2 * s2 / s4


# ⭐ 预写死的预测（2026-11-07 23:1x，**在见到任何真实 ΔW 之前**，来源 `_s851` 合成件 `d_in=64`）
#   ⇒ 第一次跑真实数据时，这一列就是**可被证伪**的那一列。
PRED_PRB = 12.66

# 真实 Qwen2.5-7B + LoRA(r=16) 的坐标数：168 块 d_in=3584 + 28 块 d_in=18944
REAL_N = 168 * 16 * 3584 + 28 * 16 * 18944      # = 18,120,704


def per_class_stats(g, pred_prb: float = PRED_PRB):
    """每个 `d_in` 类的 `sd_pr/sd_iid` **实测值** 与 预写死预测 `√(16·d_in/PR_b)`。

    ⚠ 预测用的是**常数** `PRED_PRB`，⛔ 不是本组实测的 PR_b —— 否则偏差恒为 0（判据恒真）。
    """
    out = {}
    for k in sorted(g):
        d = g[k]
        din = int(k.split("=")[1])
        nb, sp = d["n"], d["pr_sum"]
        sd_pr_c = 1.0 / math.sqrt(sp)                 # 本类的 1/√(Σ PR_b)
        sd_iid_c = 1.0 / math.sqrt(nb * 16 * din)     # 本类满秩假想 1/√(n_b·r·d_in)
        out[k] = {"n_blocks": nb, "d_in": din, "mean_pr": sp / nb, "sum_pr": sp,
                  "sd_pr": sd_pr_c, "sd_iid": sd_iid_c,
                  "ratio": sd_pr_c / sd_iid_c,
                  "pred_ratio": math.sqrt(16.0 * din / pred_prb)}
    return out


def group_stats(items, keyfn):
    """`items` = [(key, PR, 能量, 形状)] ⇒ 按 key 分组报分布。⛔ 不按块平均后再平均。"""
    out = {}
    for k, pr, e, shp in items:
        d = out.setdefault(k, {"n": 0, "prs": [], "e": 0.0, "shapes": set()})
        d["n"] += 1
        d["prs"].append(pr)
        d["e"] += e
        d["shapes"].add(shp)
    for k, d in out.items():
        prs = sorted(d["prs"])
        d["pr_median"] = prs[len(prs) // 2]
        d["pr_min"] = prs[0]
        d["pr_max"] = prs[-1]
        d["pr_sum"] = sum(prs)
        d["shapes"] = sorted(d["shapes"])
    return out


# ───────────────────────── 自证 ─────────────────────────
def selftest() -> int:
    torch.manual_seed(0)
    bad = []
    print("=== 自证（每条都打印实测值，⛔ 不写「已核」）===")

    # ① 秩 1 ⇒ PR = 1（精确）
    a = torch.randn(1, 512) * 3.0
    b = torch.randn(16, 1)
    u1 = b @ a
    pr = pr_block(u1)
    print("  ① 秩 1：PR = %.12f（期望 1）" % pr)
    if abs(pr - 1.0) > 1e-9:
        bad.append("① 秩 1 的 PR 不是 1")

    # ② 平谱秩 k ⇒ PR = k **精确**（⚠ 用正交构造；⛔ 不用 `randn @ randn` ——
    #    那是**高斯乘积**，谱本身有展宽，PR 会**低于** k。我第一次就是这么写错的，
    #    而「PR < k」是数学上**恒真**的（PR ≤ 秩，等号 iff 谱全等）⇒ 拿它当期望等于把一个恒真式当断言。
    for k in (2, 4, 8):
        U = torch.linalg.qr(torch.randn(16, k))[0]          # (16,k) 正交列
        V = torch.linalg.qr(torch.randn(512, k))[0].t()     # (k,512) 正交行
        u = U @ V * 3.7                                     # 平谱：k 个等奇异值
        pr = pr_block(u)
        print("  ② 平谱秩 %d：PR = %.12f（期望 %d）" % (k, pr, k))
        if abs(pr - k) > 1e-6:
            bad.append("② 平谱秩 %d 的 PR = %.9f 偏离" % (k, pr))

    # ②b 高斯乘积：PR 必须 **≤ 秩**（恒真，用来抓「公式反向」这类错），且 > 1
    for k in (2, 8):
        u = torch.randn(16, k) @ torch.randn(k, 512)
        pr = pr_block(u)
        print("  ②b 高斯乘积秩 %d：PR = %.4f（硬界：1 < PR ≤ %d）" % (k, pr, k))
        if not (1.0 < pr <= k + 1e-6):
            bad.append("②b 秩 %d 的 PR = %.4f 越界" % (k, pr))

    # ③ 满秩各向同性 ⇒ PR ≈ min(16, d_in)
    u = torch.randn(16, 3584)
    pr = pr_block(u)
    print("  ③ 满秩随机 (16,3584)：PR = %.4f（期望 ≈16）" % pr)
    if abs(pr - 16.0) > 0.5:
        bad.append("③ 满秩的 PR 不是 16")

    # ④ ⚠ 必须变红的那条：零增量 ⇒ 调用方必须报「不可判」
    uz = torch.zeros(16, 3584)
    prz = pr_block(uz)
    verdict = "nd" if prz <= 0 else "ok"
    print("  ④ 零增量：PR = %.6f ⇒ 判决 = %s（期望 nd）" % (prz, verdict))
    if verdict != "nd":
        bad.append("④ 零增量没被识别为『不可判』")

    # ⑤ 分组：d_in 两类必须分开（⛔ 不许全靠 shape[1] 碰运气）
    items = [("din3584", pr_block(torch.randn(16, 3584)), 1.0, (16, 3584)),
             ("din3584", pr_block(torch.randn(16, 3584)), 1.0, (16, 3584)),
             ("din18944", pr_block(torch.randn(16, 18944)), 2.0, (16, 18944))]
    g = group_stats(items, lambda x: x[0])
    print("  ⑤ 分组：%s" % {k: (v["n"], round(v["pr_sum"], 3)) for k, v in g.items()})
    if g["din3584"]["n"] != 2 or g["din18944"]["n"] != 1:
        bad.append("⑤ 分组计数错")

    # ⑥ 恒等式自证：Σσ² == ‖u‖²_F（⛔ 提取器要能用已知恒等式自证）
    u = torch.randn(16, 256)
    s2 = float((torch.linalg.svdvals(u.double()) ** 2).sum())
    fro = float((u.double() ** 2).sum())
    print("  ⑥ Σσ² = %.9f  vs  ‖u‖²_F = %.9f  相对差 %.2e" % (s2, fro, abs(s2 / fro - 1)))
    if abs(s2 / fro - 1) > 1e-10:
        bad.append("⑥ Σσ² 与 Frobenius 恒等式不符")

    # ⑦ 分组比值：**手工已知答案**（⚠ 只测 main 里那段表，⛔ 不测真实数据）
    #    2 块、d_in=3584、每块 PR=16（满秩）⇒ 比值 = √(16·3584/16) = √3584
    gg = {"d_in=3584": {"n": 2, "pr_sum": 32.0},
          "d_in=18944": {"n": 1, "pr_sum": 16.0}}
    pc = per_class_stats(gg, pred_prb=16.0)
    r1, r2 = pc["d_in=3584"]["ratio"], pc["d_in=18944"]["ratio"]
    print("  ⑦a 满秩 d=3584：比值 = %.6f（期望 √3584 = %.6f）" % (r1, math.sqrt(3584)))
    if abs(r1 - math.sqrt(3584)) > 1e-9:
        bad.append("⑦a 比值公式错")
    print("  ⑦b 两类之比 = %.6f（期望 √(18944/3584) = %.6f）"
          % (r2 / r1, math.sqrt(18944 / 3584)))
    if abs(r2 / r1 - math.sqrt(18944 / 3584)) > 1e-9:
        bad.append("⑦b d_in 没有进公式（或进错了位置）")
    sd_iid_hand = 1.0 / math.sqrt(2 * 16 * 3584)
    print("  ⑦c sd_iid(手算 1/√(2·16·3584)) = %.9e  vs  %.9e"
          % (sd_iid_hand, pc["d_in=3584"]["sd_iid"]))
    if abs(pc["d_in=3584"]["sd_iid"] / sd_iid_hand - 1) > 1e-12:
        bad.append("⑦c sd_iid 的分母不是 n_b·r·d_in")
    # ⑦d ⚠ 必须变红：把 r 从 16 误写成 1（= 丢掉秩那一步），比值必须正好差 4×
    pc_bad = per_class_stats({"d_in=3584": {"n": 1, "pr_sum": 16.0}}, pred_prb=16.0)
    ratio_if_r1 = math.sqrt(1 * 3584 / 16.0)
    print("  ⑦d 若把 r 误写成 1：比值 = %.4f，而正确 = %.4f（比值 %.4f，期望 4.0000）"
          % (ratio_if_r1, pc_bad["d_in=3584"]["ratio"], pc_bad["d_in=3584"]["ratio"] / ratio_if_r1))
    if abs(pc_bad["d_in=3584"]["ratio"] / ratio_if_r1 - 4.0) > 1e-9:
        bad.append("⑦d r=16 与 r=1 的比值不是 4× ⇒ 秩没有被正确地乘进去")

    if bad:
        print("\n⛔ 自证 **未过**：")
        for x in bad:
            print("   -", x)
        return 2
    print("\n✅ 自证 7 组全过（①②②b③④⑤⑥⑦ 共 13 条断言；⚠ ④ 是**故意喂坏样本**：必须报 nd；"
          "⑦d 是**故意写错公式**：必须正好差 4×）")
    return 0


# ───────────────────────── 真实数据 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--traj", default=str(REPO / "logs/tmp/_mc4/_traj_C"))
    ap.add_argument("--pair", nargs=2, type=int, default=None, help="两个快照的 step 号（默认最早/最晚）")
    ap.add_argument("--json", default=str(REPO / "logs/tmp/_mc4/_s849_pr_u.json"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    s840 = _load840()
    traj = pathlib.Path(a.traj)
    steps = sorted(int(p.name.split("_")[1]) for p in traj.glob("step_*") if p.is_dir())
    print("轨迹 checkpoint =", steps)
    if a.pair:
        lo, hi = a.pair
        if lo not in steps or hi not in steps:
            print("⛔ --pair 里的 step 不在轨迹里"); return 3
    else:
        if len(steps) < 2:
            print("⛔ 少于 2 份快照 ⇒ **不可判**（增量需要两个时刻）。⛔ 不写成任何结论。")
            return 3
        lo, hi = steps[0], steps[-1]
    print("配对：step_%d → step_%d（Δ = %d 步）" % (lo, hi, hi - lo))

    fps = {}
    A = {}
    for s in (lo, hi):
        d = traj / ("step_%d" % s)
        st = json.loads((d / "STATE.json").read_text(encoding="utf-8"))
        if int(st["opt_step"]) != s:
            print("⛔ step_%d 的 STATE.json 说 opt_step=%d ⇒ 存档错位，判据不可判。"
                  % (s, int(st["opt_step"])))
            return 4
        kk = st["key"]
        fps[s] = (tuple(sorted(kk["corpus_sha256"].items())), kk["seed"],
                  json.dumps(kk["config"], sort_keys=True))
        _, P = s840.load(d)
        A[s] = {k: v["A"] for k, v in P.items() if v.get("A") is not None}
        del P
        if not A[s]:
            print("⛔ step_%d 载入 **0 块** ⇒ 判据不可判（这是故障，⛔ 不是『臂冻结了』）。" % s)
            return 6
        print("  已载入 step_%d：%d 块" % (s, len(A[s])))
    if set(A[lo]) != set(A[hi]):
        print("⛔ 两份快照的块集合不同 ⇒ 不是同一套 adapter。"); return 6
    if len(set(fps.values())) != 1:
        print("⛔ 两份快照的 (语料 sha, seed, config) 不一致 ⇒ 不是同一条臂。"); return 5
    print("  ✓ 同臂指纹一致（seed=%s）" % next(iter(fps.values()))[1])

    # ⭐ 外部不变量：A 的形状必须是 (r, d_in)，且两类 d_in 的块数要与模块清单对得上
    items, zero_blocks, ncoord, over = [], 0, 0, []
    for k in sorted(A[lo]):
        a1, a2 = A[lo][k], A[hi][k]
        if a1.shape != a2.shape:
            print("⛔ 块 %s 形状不同：%s vs %s" % (k, tuple(a1.shape), tuple(a2.shape))); return 6
        u = (a2.double() - a1.double()).to(torch.float32)
        e = float((u.double() ** 2).sum())
        ncoord += u.numel()
        if e <= 0:
            zero_blocks += 1
            continue
        din = int(u.shape[1])
        pr = pr_block(u)
        # ⭐ 硬界（恒真式，抓「公式反向 / 取错矩阵」这类错）：PR ≤ 秩 ≤ min(shape)
        if pr > min(u.shape) + 1e-6:
            over.append((k, tuple(u.shape), pr))
        items.append(("d_in=%d" % din, pr, e, (int(u.shape[0]), din)))
    if over:
        print("⛔ %d 个块的 PR 超过 min(shape)（恒真式被破）⇒ 估计量有 bug，⛔ 不许出数：" % len(over))
        for k, shp, pr in over[:5]:
            print("    %s %s PR=%.4f" % (k, shp, pr))
        return 7
    print("  坐标数 N = %d · 零增量块 = %d / %d" % (ncoord, zero_blocks, len(A[lo])))
    # ⚠ 2026-11-07 23:4x 加：真实 7B 的坐标数是**可算的**（168·16·3584 + 28·16·18944）。
    #   不匹配 ⇒ 这不是那个模型（合成桩 / 只载入了部分块）⇒ 本脚本的所有读数**不得用于判决**。
    #   ⛔ 没有这条时，合成桩会打印出 9.0× 这种**看起来完全正常**的数（我第一次 dry-run 就撞上了）。
    if ncoord != REAL_N:
        print("\n⚠⚠ **这不是真实 7B adapter**：N = %d ≠ %d，块数 = %d ≠ 196。"
              % (ncoord, REAL_N, len(A[lo])))
        print("   ⇒ 下面的 PR/比值/f* **只证明通路会跑**，⛔ 不是任何事情的测量。")
    if not items:
        print("⛔ **全部块增量为 0** ⇒ 不可判（臂冻结 / 两份快照相同）。⛔ 不报 PR=0。")
        return 6

    g = group_stats(items, lambda x: x[0])
    all_pr = [x[1] for x in items]
    print("\n=== PR_u 按 d_in 分组（单块 PR ≤ r = %d）===" % items[0][3][0])
    print("| 组 | 块数 | PR 中位 | [min, max] | ΣPR | 能量占比 |")
    print("|---|---:|---:|---|---:|---:|")
    E_tot = sum(x[2] for x in items)
    for k in sorted(g):
        d = g[k]
        print("| %s | %d | %.2f | [%.2f, %.2f] | %.1f | %.1f%% |"
              % (k, d["n"], d["pr_median"], d["pr_min"], d["pr_max"], d["pr_sum"], 100 * d["e"] / E_tot))
    print("| **池化** | %d | %.2f | [%.2f, %.2f] | **%.1f** | 100%% |"
          % (len(all_pr), S.median(all_pr), min(all_pr), max(all_pr), sum(all_pr)))

    N = ncoord
    n_eff = sum(all_pr)
    sd_eff = 1.0 / math.sqrt(n_eff)
    sd_naive = 1.0 / math.sqrt(N)
    print("\n=== 它给 A3 的那个分母 ===")
    print("  N（坐标数）      = %d      ⇒ 1/√N = %.3e（⛔ 满秩假想值）" % (N, sd_naive))
    print("  N_eff = Σ PR     = %.1f   ⇒ 1/√N_eff = **%.4f**（真抽样 sd 的量级）" % (n_eff, sd_eff))
    print("  膨胀倍数         = **%.1f×**（⚠ 这是**地板的比值**，⛔ 不是「低维」的证据 —— 见文件头订正）"
          % (sd_eff / sd_naive))

    print("\n=== 按 d_in 分组：实测 `sd_pr/sd_iid` vs 预写死的预测（PR_b = %.2f）===" % PRED_PRB)
    print("| 组 | n_b | d_in | mean PR_b | 实测 Σ PR | 1/√(ΣPR) | 实测比值 | 预测比值 | 偏差 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    per_class = per_class_stats(g)
    for k in sorted(per_class):
        p = per_class[k]
        print("| %s | %d | %d | %.2f | %.1f | %.5f | **%.1f×** | %.1f× | %+.1f%% |"
              % (k, p["n_blocks"], p["d_in"], p["mean_pr"], p["sum_pr"], p["sd_pr"],
                 p["ratio"], p["pred_ratio"], 100 * (p["ratio"] / p["pred_ratio"] - 1)))
    # ⚠ 池化预测的分母是 **Σ_b PR_b = n_blocks · PRED_PRB**，⛔ 不是 PRED_PRB 本身
    #   （我第一次写成 `√(N/PRED_PRB)` ⇒ 大了 √n_blocks = 14×；⛔ 这是「量到的数」与「落盘的数」
    #    不是同一个表达式那一类错，见准则 [32]）
    pred_pool = math.sqrt(N / (PRED_PRB * len(all_pr)))
    # 与「按类求和」那条路径对一次（两条路径各自算 ⇒ 才能互相抓错）
    pred_pool_alt = math.sqrt(N / sum(p["n_blocks"] * PRED_PRB for p in per_class.values()))
    if abs(pred_pool / pred_pool_alt - 1) > 1e-12:
        print("⛔ 池化预测的两条路径不一致：%.4f vs %.4f ⇒ 出数不可读" % (pred_pool, pred_pool_alt))
        return 8
    print("| **池化** | %d | — | %.2f | %.1f | %.5f | **%.1f×** | %.1f× | %+.1f%% |"
          % (len(all_pr), S.median(all_pr), n_eff, sd_eff, sd_eff / sd_naive, pred_pool,
             100 * ((sd_eff / sd_naive) / pred_pool - 1)))
    print("  ⚠ 预测式 `√(16·d_in/PR_b)` 已在 `_s851` 的合成件上验过（d=64、PR_b=12.66 ⇒ 8.99× vs 实测 8.99×）。")
    print("  ⚠ 偏差 >30% ⇒ 真实增量的谱形与合成件不同 ⇒ ⛔ 不许再把合成件的 PR_b 外推到真实块。")

    # A3 的分辨率：`thr·sd/(1−base)`，⛔ 不是「2–3 sd」（§6.11(h) 已订正）
    base_a3 = 0.0                           # A3 的 verdict_from_cos 默认 base=0.0
    n_den = 1 - base_a3
    print("\n=== 分辨率（A3 用 thr=8 ⇒ f* = thr·sd/(1−base)）===")
    print("  f* = 8·sd/(1−base) = **%.1f%%**（sd=%.5f，base=%.4f）"
          % (100 * 8 * sd_eff / n_den, sd_eff, base_a3))
    print("  ⛔ 旧句「下限 ≈ 2–3 sd」把分辨率说小了 2.7–4× —— 那是**触发线**，不是**分辨线**。")

    # ⚠ 2026-11-08 01:3x 加（⛔ 不动任何既有键的值，只加可判读性）：
    #   原先「这不是真实 7B adapter」只是一句 **stdout 告警**，产物里**没有任何字段**能分辨真/桩
    #   ⇒ 任何读 JSON 的下游（含 `_s869` 与我自己回看）都会把桩的数当成测量。
    #   同族：[[work-style-failure-emits-the-same-verdict-as-a-real-result]]。
    #   同时把一直只在屏幕上打印的 `f*` 落进产物 —— 我今晚反复引用的 29.0% 此前**不在任何文件里**。
    out = {"pair": [lo, hi], "N": N, "zero_blocks": zero_blocks,
           "ncoord": ncoord, "real_N": REAL_N, "is_real_7b": bool(ncoord == REAL_N),
           "f_star_pct": 100.0 * 8 * sd_eff / n_den, "f_star_base": base_a3,
           "n_eff": n_eff, "sd_eff": sd_eff, "sd_naive": sd_naive,
           "pred_prb": PRED_PRB, "per_class": per_class,
           "groups": {k: {kk: v[kk] if kk != "shapes" else [list(x) for x in v[kk]]
                          for kk in ("n", "pr_median", "pr_min", "pr_max", "pr_sum", "shapes")}
                      for k, v in g.items()}}
    p = pathlib.Path(a.json)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已写 %s" % p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
