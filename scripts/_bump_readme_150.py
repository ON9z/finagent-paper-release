# -*- coding: utf-8 -*-
"""把开源件 README 的三语数字与版本对齐到 **1.5.0 / 31 条**（⚠ 每处断言命中数）。

## ⚠ 为什么用脚本而不是逐条 Edit
⭐ 要改 **7 处**、分散在 418 行里 ⇒ ⚠ 逐条读+改要 12 次调用；
⭐ 而脚本**每处都断言命中数**（⛔ 0 或 >1 都停手）⇒ ⭐ **比人手更稳** ✓
⚠ 文本进 `.py`，⛔ 不进 shell（本仓硬规矩）。

## ⚠ 顺带修一处【已存在的腐烂】
⭐ 实测：EN 与简体写 **19 guidelines**，⚠ **繁體两处还停在 `14 條`** —— ⚠ 而实际是 **28** ✓
⇒ ⭐ **selfcheck 不查散文里的数字**（它查 CHANGELOG / VERSION / 钩子清单 / 中英条目集合）
  ⇒ ⚠ 这正是「写在散文里的数没人查，必然腐烂」✓
"""
from __future__ import annotations

import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
README = pathlib.Path("D:/opensource-agent-lessons/README.md")

# ⚠ (旧串, 新串, 期望命中数)
EDITS = [
    ("Current: `v1.4.0`.", "Current: `v1.5.0`.", 1),
    ("当前 `v1.4.0`。", "当前 `v1.5.0`。", 1),
    ("目前 `v1.4.0`。", "目前 `v1.5.0`。", 1),
    ("`install/`：19 条准则", "`install/`：31 条准则", 1),
    ("把 19 条工程准则装进你的 Agent 配置", "把 31 条工程准则装进你的 Agent 配置", 1),
    ("`install/`：14 條準則", "`install/`：31 條準則", 1),          # ⚠ 繁體落后
    ("把 14 條工程準則裝進你的 Agent 設定", "把 31 條工程準則裝進你的 Agent 設定", 1),  # ⚠ 繁體落后
]


def main() -> int:
    s = README.read_text(encoding="utf-8")
    bad = 0
    for old, new, want in EDITS:
        n = s.count(old)
        if n != want:
            print("  ⛔ 拒绝：%r 命中 %d（期望 %d）⇒ ⚠ 停手，先看现状" % (old[:40], n, want))
            bad += 1
            continue
        s = s.replace(old, new)
        print("  ✅ %s → %s" % (old[:38], new[:38]))
    if bad:
        print("\n  ⛔ 有 %d 处未达预期 ⇒ ⛔ **一个字都不写**" % bad)
        return 2
    README.write_text(s, encoding="utf-8")
    print("\n  ⭐ 已写 %s（%d 字节）" % (README.name, len(README.read_bytes())))
    left = [x for x in ("19 条", "14 條", "v1.4.0") if x in s]
    print("  ⚠ 残留旧值：%s" % (left or "无 ✓"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
