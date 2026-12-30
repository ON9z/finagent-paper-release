# -*- coding: utf-8 -*-
"""S2 run-shape 研究 · 量具①：**同语料跨 seed 的 loss 轨迹噪声底**

## 为什么需要它（⛔ 不是通用工具，是为一个具体判据造的）
GOAL S2 要求那条预测「**能在本仓 MC-4 装置上用一个 run 判**」，而 A5 的现设计要 19 个 run。
⇒ 要问「有没有**单 run 可判**的形状」，先得知道 **单 run 的轨迹有多稳**。

⭐ 天然的对照臂：`_chain_magnet.log` 的 **v1 臂 = 同一语料(1195 行) × 5 个 seed**
⇒ 5 条轨迹**逐 step 的差 = 纯种子噪声**（⛔ 不含任何处理效应）。

## 用法
    python -X utf8 docs/marathon/s2_traj_noise.py                # 用默认日志
    python -X utf8 docs/marathon/s2_traj_noise.py <log> ...

## ⛔ 口径（改本文件前先读）
- 逐 step 对齐靠 **seed 块内的出现次序**（⛔ 不用打印出来的 opt_step 编号 —— 末组不足
  `grad_accum` 时仍触发一步，`opt_step` 会打印成 `225/224` 这种越界值）。
- 比值 = **跨 seed 中位 std / 逐 step 均值自身的 std**。⚠ 它是**种子噪声**的度量，
  ⛔ **不是**「处理效应能否被看见」的度量 —— 后者要真跑处理臂（本件 ⛔ 不跑）。
- ⭐ **必须同时看窗口剖面**（`WINDOW`）：⚠ 2026-10-16 实测，全序列的**单一比值 0.0082 是汇总数**，
  而它盖住了沿轨迹 **20 倍**的内部差异（中段 51–100 步的噪声是两端的 5–20 倍）
  ⇒ ⛔ **任何「单 run 可判」的断言必须点名【特征落在哪一段】**。
"""
from __future__ import annotations

import pathlib
import re
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_LOGS = ["logs/tmp/_mc4/_chain_magnet.log"]
WINDOW = 25  # 窗口剖面的窗宽（步）


def seeds_of(path: pathlib.Path):
    """把日志切成 per-seed 的 loss 序列（按出现次序，⛔ 不按打印的 step 号）。"""
    if not path.exists():
        return []
    seeds, cur = [], None
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.search(r"train seed \d+ 起", ln):
            if cur is not None:
                seeds.append(cur)
            cur = []
            continue
        m = re.search(r"opt_step\s+\d+/\d+\s+loss=([0-9.]+)", ln)
        if m and cur is not None:
            cur.append(float(m.group(1)))
    if cur is not None:
        seeds.append(cur)
    return [s for s in seeds if len(s) > 100]


def report(path: pathlib.Path) -> dict:
    runs = seeds_of(path)
    if len(runs) < 2:
        print("  [SKIP] %s：可用 seed 块 %d 个（<2 ⇒ 判不了）" % (path, len(runs)))
        return {}
    L = min(len(s) for s in runs)
    cols = list(zip(*[s[:L] for s in runs]))
    means = [st.mean(c) for c in cols]
    sds = [st.pstdev(c) for c in cols]
    med_sd, sd_of_mean = st.median(sds), st.pstdev(means)
    print("  %s" % path)
    print("    seeds=%d  L=%d  run 内步数=%s" % (len(runs), L, [len(s) for s in runs]))
    print("    全序列 loss 均值      = %.5f" % st.mean(means))
    print("    跨 seed 逐 step 中位 std = %.5f   (<- 纯种子噪声)" % med_sd)
    print("    逐 step 均值自身的 std   = %.5f   (<- 轨迹自身的起伏)" % sd_of_mean)
    print("    ⭐ 比值（种子噪声 / 轨迹起伏）= %.4f" % (med_sd / sd_of_mean if sd_of_mean else float("nan")))
    # ⭐ 窗口剖面：⚠ 单一比值会把沿轨迹的内部差异盖住 ⇒ 必须打出来
    gmean = st.mean(means)
    print("    ── 窗口剖面（%d 步/窗）──  ⚠ 噪声沿轨迹【不均】" % WINDOW)
    print("      win   步区间      均值loss   跨seed中位std   噪声/均值   噪声/全序列")
    for a in range(0, L, WINDOW):
        w = cols[a:a + WINDOW]
        mu = st.mean([st.mean(c) for c in w])
        sd = st.median([st.pstdev(c) for c in w])
        print("      %2d   %3d-%3d    %.5f      %.5f        %.4f       %.4f"
              % (a // WINDOW, a + 1, min(a + WINDOW, L), mu, sd, sd / mu, sd / gmean))
    return {"seeds": len(runs), "L": L, "med_sd": med_sd, "sd_mean": sd_of_mean,
            "ratio": med_sd / sd_of_mean if sd_of_mean else None}


def main(argv):
    logs = [pathlib.Path(a) for a in argv] or [ROOT / p for p in DEFAULT_LOGS]
    print("=== S2 量具①：同语料跨 seed 的轨迹噪声底 ===")
    for p in logs:
        report(p)
    print("⛔ 本件只量【种子噪声】；处理效应能否被看见要真跑处理臂（本件不跑）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
