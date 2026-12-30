# -*- coding: utf-8 -*-
"""S16 · 对「选后格」的独立重测：(ν=4, k=12) 与 (ν=2, k=16)（纯 CPU）

为什么有这个脚本（team-lead 2026-11-02 §三）：
  s15 §3b 在 **6 格网格**（ν∈{2,4,8} × k∈{12,16}）里挑出「最便宜干净格」= (ν=4,k=12)，
  再在 §3c 用主精度重算得 0.8369。⇒ 那是**网格上的最大值**，⛔ 不是无偏估计。
  要求：① 报告里标成「选后估计（乐观）」；③ 写下搜了几格（N=6）；
        ② 若它要当发版闸，必须**独立重测一次（新样本，不是从曲线里读）**，按重测值下判决。

本脚本就是 ②：**新的种子**（20261103，与 s15 的 20261102 不同）、
**新的抽样流**、并且调用 **s13 自己的 `power_for_sigmas`**（逐个 σ 独立抽 Δ），
⛔ 不复用 s15 的 `power_k`（那条路用一批公共 Z）—— 换一条实现通路。

⚠ 独立的只是**抽样噪声**这一层。单元格本身仍是事后挑的 ⇒ 重测去掉的是
  「从 N 格里取最大」的**抽样**部分，⛔ 去不掉「为什么是这一格」的**选择**部分。
  ⇒ 报告里必须同时写「选后」与「重测值」。

返回码：
   0 = 重测完成，已知答案控制到位
  31 = 已知答案控制失败（δ=0 的功效 ≠ 12/256 的可达 α）⇒ 量具坏了，重测值不得使用

⚠ 2026-11-02 03:25 事后订正（本文件不改打印逻辑，以免已落盘的 `s16_selected_cell_recheck.out.txt`
  不再是本文件的输出）：`run_cell()` 里那个 `abs(gap) <= 2*st["se"] ⇒ 落在判据线上` 的标签
  **不是预注册判据**。`2·se` 是 **MC 精度**，加 M 就能买到 ⇒ 它不能当闸；同一格在 M=1000 / M=2000
  下点估计只动 0.003 而判词翻面。**预注册判据只有一条：E[power] ≥ 0.80（点估计）**。
  ⇒ 读这份输出时，请**忽略**那一列标签，按 `E - 0.80` 的符号下判词。见 ADDENDUM §4b-2 / PROGRESS §15f。
"""
from __future__ import annotations

import math
import platform
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s13_expected_power as S13   # ⚠ 只 import 函数；s13 有 __main__ 守卫

ALPHA = 0.05
DELTA = 2.0
SEED = 20261103          # ⭐ 新种子：与 s15 的 20261102 不同，且写在代码里（不是事后挑的）
CRIT = 0.80
GRID_CELLS_SEARCHED = 6  # s15 §3b 的 ν∈{2,4,8} × k∈{12,16}


def head(t: str) -> None:
    print()
    print("=" * 100)
    print(t)
    print("=" * 100)


def run_cell(rng, s2, k, nu, M, N, label):
    sig = np.sqrt(S13.draw_sigma2(rng, M, s2, nu=nu))
    signs = S13.sign_matrix(k)
    chunk = min(256, max(8, int(2e7 // (1 << k))))
    t0 = time.time()
    pw = S13.power_for_sigmas(sig, DELTA, k, signs, N, rng, chunk=chunk)
    st = S13.summarize(pw, N)
    gap = st["E"] - CRIT
    tag = ("落在判据线上（⛔ 不算通过）" if abs(gap) <= 2 * st["se"] else
           ("过线" if gap > 0 else "不过线"))
    print(f"  {label:<22} k={k:<2} ν={nu:<2} M={M:<6} N={N:<4} "
          f"E={st['E']:.4f} ± {st['se']:.4f} · 差 {gap:+.4f} · 2se={2*st['se']:.4f} ⇒ {tag}"
          f"   ({time.time()-t0:.1f}s)")
    return st, tag


def main() -> int:
    t_all = time.time()
    head("§0  解释器与常数（常数从 s9 自己印的那一行读，⛔ 不手抄）")
    print(f"  解释器 {sys.version.split()[0]} · {sys.executable}")
    print(f"  numpy {np.__version__} · platform {platform.platform()}")
    c = S13.read_s9_constants()
    s_hat, s2, per_leg = c["sigma_hat"], c["sigma_hat"] ** 2, c["per_leg_s"]
    print(f"  σ̂ = {s_hat} pt（df=2）· 每腿 {per_leg:.1f} s")
    print(f"  判据 E[power] ≥ {CRIT} @ δ={DELTA}（由 team-lead 钉，⛔ 移动靶不算）")
    print(f"  ⭐ 新种子 {SEED}（s15 用的是 20261102）· s15 搜索网格 {GRID_CELLS_SEARCHED} 格")
    rng = np.random.default_rng(SEED)

    # ---------------------------------------------------------- 已知答案控制
    head("§1  已知答案控制：δ=0 时置换检验的功效必须 ≈ 可达 α = 12/256")
    sig0 = np.full(4000, s_hat)
    pw0 = S13.power_for_sigmas(sig0, 0.0, 8, S13.sign_matrix(8), 2000, rng, chunk=256)
    st0 = S13.summarize(pw0, 2000)
    ach = math.floor(ALPHA * 256) / 256
    ok0 = abs(st0["E"] - ach) <= 3 * st0["se"]
    print(f"  k=8 · δ=0 · M=4000, N=2000 ⇒ E={st0['E']:.4f} ± {st0['se']:.4f} · "
          f"可达 α={ach:.6f} ⇒ |差|={abs(st0['E']-ach):.4f} {'≤' if ok0 else '>'} 3se")
    if not ok0:
        print("  ⛔ 已知答案控制失败 ⇒ 量具坏了，下面的重测值不得使用")
        return 31

    # ---------------------------------------------------------- 选后格重测
    head("§2  §3c 那一格的独立重测：(ν=4, k=12)，新种子、新抽样流")
    st_main, tag_main = run_cell(rng, s2, 12, 4, 20000, 500, "选后格·重测")

    head("§3  对照格（同一条新抽样流，低精度）：(ν=2, k=16)")
    st_ref, tag_ref = run_cell(rng, s2, 16, 2, 2000, 500, "预注册格·参照")

    head("§4  判决（⛔ 用重测值，不用 s15 §3c 的 0.8369）")
    print(f"  s15 §3c 原值（选后）: (ν=4,k=12) E = 0.8369 ± 0.0066 · (ν=2,k=16) E = 0.8166 ± 0.0086")
    print(f"  本次重测（新种子）  : (ν=4,k=12) E = {st_main['E']:.4f} ± {st_main['se']:.4f}"
          f" · (ν=2,k=16) E = {st_ref['E']:.4f} ± {st_ref['se']:.4f}")
    d = st_main["E"] - st_ref["E"]
    se_d = math.hypot(st_main["se"], st_ref["se"])
    print(f"  两格之差 = {d:+.4f}，合并 se = {se_d:.4f} ⇒ {d/se_d:.1f} se")
    print(f"  ⚠ (ν=2,k=16) 本次只有 M=2000（se 更大）⇒ 这个差只能当方向参考，⛔ 不当精确排序")
    print(f"  ⚠ 本次两格跑在**同一条新抽样流**上（公共随机数）⇒ 差值的 se 小于上式给出的保守值")
    verdict = st_main["E"] - CRIT > 2 * st_main["se"]
    print(f"  ⇒ 按重测值下判决：{'过线' if verdict else '未干净过线'}（差 {st_main['E']-CRIT:+.4f}，"
          f"2se = {2*st_main['se']:.4f}）")
    print(f"  ⚠ 这只去掉「从 {GRID_CELLS_SEARCHED} 格里取最大」的**抽样**部分；"
          f"「为什么挑这一格」是设计选择，⛔ 重测去不掉 ⇒ 报告仍标『选后』")
    print(f"总耗时 {time.time()-t_all:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
