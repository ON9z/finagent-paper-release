# -*- coding: utf-8 -*-
"""S2 · 量具③：loss 轨迹**能不能承载** A4-L7 的『临界慢化』读数（ACF(1)）？

## 为什么需要它（⛔ 不是通用工具）
A4 `:102`（L7 动力系统层）逐字预测：**在 loss spike 之前**，**（梯度范数的）自相关↑**（先行征兆），
操作化写法 =「**MC-4 上取 loss spike 前的窗口量 ACF(1)**，看是否先升」。
A5 `:209`（C-M4）已把 L3/L7 **收线**，理由写「冻结 manifest 22 字段无 per-step loss / grad-norm ⇒
前兆量**入口不存在**」，并在 `:183` 补一句「**训练器也不写这类日志**」。

⚠ 2026-10-16 一手实测：**那句为假** —— 两个训练器**都**逐优化步打 loss
（`scripts/mc4_qlora_train.py:239` · `logs/tmp/_mc4/_train7b_student.py:129`）。
⇒ **入口存在**（v1 日志实测 225/225 步、v2 227/227 步，全密度）。
⇒ 于是问题变成**下一个**，而它才是要害：**入口里的那个量，是不是 A4 要的那个量？**

## ⛔ 口径（改本文件前先读）
- 本量具只读 stdout 日志里的 `loss=` 标量。**那个标量 = 该优化步【组末行】的 loss**
  （`float(out.loss)`），⛔ **不是** 16 行均值（见 `S2-run-shape-20261016.md` §2.4 逐字）。
  ⇒ **轨迹是【按语料行取样的序列】，⛔ 不是一条光滑的松弛曲线。**
- **A4-L7 要的是「系统状态量的自相关」**（恢复率 → 0 的临界慢化指纹）。
  本量具量的是**这条按行取样序列的 ACF(1)** —— ⭐ 二者**是不是同一个量，本量具判不了**；
  它只能量出「这条序列**像不像**一条可估自相关的松弛曲线」。
- 🚫 **不出显著性、不出 p 值**：5 seed × 1 条轨迹、事件（大尖峰）仅个位数
  ⇒ 只报**描述量**（准则 05/06：判据不得恒真，也不得单向）。
- 「大尖峰」阈值 `SPIKE_MU` 为**本量具自定**，⛔ 非预注册。

## 用法
    python -X utf8 docs/marathon/s2_csd_probe.py [<log> ...]
"""
from __future__ import annotations

import pathlib
import re
import statistics as st
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_LOGS = ["logs/tmp/_mc4/_chain_magnet.log"]
WARMUP = 7      # 跳过 warmup（warmup=6）⇒ 分离「早段单调下降」与「稳态」
PRE = 20        # 尖峰前窗口长度
SPIKE_MU = 0.5  # 「大尖峰」阈值（5-seed 均值）


def seed_traces(path: pathlib.Path):
    """按 seed 块切、按【出现次序】对齐（⛔ 不按打印的 opt_step —— 末组会印 225/224）。"""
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
    return [s for s in seeds if len(s) > 50]


def acf1(x):
    """滞后 1 自相关（Pearson 版）。样本 <3 或零方差 ⇒ None。"""
    if len(x) < 3:
        return None
    a, b = x[:-1], x[1:]
    ma, mb = st.mean(a), st.mean(b)
    sa = sum((v - ma) ** 2 for v in a)
    sb = sum((v - mb) ** 2 for v in b)
    if sa <= 0 or sb <= 0:
        return None
    return sum((a[i] - ma) * (b[i] - mb) for i in range(len(a))) / (sa * sb) ** 0.5


def f(x, nd=3):
    return "None" if x is None else ("%." + str(nd) + "f") % x


def report(path: pathlib.Path) -> dict:
    runs = seed_traces(path)
    if len(runs) < 2:
        print("  [SKIP] %s：可用 seed 块 %d 个（<2 ⇒ 判不了）" % (path, len(runs)))
        return {}
    L = min(len(s) for s in runs)
    cols = list(zip(*[s[:L] for s in runs]))
    means = [st.mean(c) for c in cols]

    print("  %s" % path)
    print("    seeds=%d  L=%d" % (len(runs), L))

    print("    ── (0) 5seed均值 的取值分布（⛔ 先看它像不像一条光滑曲线）──")
    for lo, hi, lab in [(0, 1e-6, "=0"), (1e-6, 0.01, "(0,0.01)"), (0.01, 0.05, "[0.01,0.05)"),
                        (0.05, 0.2, "[0.05,0.2)"), (0.2, 0.5, "[0.2,0.5)"), (0.5, 9e9, ">=0.5")]:
        n = sum(1 for m in means if lo <= m < hi)
        print("       %11s : %3d 步 (%3.0f%%)" % (lab, n, 100 * n / L))

    print("    ── (1) 相邻步跳变（光滑曲线应几乎无大跳）──")
    jumps = [abs(means[i + 1] - means[i]) for i in range(L - 1)]
    big = sum(1 for d in jumps if d > 0.3)
    print("       |Δloss| > 0.3 的相邻对：%d / %d (%.0f%%)  中位跳变 %.5f  最大 %.3f"
          % (big, len(jumps), 100 * big / len(jumps), st.median(jumps), max(jumps)))

    print("    ── (2) 每条 seed 轨迹的 ACF(1)（⛔ 这就是 A4 要估的那个量）──")
    fulls = [acf1(s[:L]) for s in runs]
    posts = [acf1(s[WARMUP:L]) for s in runs]
    for i in range(len(runs)):
        print("       seed#%d  ACF(1) 全序列=%-8s  ACF(1) 步%d后=%-8s"
              % (i + 1, f(fulls[i]), WARMUP, f(posts[i])))
    fv = [v for v in fulls if v is not None]
    pv = [v for v in posts if v is not None]
    print("       跨seed中位： 全序列=%s  后段=%s"
          % (f(st.median(fv) if fv else None), f(st.median(pv) if pv else None)))

    print("    ── (3) ⭐ A4 的【字面操作化】：大尖峰【前】%d 步窗口的 ACF(1) vs 对照窗口 ──" % PRE)
    spikes = [i for i in range(L) if means[i] >= SPIKE_MU]
    near = set()
    for j in spikes:
        near.update(range(max(0, j - PRE), min(L, j + 1)))
    print("       大尖峰步（5seed均值 ≥ %.2f）：%s" % (SPIKE_MU, [j + 1 for j in spikes]))
    if spikes:
        for j in spikes:
            vals = [acf1(runs[k][max(0, j - PRE):j]) for k in range(len(runs))]
            vv = [v for v in vals if v is not None]
            print("         步%-4d 前%d步 ACF(1) 跨seed中位=%-8s（5seed=%s）"
                  % (j + 1, PRE, f(st.median(vv) if vv else None),
                     " ".join(f(v, 2) for v in vals)))
    ctrl = [i for i in range(WARMUP + PRE, L) if i not in near]
    if ctrl:
        cvals = [acf1(runs[k][i - PRE:i]) for k in range(len(runs)) for i in ctrl[:40]]
        cv = [v for v in cvals if v is not None]
        print("       对照窗口（离尖峰 ≥%d 步，取 %d 个位置×%d seed）ACF(1) 中位=%s"
              % (PRE, min(40, len(ctrl)), len(runs), f(st.median(cv) if cv else None)))

    print("    ⛔ 判读：本量具**只**说这条序列的 ACF(1) 长什么样；"
          "**不说**它是不是 A4-L7 要的那个自相关。")
    return {"seeds": len(runs), "L": L, "acf1_full_med": st.median(fv) if fv else None,
            "acf1_post_med": st.median(pv) if pv else None, "n_spike": len(spikes)}


def main(argv):
    logs = [pathlib.Path(a) for a in argv] or [ROOT / p for p in DEFAULT_LOGS]
    print("=== S2 量具③：loss 轨迹能否承载 A4-L7 的 ACF(1) 读数 ===")
    for p in logs:
        report(p)
    print("⚠ 口径提醒：`loss=` = 【组末行】的 loss，⛔ 非 16 行均值 ⇒ 轨迹是【按行取样】的。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
