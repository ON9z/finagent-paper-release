# -*- coding: utf-8 -*-
"""MC-4 多重检验校正（Holm–Bonferroni，族内 FWER 控制）

    # 自证（双向：正例必须过、反例必须红）
    python -X utf8 scripts/mc4_holm.py --selftest

    # 读到一组 p 值，判它们在 α 下有几个成立
    python -X utf8 scripts/mc4_holm.py --alpha 0.05 w20=0.0041 w60=0.31 w120=0.0002 ...

## 为什么现在要有这一件

`/goal` §九.2 逐字要求「超越老师」的判定必须包含**多重检验校正**。
2026-11-06 实测：`scripts/_mc4*.py` 里 `bonferroni|holm|fdr` 命中 **0** 处；
`RULER-SPEC-20261106.md` 计划了族内 Holm 但**没有实现** —— 只有 A 股因子线有
（`scripts/_step0_heterogeneity_readonly.py:88` 的 `holm_adjust`）。

而 2026-11-06 新造的 window 探针面会产生 **5 窗口 × 5 口径 = 25 个比较**
（`logs/tmp/_mc4/probe_window_20261106`）—— 这正是未校正就会出假阳性的形状：
α=0.05 下 25 次独立比较，至少一次假阳性的概率 = 1−0.95²⁵ = **72%**。

## 口径

- **族 = 一次判决里同时被检验的那一组假设**。⛔ 不是「所有跑过的比较」——
  事后把多次实验合并成一个族会**放宽**判据；反过来把 25 个比较拆成 25 个族
  （α=0.05 各判各的）就是不做校正。族必须在**看结果之前**由判据文件点名。
- Holm 是**逐步下降**（step-down）：排序后第 k 小的 p 与 α/(m−k+1) 比，
  一旦某个不显著，**其后全部不显著**（保证 FWER ≤ α，且比 Bonferroni 均匀地更有力）。
- `p_adj` 取**单调化**后的值（`max(前一项, 本项)`），所以「p_adj < α ⟺ 拒绝」永远成立。
"""
from __future__ import annotations

import argparse
import sys


def holm(pvals: list[float]) -> list[float]:
    """返回与输入**同序**的校正 p 值。"""
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    run = 0.0
    for k, i in enumerate(order):                 # k 从 0 数，第 k+1 小
        v = min(1.0, (m - k) * pvals[i])          # 乘 m−k = 除以 α/(m−k)
        run = max(run, v)                         # 单调化：step-down 的 p_adj 不减
        adj[i] = run
    return adj


def selftest() -> int:
    ok = True
    # 正例：教科书算例 [0.01, 0.04, 0.03] ⇒ 排序 .01/.03/.04，m=3
    #   .01×3=.03 · .03×2=.06 · .04×1=.04→max(.06,.04)=.06
    got = holm([0.01, 0.04, 0.03])
    want = [0.03, 0.06, 0.06]
    a = all(abs(x - y) < 1e-12 for x, y in zip(got, want))
    print("正例 holm([.01,.04,.03]) = %s  期望 %s  ⇒ %s" % (
        [round(x, 4) for x in got], want, "✓" if a else "⛔"))
    ok &= a

    # 反例1：**不做校正**的版本必须与它不同（否则这条断言恒真）
    naive = [0.01, 0.04, 0.03]
    b = got != naive
    print("反例1 校正后 ≠ 原始 p ⇒ %s" % ("✓" if b else "⛔ 恒真：校正没生效"))
    ok &= b

    # 反例2：单调性。给一组乱序，p_adj 沿排序必须不减
    p = [0.5, 0.001, 0.49, 0.002]
    adj = holm(p)
    s = [adj[i] for i in sorted(range(len(p)), key=lambda i: p[i])]
    c = all(s[i] <= s[i + 1] + 1e-12 for i in range(len(s) - 1))
    print("反例2 单调化（排序后 p_adj 不减）%s ⇒ %s" % (s, "✓" if c else "⛔"))
    ok &= c

    # 反例3：「p_adj < α ⟺ 拒绝」必须成立（用同一组数据两次口径比）
    alpha = 0.05
    rej_adj = [i for i, x in enumerate(adj) if x < alpha]
    rej_manual = []
    order = sorted(range(len(p)), key=lambda i: p[i])
    for k, i in enumerate(order):
        if p[i] < alpha / (len(p) - k):
            rej_manual.append(i)
        else:
            break
    d = sorted(rej_adj) == sorted(rej_manual)
    print("反例3 p_adj<α 的集合 == 逐步下降判的集合 %s ⇒ %s" % (
        sorted(rej_manual), "✓" if d else "⛔"))
    ok &= d

    print("⇒ %s" % ("全绿" if ok else "⛔ 有红"))
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pairs", nargs="*", help="name=p 形式")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.pairs:
        ap.print_help()
        return 2
    names, ps = [], []
    for kv in a.pairs:
        if "=" not in kv:
            print("⛔ 不是 name=p 形式：%s" % kv)
            return 2
        n, v = kv.split("=", 1)
        names.append(n)
        ps.append(float(v))
    adj = holm(ps)
    w = max(len(n) for n in names)
    print("%-*s %10s %10s  %s" % (w, "假设", "p", "p_adj", "α=%.3g 下拒绝" % a.alpha))
    for n, p, q in zip(names, ps, adj):
        print("%-*s %10.4g %10.4g  %s" % (w, n, p, q, "是" if q < a.alpha else "否"))
    print("族 = %d 个假设（⚠ 族必须事先由判据文件点名，⛔ 不许事后并/拆）" % len(ps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
