# -*- coding: utf-8 -*-
"""Z149 · 修 `_z148` 在 #14 状态格里留下的**词重复**：`| 转述 **转述（…）** |`。

## 为什么会这样
`_z148` 用 `old14[:-2] + " **转述（…）** |"` —— 它把**旧格内容原样保留**再追加一句，
而旧格的原文就是「转述」⇒ 读起来是「转述 **转述（现在跑不了）** 」。⛔ 这不是渲染问题，
是**同一格写了两遍同一个判断**（准则：不要在格内重复表达同一状态）。

## 改什么
只把 `| 转述 **转述（⛔ 现在跑不了，见下方 14 注）** |` → `| **转述（⛔ 现在跑不了，见下方 14 注）** |`。
⛔ 不动别的行、不动阈值、不动注释。分类口径不变（仍含「转述」不含「实测」）。

## 闸
① 目标串恰好 1 处（幂等：已修过 ⇒ 目标串 0 处，直接退出 0）。② 分类闭合 28。③ 孤立 LF 不变。
"""
from __future__ import annotations
import importlib.util, os, pathlib, sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
OLD = "| 转述 **转述（⛔ 现在跑不了，见下方 14 注）** |"
NEW = "| **转述（⛔ 现在跑不了，见下方 14 注）** |"


def main() -> int:
    s = importlib.util.spec_from_file_location(
        "z146", SRC / "_z146_appendixA_cost_fix_20261103.py")
    z = importlib.util.module_from_spec(s); s.loader.exec_module(z)

    t = PAPER.read_bytes().decode("utf-8")
    n = t.count(OLD)
    if n == 0:
        print("✅ 目标串 0 处 ⇒ 已修过，幂等退出"); return 0
    if n != 1:
        print("⛔ 闸① 目标串命中 %d 次 ≠ 1" % n); return 2

    new = t.replace(OLD, NEW, 1)
    lines = new.split("\r\n")
    measured, relay = z.classify(lines)                                      # ── 闸②
    if len(measured) + len(relay) != 28 or "14" in measured:
        print("⛔ 闸② 分类异常：实测 %r / 转述 %r" % (measured, relay)); return 2

    lone0 = t.count("\n") - t.count("\r\n"); lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸③
        print("⛔ 闸③ 孤立 LF %d → %d" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp"); tmp.write_bytes(new.encode("utf-8")); os.replace(tmp, PAPER)
    print("→ #14 状态格去重：%d → %d B · 实测 %d + 转述 %d"
          % (len(b0), PAPER.stat().st_size, len(measured), len(relay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
