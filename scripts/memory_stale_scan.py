# -*- coding: utf-8 -*-
"""记忆库**陈旧待办**扫描器（账本 `A45` 的修法 ③）—— ⛔ 只读，⛔ 不改任何记忆。

## 为什么要它（⭐ 引自 `A45` 自己的两段话）

> 「⚠ **危险方向不是"丢"而是"陈旧的还在说话"** —— 一个 23 天前的待办清单会让我
> **去追一件早已做完的事**（本会话已实测：那份 5 条待办里 **2 条已完成 / 1 条已被改判**）」
> 「⇒ **准则 13 的标准形状**：只做准入、没有回收的守卫会**单调累积**，
> 而它**每一秒都看起来在工作**」

## ⚠⚠ 判据的形状（⭐ 本条的订正已经把它对错说清了）

⭐ `A45` 的订正逐字：「⚠ **判据不能只数『标题带待办词』的文件数**
（**改标题即可满足 ⇒ 可被优化掉的阈值**）；⭐ **改成数『正文里仍未勾掉的清单项』**」✓
⇒ ⭐ **本扫描器的判据 = `- [ ]`（未勾）的条数**，⛔ **不看标题** ✓

## ⛔ 它不做什么（⚠ 与本条的修法 ① 划清）

⛔ **不改任何记忆文件** · ⛔ **不删任何东西** · ⛔ **不写 archive/** ✓
⭐ 修法 ①（替代链：新快照生成时自动标注旧的「已替代」并移入 `archive/`）**是另一个决定** ——
⚠ 它要动**记忆的写入路径**，⛔ 不在本脚本里顺手做 ✓

用法：
    python -X utf8 scripts/memory_stale_scan.py            # 打表
    python -X utf8 scripts/memory_stale_scan.py --top 20   # 只看最陈旧的 20 份
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

MEM = pathlib.Path("C:/Users/<USER>/.claude/projects/C--Users-<USER>/memory")
# ⭐ 判据（订正版）：**未勾掉的清单项** —— ⛔ 不是标题里的「待办」二字 ✓
UNCHECKED = re.compile(r"^\s*[-*+]\s*\[ \]\s*(.+)$", re.M)
CHECKED = re.compile(r"^\s*[-*+]\s*\[[xX]\]\s*(.+)$", re.M)
# ⚠ 下界（⭐ 本仓明训：一个「数出来的」闸必须断言下界，否则它塌到 0 也全绿）
MIN_FILES = 100
MIN_UNCHECKED = 1


def scan(mem: pathlib.Path) -> list[dict]:
    out = []
    for p in sorted(mem.glob("*.md")):
        if p.name.startswith("MEMORY"):
            continue
        try:
            t = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        un = UNCHECKED.findall(t)
        ck = CHECKED.findall(t)
        if not un:
            continue
        out.append({"name": p.name, "unchecked": len(un), "checked": len(ck),
                    "first": un[0].strip()[:70],
                    "mtime": int(p.stat().st_mtime)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=20)
    a = ap.parse_args()
    if not MEM.is_dir():
        print("⛔ 记忆目录不存在：%s" % MEM, file=sys.stderr)
        return 2
    rows = scan(MEM)
    n_files = len(list(MEM.glob("*.md")))
    print("=" * 72)
    print("🧹 记忆库陈旧待办扫描（⭐ 判据 = **未勾掉的清单项**，⛔ 不看标题）")
    print("=" * 72)
    print("  记忆文件总数 = %d · **含未勾清单项的 = %d**（%.1f%%）"
          % (n_files, len(rows), 100.0 * len(rows) / max(n_files, 1)))
    # ⭐ 下界断言：⚠ 「没跑到」≠「通过」
    if n_files < MIN_FILES:
        print("  ⛔ 只扫到 %d 个记忆文件（下界 %d）⇒ **这是读失败，⛔ 不是「没有陈旧待办」**"
              % (n_files, MIN_FILES))
        return 2
    if rows and sum(r["unchecked"] for r in rows) < MIN_UNCHECKED:
        print("  ⛔ 未勾项合计塌到下界以下 ⇒ ⛔ 同上，**不许当通过**")
        return 2
    print()
    print("  %-46s %-8s %-8s %s" % ("文件", "未勾", "已勾", "第一条未勾"))
    for r in sorted(rows, key=lambda z: -z["unchecked"])[:a.top]:
        print("  %-46s %-8d %-8d %s" % (r["name"][:46], r["unchecked"], r["checked"], r["first"]))
    print()
    print("  ⛔ 本扫描器**只报不改** —— ⭐ 修法 ①（替代链：标注「已替代」并移入 archive/）")
    print("     要动**记忆的写入路径**，⚠ 那是另一个决定（`A45` 判据待裁）⇒ ⛔ 不在本脚本里顺手做 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
