# -*- coding: utf-8 -*-
"""S841 —— 拆开「两臂 ΔW 正交」的两个解释：**输出子空间不同** 还是 **输入子空间不同**（零 GPU）。

## 问题
`_s840` 测到同一配方、只换 seed 的两臂 `cos(ΔW_A, ΔW_B) = +0.041`（近乎正交）。
但它分不清两件事，而这两件事的**处置完全不同**：
- (i) 两臂真的学到了不同的东西 ⇒ 方向是 seed 噪声；
- (ii) seed 同时决定了 `lora_A` 的**随机初始化**（peft: A=kaiming_uniform, B=0），
      若 A 几乎没动，两臂的 ΔW 就写在**两个互不相干的随机坐标系**里 ⇒ 单独就能造出 cos≈0。
      ⚠ 若是 (ii)，那「learning 的方向」这个问题**根本没被这个读数回答** —— 它测的是初始化。

## 拆法（A4 已证，⛔ 不需要 18944×3584 的 SVD）
`ΔW = s·B·A`，B 列满秩 ⇒ `range(ΔW) = range(B)`（**写出去的方向**）、`row(ΔW) = row(A)`（**读进来的方向**）。
两侧各是一个 ≤r 维子空间 ⇒ 用**主夹角**比，零分布**解析**：

    两个随机 r 维子空间在 R^n 里：E‖Q₁ᵀQ₂‖²_F = r₁r₂/n  ⇒ 归一化后 = r/n

⚠ **两个方向都要验（准则 05）**：本量具不仅能读出「高于随机」，也必须能读出「等于随机」。
⇒ 自证里同时喂**构造的已知重叠**与**纯随机**，看它分别落在公式上。

    P=C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe
    $P -X utf8 scripts/_s841_subspace_alignment_20261107.py \
        --a logs/tmp/_mc4/arms_v9dose_n200_20261103 \
        --b logs/tmp/_mc4/arms_v9dose_n200_s20261008_20261105 --tag seed
    $P ... --selftest        # 零 GPU，先跑这个
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import sys

import torch

REPO = pathlib.Path(__file__).resolve().parents[1]
MODS = ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
        "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj"]


def _load840():
    """复用 _s840 的 load()（⛔ 不重写第二份读出器 —— 准则 32：量到的那份 = 写下的那份）"""
    p = REPO / "scripts/_s840_adapter_pairwise_20261107.py"
    spec = importlib.util.spec_from_file_location("_s840", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def basis(M):
    """M: (a, b) ⇒ 张成 col(M) 的**正交列基** (a, k)（float64）+ 奇异值"""
    Md = M.double()
    Q, _ = torch.linalg.qr(Md)
    sv = torch.linalg.svdvals(Md)
    return Q, sv


def overlap(Q1, Q2):
    """‖Q1ᵀQ2‖²_F / r = 平均 cos²（1 = 同一子空间；r/n = 两个随机子空间）"""
    r = Q1.shape[1]
    G = Q1.t() @ Q2
    return float((G * G).sum()) / r


def spec_norm(Q1, Q2):
    """主夹角谱：返回 top-k（k=1,2,4,8,r）的平均 cos²θ（降序）。
    1 = 该 k 个方向完全重合；r/n = 随机。⚠ 把「115×」摊成谱，才知道是「一个大方向」还是「整套框架」。"""
    s2 = torch.linalg.svdvals(Q1.t() @ Q2) ** 2
    r = s2.numel()
    return [float(s2[:k].sum()) / k for k in (1, 2, 4, 8, r)]


_NSP: dict = {}


def null_spectrum(n, r, reps=24):
    """**逐档**的零分布（top1/top2/top4/top8/all）—— ⚠ 序统计量必然高于均值：
    n=3584 实测 top1 0.0191 vs 均值 0.0045（**4.3×**）⇒ 拿均值当 top-1 的基线会虚报 4 倍。"""
    if n in _NSP:
        return _NSP[n]
    g = torch.Generator().manual_seed(1234 + n)
    acc = [0.0] * 5
    for _ in range(reps):
        v = spec_norm(rand_orth(n, r, g), rand_orth(n, r, g))
        for j in range(5):
            acc[j] += v[j]
    _NSP[n] = [a / reps for a in acc]
    return _NSP[n]


def rand_orth(n, r, gen):
    Q, _ = torch.linalg.qr(torch.randn(n, r, generator=gen, dtype=torch.float64))
    return Q


def selftest() -> int:
    bad = 0
    g = torch.Generator().manual_seed(7)
    r = 16
    prof = []
    for n in (3584, 512, 18944):
        q1 = rand_orth(n, r, g)
        # ① 自比 = 1（逐位级）
        s = overlap(q1, q1)
        ok = abs(s - 1.0) < 1e-9
        bad += 0 if ok else 1
        # ② 零分布：**先量它的散布**，再用它当容差（⛔ 不拍脑袋定 2%）
        #    2026-11-07 实伤：第一版容差写 `0.02*pred+1e-3`，n=512 时 j=0 读 0.0365 对 0.0313
        #    ⇒ |差| 0.0052 > 容差 0.0016 报红。而 40 次重抽实测 sd≈0.0044 ⇒ 那是 **1.2 σ 的正常抽样**。
        #    ⚠ 判定：不是 bug，是尺子的容差比尺子自己的噪声还窄（准则 06 的镜像）。
        draws = [overlap(q1, rand_orth(n, r, g)) for _ in range(40)]
        m_ = sum(draws) / len(draws)
        sd = (sum((v - m_) ** 2 for v in draws) / (len(draws) - 1)) ** 0.5
        want = r / n
        # 双侧夹逼Ⅰ：均值必须**在解析值上**（用标准误，不是用 sd）
        se = sd / (len(draws) ** 0.5)
        ok = abs(m_ - want) < 4 * se
        bad += 0 if ok else 1
        # 双侧夹逼Ⅱ：**不猜区间**。零分布必须非退化，且其相对散布 sd/mean 与 n 无关
        #   （Haar 随机框架：均值 ∝ 1/n、sd ∝ 1/n ⇒ 比值是常数）。⛔ 见下方循环外的一致性检验。
        bad += 0 if sd > 0 else 1
        prof.append((n, m_, sd, want))
        tol = 4 * sd
        # ③ 构造已知重叠 j：Q2 = Q1 的前 j 列 + (r-j) 个随机正交列
        line3 = []
        for j in (0, 4, 8, 16):
            q2 = q1.clone()
            if r - j > 0:
                rest = rand_orth(n, r - j, g)
                # 把 rest 对 q1 的前 j 列正交化（保证它们与那 j 列真正交）
                rest = rest - q1[:, :j] @ (q1[:, :j].t() @ rest)
                rest, _ = torch.linalg.qr(rest)
                q2[:, j:] = rest
            got = overlap(q1, q2)
            pred = (j + (r - j) * r / n) / r
            ok = abs(got - pred) < max(tol, 1e-6)
            bad += 0 if ok else 1
            line3.append("j=%2d got %.5f pred %.5f%s" % (j, got, pred, "" if ok else "⛔"))
        print("  n=%-6d ① 自比 %.12f OK | ② 零分布 均值 %.6f（解析 %.6f, 4se 内 %s）· sd %.6f"
              % (n, s, m_, want, "✓" if abs(m_ - want) < 4 * se else "⛔", sd))
        print("           ③ 容差=4·sd=%.5f  %s" % (tol, " | ".join(line3)))
        # ⑤ 零分布自己的**主夹角谱**（⛔ 不许拿「均值」去当 top-1 的基线 —— top-1 是序统计量，必然偏高）
        sp = [[0.0] * 5 for _ in range(40)]
        for i in range(40):
            v = spec_norm(q1, rand_orth(n, r, g))
            for j in range(5):
                sp[i][j] = v[j]
        print("           ⑤ 零分布谱 top1/top2/top4/top8/all = %s"
              % " / ".join("%.5f" % (sum(sp[i][j] for i in range(40)) / 40) for j in range(5)))
    # ④ 零分布的相对散布必须与 n 无关（均值∝1/n 且 sd∝1/n ⇒ 比值常数）
    #    ⚠ 2026-11-07 实伤：初版写死一个 `0.2 < sd/mean < 2` 的区间 ⇒ **在任何输入下都假**
    #    （实测比值 0.088–0.094）。与 `_s840` 的 1e-9 是同一个病：恒定假闸（准则 06）。
    ratios = [sd / m_ for (n, m_, sd, want) in prof]
    lo, hi = min(ratios), max(ratios)
    ok = hi / lo < 1.5
    bad += 0 if ok else 1
    print("  ④ sd/mean 跨 n = %s ⇒ 极差比 %.2f（want <1.5） %s"
          % (" / ".join("%.4f" % r for r in ratios), hi / lo, "OK" if ok else "⛔FAIL"))
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过（随机/构造两侧都落在解析值上）")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--tag", default="pair")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    s840 = _load840()
    pa, pb = pathlib.Path(a.a).resolve(), pathlib.Path(a.b).resolve()
    sa, A = s840.load(pa)
    sb, B = s840.load(pb)
    keys = sorted(set(A) & set(B))
    print("=" * 90)
    print("A = %s\nB = %s\n公共块 = %d" % (pa.name, pb.name, len(keys)))
    print("=" * 90)

    rows = []
    for k in keys:
        if not ({"A", "B"} <= set(A[k]) and {"A", "B"} <= set(B[k])):
            continue
        A1, B1 = A[k]["A"], A[k]["B"]
        A2, B2 = B[k]["A"], B[k]["B"]
        Qa1, svA1 = basis(A1.t())      # row(ΔW) = row(A)：A 是 (r,d_in) ⇒ Aᵀ 的列空间
        Qa2, svA2 = basis(A2.t())
        Qb1, svB1 = basis(B1)          # col(ΔW) = col(B)
        Qb2, svB2 = basis(B2)
        d_in = A1.shape[1]
        d_out = B1.shape[0]
        fa = s840.fro2(A1, B1, sa)
        rows.append({
            "layer": k[0], "module": k[1], "d_in": d_in, "d_out": d_out, "fro2": fa,
            "ov_row": overlap(Qa1, Qa2), "null_row": 16.0 / d_in,
            "ov_col": overlap(Qb1, Qb2), "null_col": 16.0 / d_out,
            # 秩健康度：若 σ 塌了，子空间比就没意义
            "sigA1": float(svA1[-1] / svA1[0]), "sigB1": float(svB1[-1] / svB1[0]),
            "sigA2": float(svA2[-1] / svA2[0]), "sigB2": float(svB2[-1] / svB2[0]),
            "sp_col": spec_norm(Qb1, Qb2), "sp_row": spec_norm(Qa1, Qa2),
            "nsp_col": null_spectrum(d_out, 16), "nsp_row": null_spectrum(d_in, 16),
        })

    def wavg(xs, key, w=None):
        w = w or [x["fro2"] for x in xs]
        s = sum(w)
        return (sum(wi * x[key] for wi, x in zip(w, xs)) / s) if s else None

    print("\n① 池化（按 ΔW 能量加权）")
    print("   输入侧 ov_row = %.5f   零分布 %.5f ⇒ **%.1f×**"
          % (wavg(rows, "ov_row"), wavg(rows, "null_row"),
             wavg(rows, "ov_row") / wavg(rows, "null_row")))
    print("   输出侧 ov_col = %.5f   零分布 %.5f ⇒ **%.1f×**"
          % (wavg(rows, "ov_col"), wavg(rows, "null_col"),
             wavg(rows, "ov_col") / wavg(rows, "null_col")))
    print("   ⚠ 判读：**输入侧≈零 & 输出侧≫零** ⇒ 两臂读的是各自的随机坐标、写的是同一批方向")
    print("           ⇒ 「cos(ΔW_A,ΔW_B)≈0」是【初始化坐标】造成的，⛔ 不是「学了不同东西」。")

    # ── ①b 主夹角谱：是「一个大方向」还是「整套框架」────────────────────
    # ⚠ 基线必须用**自测实测的零分布谱**（见 `--selftest` ⑤），⛔ 不能拿均值 r/n 顶替 top-1
    print("\n①b 主夹角谱（能量加权平均 cos²θ，降序）")
    WT = sum(x["fro2"] for x in rows)
    for side, nside in (("sp_col", "nsp_col"), ("sp_row", "nsp_row")):
        v = [sum(x["fro2"] * x[side][i] for x in rows) / WT for i in range(5)]
        nv = [sum(x["fro2"] * x[nside][i] for x in rows) / WT for i in range(5)]
        rt = [a / b for a, b in zip(v, nv)]
        print("   %s" % ("输出侧" if side == "sp_col" else "输入侧"))
        print("     实测  " + " · ".join("%-6s %.5f" % (k, a) for k, a in
                                        zip(("top1", "top2", "top4", "top8", "all16"), v)))
        print("     零分布" + " · ".join("%-6s %.5f" % (k, a) for k, a in
                                        zip(("top1", "top2", "top4", "top8", "all16"), nv)))
        print("     倍数  " + " · ".join("%-6s %6.1f×" % (k, a) for k, a in
                                        zip(("top1", "top2", "top4", "top8", "all16"), rt)))
    print("   ⚠ 判读：若只有 top1 高、all16 掉回零分布 ⇒ **一个大方向**；若一路都高 ⇒ **整套框架共享**。")

    print("\n② 按模块")
    print("%-22s %9s %9s %7s | %9s %9s %7s" %
          ("module", "ov_row", "null_row", "倍数", "ov_col", "null_col", "倍数"))
    by = collections.defaultdict(list)
    for x in rows:
        by[x["module"]].append(x)
    for m in MODS:
        v = by.get(m) or []
        if not v:
            continue
        pr, pc = wavg(v, "ov_row"), wavg(v, "ov_col")
        nr, nc = wavg(v, "null_row"), wavg(v, "null_col")
        print("%-22s %9.5f %9.5f %6.1f× | %9.5f %9.5f %6.1f×"
              % (m, pr, nr, pr / nr, pc, nc, pc / nc))

    print("\n③ 按层（7 模块能量加权）")
    byL = collections.defaultdict(list)
    for x in rows:
        byL[x["layer"]].append(x)
    for L in sorted(byL):
        v = byL[L]
        pr, pc = wavg(v, "ov_row"), wavg(v, "ov_col")
        nr, nc = wavg(v, "null_row"), wavg(v, "null_col")
        print("  L%-2d  row %6.1f×   col %6.1f×   %s"
              % (L, pr / nr, pc / nc, "#" * max(0, min(40, int(pc / nc)))))

    print("\n④ 秩健康度（σ_min/σ_max；<0.01 ⇒ 该块子空间实际维数 < 16，读数要打问号）")
    badrank = sorted(x for x in rows
                     if min(x["sigA1"], x["sigA2"], x["sigB1"], x["sigB2"]) < 0.01)
    print("   塌掉的块 = %d / %d" % (len(badrank), len(rows)))
    for x in badrank[:8]:
        print("     L%-2d %-18s sigA1 %.4f sigA2 %.4f sigB1 %.4f sigB2 %.4f"
              % (x["layer"], x["module"], x["sigA1"], x["sigA2"], x["sigB1"], x["sigB2"]))

    out = REPO / ("logs/tmp/_mc4/_s841_subspace_%s.json" % a.tag)
    out.write_text(json.dumps(
        {"a": str(pa), "b": str(pb),
         "pooled": {"ov_row": wavg(rows, "ov_row"), "null_row": wavg(rows, "null_row"),
                    "ov_col": wavg(rows, "ov_col"), "null_col": wavg(rows, "null_col")},
         "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n落盘: %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
