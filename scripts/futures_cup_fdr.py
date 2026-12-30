# -*- coding: utf-8 -*-
"""⭐ 对置换结果做 **FDR (Benjamini-Hochberg)** 校正 —— ⚠ Bonferroni 在这里过严。

## 为什么（⚠ 我自己的判断要被检验）
置换检验实测：**54 个格子 · `p<0.05` 的 15 个**（⚠ 纯运气期望 2.7 个）✓
⚠ 但 **Bonferroni 阈值 = 0.05/54 = 0.00093** ⇒ **0 个过** ✓
⭐ **问题**：54 个格子 = **9 族 × 6 个持有期**，⚠ 而**同一族的相邻持有期高度相关**
（⚠ `H=20` 与 `H=60` 重叠）⇒ ⭐ **有效独立检验数 ≪ 54** ⇒
⛔ **Bonferroni 假设独立 ⇒ 在这里过严** ✓
⇒ ⭐ **正解 = FDR**（⚠ 控制"错误发现比例"，⛔ 不控制"任一次错误"）✓

## 判据（⚠ 写死）
- ⭐ **BH-FDR 在 q=0.05 下显著的格子** ⇒ ⭐ **这些才算"有证据"** ✓
- ⚠ 并**报重叠窗的警告**（⚠ 见边界③）✓
"""
from __future__ import annotations

import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SRC = pathlib.Path(r"C:/Users/<USER>\finagent\logs\tmp\perm3.txt")


def main() -> int:
    if not SRC.exists():
        print("⛔ 缺 %s（先跑 futures_cup_permutation.py --perm 200）" % SRC.name)
        return 2
    txt = SRC.read_text(encoding="utf-8", errors="replace")
    # ⚠ 解析：行形如 "  rev_5    +0.01418% ... **0.386** ✅"
    rows = []
    cur_h = None
    for line in txt.splitlines():
        m = re.search(r"H=(\d+)（", line)
        if m:
            cur_h = int(m.group(1))
            continue
        # ⚠ 去掉多余空格后匹配 族 名 + 三个 % 数 + **p**
        m = re.match(r"\s*([a-z0-9_]+)\s+([+-][\d.]+)%\s+([+-][\d.]+)%\s+([\d.]+)%\s+\*\*([\d.]+)\*\*",
                     line)
        if m and cur_h is not None:
            rows.append({"fam": m.group(1), "h": cur_h, "obs": float(m.group(2)),
                         "p": float(m.group(5))})
    print("⭐ FDR (Benjamini-Hochberg) 校正")
    print("═" * 84)
    if not rows:
        print("⛔ 没解析到行（⚠ 格式可能变了）")
        return 3
    print("  解析到 **%d** 个格子" % len(rows))
    n = len(rows)
    srt = sorted(rows, key=lambda r: r["p"])
    q = 0.05
    # ⭐ BH：从大到小找最大的满足 p ≤ q·i/n
    kmax = 0
    for i, r in enumerate(srt, start=1):
        if r["p"] <= q * i / n:
            kmax = i
    print("  ⭐ BH-FDR q=0.05 ⇒ **前 %d 个**显著（⚠ 阈值 = q·i/n）" % kmax)
    print()
    print("  %-12s %-6s %12s %10s %10s %s" % ("族", "H", "日均", "p", "BH 阈值", "判定"))
    print("  " + "─" * 70)
    for i, r in enumerate(srt, start=1):
        thr = q * i / n
        verdict = "⭐ **显著**" if i <= kmax else "⛔ 不显著"
        print("  %-12s %-6d %+11.5f%% %10.4f %10.5f %s"
              % (r["fam"], r["h"], r["obs"] * 100, r["p"], thr, verdict))
    print()
    if kmax == 0:
        print("  ⛔ **FDR 校正后 0 个显著** ⇒ ⭐ 54 个格子里的 15 个 p<0.05")
        print("     **不能用来说明任何族有选品能力** ✓")
    else:
        sig = srt[:kmax]
        fams = sorted({r["fam"] for r in sig})
        hs = sorted({r["h"] for r in sig})
        print("  ⭐ **FDR 后仍显著的族**：%s" % " · ".join(fams))
        print("  ⭐ 涉及的持有期：%s" % hs)
        print("  ⚠ 且**全部为正**? %s" % ("✅ 是" if all(r["obs"] > 0 for r in sig) else "⛔ 否"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⭐ **BH 假设检验间独立或正相关** —— ⚠ 同族相邻持有期**正相关** ⇒ ⭐ 前提尚可 ✓")
    print("     ② ⚠ **重叠窗**：`H=60` 用 60 日收益**每日重叠** ⇒ ⚠ 观测不独立")
    print("        ⇒ ⭐ 这些 p 值**偏乐观**（⚠ 置换只打乱横截面，⛔ 未处理时间重叠）✓")
    print("     ③ ⛔ 本器**只做校正，不挑最好** ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
