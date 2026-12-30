# -*- coding: utf-8 -*-
"""S2 run-shape 研究 · 量具②：**loss 轨迹的【结构】**（尖峰串 vs 平滑曲线）

## 为什么需要它（⛔ 不是通用工具）
量具①（`s2_traj_noise.py`）给出「跨 seed 中位 std = 0.00183」并把它当成**噪声底**。
2026-10-16 复核发现：⚠ 那个数是**汇总量**，而轨迹本身**不是平滑曲线** ——
它是**稀疏尖峰串**（步 40 处 5 个 seed 全部 ≈2.3–2.6，邻居只有 0.02 ⇒ **130×**）。
⇒ ⭐ 汇总 std 被**少数尖峰步**支配 ⇒ 必须先量「尖峰占多少、位置是否 seed 不变」。

## 用法
    python -X utf8 docs/marathon/s2_traj_structure.py [<log> ...]

## ⛔ 口径（改本文件前先读）
- 逐 step 对齐靠 **seed 块内的出现次序**（⛔ 不按打印的 opt_step —— 末组会印 `225/224`）。
- ⛔ **`loss=` 打的是【该优化步最后一个 micro-batch 的行】的 loss，⛔ 不是 16 行的均值**
  （`_train7b_student.py:130` `float(out.loss)`）⇒ ⚠ **本量具测不到「某一【行】本身难不难」** ——
  一个难行若不当「组末行」，它就**不可见**。这是**装置限制**，⛔ 不是本量具的 bug（见 §5-7）。
- 「尖峰步」= 5 seed 逐 step 均值 ≥ `SPIKE_MU`（默认 0.02）；阈值为**本量具自定**，⛔ 非预注册。
"""
from __future__ import annotations

import pathlib
import re
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_LOGS = ["logs/tmp/_mc4/_chain_magnet.log"]
WINDOW = 25      # 窗口剖面的窗宽
SPIKE_MU = 0.02  # 「尖峰步」阈值（5-seed 均值）


def seed_losses(path: pathlib.Path):
    if not path.exists():
        return []
    seeds, cur = [], None
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.search(r"train seed \d+ 起", ln):
            if cur is not None:
                seeds.append(cur)
            cur = []
            continue
        m = re.search(r"loss=([0-9.]+)", ln)
        if m and cur is not None:
            cur.append(float(m.group(1)))
    if cur is not None:
        seeds.append(cur)
    return [s for s in seeds if len(s) > 100]


def report(path: pathlib.Path) -> dict:
    runs = seed_losses(path)
    if len(runs) < 2:
        print("  [SKIP] %s：可用 seed 块 %d 个（<2 ⇒ 判不了）" % (path, len(runs)))
        return {}
    L = min(len(s) for s in runs)
    cols = list(zip(*[s[:L] for s in runs]))          # 每元素 = 某步的 N 个 seed 值
    means = [st.mean(c) for c in cols]
    sds = [st.pstdev(c) for c in cols]
    order = sorted(range(L), key=lambda i: -means[i])
    tot = sum(s * s for s in sds) or 1.0

    print("  %s" % path)
    print("    seeds=%d  L=%d" % (len(runs), L))
    print("    ── (1) 尖峰串 vs 平滑曲线 ──")
    for thr in (0.5, 0.1, SPIKE_MU):
        n = sum(1 for m in means if m > thr)
        print("      5seed均值 > %.2f 的步：%3d 个（%.0f%%）" % (thr, n, 100 * n / L))
    print("      零值步（5seed 均值 < 1e-6）：%d 个" % sum(1 for m in means if m < 1e-6))
    print("    ── (2) 汇总方差被少数步支配 ──")
    for k in (1, 3, 5, 10, 20):
        print("      top%-3d 步 占总跨seed方差 %.1f%%" % (k, 100 * sum(sds[i] ** 2 for i in order[:k]) / tot))
    print("    ── (3) 真·噪声底（剔掉尖峰步之后）──")
    quiet = [i for i in range(L) if means[i] < SPIKE_MU]
    loud = [i for i in range(L) if means[i] >= SPIKE_MU]
    if quiet and loud:
        print("      非尖峰步 %3d 个（%.0f%%）  跨seed中位std=%.6f" % (len(quiet), 100 * len(quiet) / L,
                                                                    st.median([sds[i] for i in quiet])))
        print("      尖峰步   %3d 个         跨seed中位std=%.6f   ⇒ 相差 %.1f×"
              % (len(loud), st.median([sds[i] for i in loud]),
                 st.median([sds[i] for i in loud]) / max(1e-12, st.median([sds[i] for i in quiet]))))
        print("      ⚠ 「全序列中位std=%.6f」是汇总量 ⇒ ⛔ 不可当噪声底用" % st.median(sds))
    print("    ── (4) 尖峰【位置】是否 seed 不变？ ──")
    tops = order[:5]
    for i in sorted(tops):
        vals = cols[i]
        print("      步%-4d  5seed=%s  极差/均值=%.2f"
              % (i + 1, " ".join("%.3f" % v for v in vals),
                 (max(vals) - min(vals)) / (st.mean(vals) or 1e-12)))
    print("      ⭐ 位置由 5 seed 的【均值】定；幅度极差见上 ⇒ 位置不变、幅度变")
    print("    ── (5) 窗口剖面（%d 步/窗）：中位loss / >0.01比例 / 跨seed中位std ──" % WINDOW)
    for a in range(0, L, WINDOW):
        w = [cols[i][0] for i in range(a, min(a + WINDOW, L))]
        idx = range(a, min(a + WINDOW, L))
        print("      %2d  %3d-%3d   %.5f   %.2f   %.5f"
              % (a // WINDOW, a + 1, min(a + WINDOW, L), st.median(w),
                 sum(1 for x in w if x > 0.01) / len(w), st.median([sds[i] for i in idx])))
    return {"seeds": len(runs), "L": L, "median_sd_all": st.median(sds),
            "median_sd_quiet": st.median([sds[i] for i in quiet]) if quiet else None}


def main(argv):
    logs = [pathlib.Path(a) for a in argv] or [ROOT / p for p in DEFAULT_LOGS]
    print("=== S2 量具②：loss 轨迹的【结构】（尖峰串 vs 平滑曲线）===")
    for p in logs:
        report(p)
    print("⛔ 本件只量【结构】；⚠ 尖峰是否由【语料行】驱动 —— 本装置判不了（见 docstring 口径）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
