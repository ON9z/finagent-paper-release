#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把待裁决清单 `.md` 渲染成**可读的 `.txt`**（用户 2026-09-26 要求）。

⚠ 用户原话：「待裁决的问题能不能给文件路径啊，给我个 **txt 版本**，
  **md 版本我看会有一堆 `**`**」 ⇒ ⭐ 所以本工具的**唯一硬要求**：
  输出里 **`**` 出现 0 次**（⛔ 不只是「少」，是**零**），且 `<br>` 换行成真换行。

⭐ 为什么是**派生**而不是手写：⚠ 手抄的清单**必然漂移**（本仓：
  「人手维护的数必然腐烂 ⇒ 写命令别写数字」）⇒ ⭐ 这个脚本**读那个 .md**，
  ⛔ 不复制它的内容。

⚠ 用法：
    python scripts/pending_decisions_txt.py docs/pending-decisions-20260926.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def strip_markup(s: str) -> str:
    """去掉 markdown 的强调/代码/链接标记 ⇒ ⭐ 目标：`**` 出现 **0** 次。"""
    s = s.replace("<br>", "\n")
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s, flags=re.S)   # ⚠ 先双星，再单星
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"\1", s, flags=re.S)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s.strip()


def render(md_path: Path) -> str:
    """⚠ 只把**裁决表**渲染成条目 —— ⛔ 别的表（如 §0 的「级别定义」表）当普通文本。

    ⚠⚠ 我第一版**没有**这道区分 ⇒ 它把级别定义表的每一行也编成了 `[01] 级别` / `[02] L0`
    ⇒ ⭐ **假条目**（用户会以为有 29 条要裁，其实里面混着定义行）。
    ⇒ ⭐ 判据 = **看那张表的表头**：只有表头是「`#` · 问题 · 我的推荐」的才算裁决表。
    （本仓：形状法挡不住「换个写法」，但挡得住「把定义表当裁决表」这一类。）
    """
    lines = md_path.read_text(encoding="utf-8").split("\n")
    out: list[str] = []
    n = 0
    in_decision_table = False
    for ln in lines:
        s = ln.rstrip()
        if s.startswith("|") and s.count("|") >= 3:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue                                  # 分隔行
            if cells[0] in ("#", ""):
                # ⭐ 表头 ⇒ 用**它**决定这表是不是裁决表
                in_decision_table = (len(cells) >= 3 and "问题" in cells[1]
                                     and "推荐" in " ".join(cells[2:]))
                continue
            if not in_decision_table:
                continue                                  # ⛔ 定义表之类的，不编条目
            n += 1
            head = strip_markup(cells[0])
            out.append("")
            out.append("=" * 74)
            out.append("[%02d] %s" % (n, head))
            out.append("=" * 74)
            for label, cell in zip(("问题", "我的推荐", "回滚 / 验证"), cells[1:]):
                if not cell:
                    continue
                body = strip_markup(cell)
                out.append("  %s:" % label)
                for b in body.split("\n"):
                    out.append("    " + b)
        else:
            # ⚠ 离开表格 ⇒ 结束「裁决表」状态（⛔ 别让上一张表的表头管住下一张）
            in_decision_table = False
            if s.startswith("#"):
                out.append("")
                out.append(strip_markup(s))
            elif s.startswith(">"):
                out.append("  " + strip_markup(s.lstrip("> ")))
            elif s.strip():
                out.append(strip_markup(s))
    return "\n".join(out).lstrip("\n") + "\n"


def main(argv: list[str]) -> int:
    src = Path(argv[1]) if len(argv) > 1 else Path("docs/pending-decisions-20260926.md")
    if not src.exists():
        print("⛔ 找不到 %s" % src)
        return 1
    txt = render(src)
    # ⭐ 本工具唯一的硬判据：`**` 必须为 **0**
    n_star = txt.count("**")
    if n_star:
        print("⛔ 输出里还有 %d 处 `**` ⇒ 渲染没做干净（⭐ 这是本工具存在的理由）" % n_star)
        return 2
    dst = src.with_suffix(".txt")
    dst.write_text(txt, encoding="utf-8")
    # ⚠ 计数 = **数条目行本身**，⛔ 不是数分隔线（⚠ 我第一版数 `====` 对数 ⇒ 它把
    #   定义表也算进去了 ⇒ **自报的数是错的**。本仓：能直接量就别用代理量）。
    n_items = len([l for l in txt.split("\n") if re.match(r"^\[\d+\] ", l)])
    print("✅ %s ⇒ %s" % (src, dst))
    print("   条目 %d 个 · %d 行 · `**` 出现 %d 次 ✅" % (n_items, txt.count("\n"), n_star))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
