# -*- coding: utf-8 -*-
"""把新写的 3 个英文准则里的 `Criterion:` 改回**机器接口** `判据：`。

## ⚠ 为什么（⚠ 又是准则 #19）
⭐ `install/core.py:311` 逐字：**「`判据：` 是【机器接口】，两种语言都不译
（译了会让所有条目变成"缺判据行"）」** ⇒ ⭐ **我没读这行就按英文习惯写了 `Criterion:`** ✓
⚠ 而 selfcheck **当场抓到**（`[1] English：31 条，其中 3 条缺「判据：」`）✓
"""
from __future__ import annotations

import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
D = pathlib.Path("D:/opensource-agent-lessons/guidelines/en")
FILES = ["29-a-criterion-must-not-be-coarser-than-the-fact.md",
         "30-optimization-has-no-done-only-stop.md",
         "31-output-must-not-enter-its-own-scan.md"]


def main() -> int:
    total = 0
    for name in FILES:
        p = D / name
        s = p.read_text(encoding="utf-8")
        n = s.count("Criterion:")
        m = s.count("Criterion (for the next person):")
        if n == 0:
            print("  ⚠ %s 里没有 `Criterion:`（⚠ 可能已改过）" % name); continue
        s2 = s.replace("Criterion (for the next person):", "判据（写给下一个人）：")
        s2 = s2.replace("Criterion:", "判据：")
        p.write_text(s2, encoding="utf-8")
        total += n + m
        print("  ✅ %-52s 改 %d 处（其中「写给下一个人」%d）" % (name, n + m, m))
    print("\n  ⭐ 共改 %d 处" % total)
    # ⚠ 复核：3 个文件都**必须**有「判据：」在行首
    bad = [n for n in FILES
           if not any(ln.startswith("判据：") for ln in (D / n).read_text(encoding="utf-8").splitlines())]
    print("  ⚠ 仍缺行首 `判据：` 的：%s" % (bad or "无 ✓"))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
