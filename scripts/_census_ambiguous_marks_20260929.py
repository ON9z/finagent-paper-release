# -*- coding: utf-8 -*-
"""普查「完成类首标记 + 待办词」的歧义行 —— ⚠⚠ **本文件已【订正过一次】，底下记着为什么。**

## ⚠⚠ 订正记录（⚠ 订正的是**我自己**的错判据 + 一次「重造已有的轮子」）
⭐ **第一版**用的是「首标记 ∈ 完成类 **且格内【子串出现】** 待办词」⇒ 报出 **146 条**。
⛔ **那是假数（120 条误报）**，两个原因：
  · ⚠ **判据形状错**：格是**自然语言**，`✅ 只 #72 未做（纯接线缺口）` 里的「未做」是**叙述**；
    `✅ 关闭…此前本行写「⏳ 待办」` 里的「待办」是**引述历史** ⇒ ⛔ 子串出现 ≠ 这条是待办 ✓
    ⭐ **而本仓明文判据就是「读首标记」** —— ⚠ 且**我这轮刚修过同一种病**（把 `check_pending` 的
    子串匹配改成首字符）⇒ ⚠ **我在修它的同一轮里，用同一个坏判据报了 146 条** ✓
  · ⚠⚠ **更贵的那个错：这个域【早就有工具】** —— `backlog_status.creates_ambiguous_head` /
    `PENDING_AFTER_DONE_MARK`（**共享的单一来源**）+ `tests/test_ledger_status_marks_are_ambiguous.py`
    （⭐ 里面写着**基线 26**、基线的三次演进、以及**下界断言**）⇒ ⛔ **我该先找它，而不是先写脚本** ✓
    ⭐ 本仓记忆 `work-style-list-domain-files-before-grep` 逐字：「**进任何域之前，先列出它的名字**」✓

## ⭐ 正确用法（⚠ 本版：**只调权威判据，⛔ 不自编**）
    python -X utf8 scripts/_census_ambiguous_marks_20260929.py
  ⚠ 只读，⛔ 不改任何判决（⭐ 账本自己声明过：**逐条歧义 · 清零 = 逐条改判决 = 决定**）
"""
from __future__ import annotations

import sys

sys.path.insert(0, "scripts")
import backlog_status as bs                                  # noqa: E402


def main() -> int:
    d = bs.parse()
    rows = [it for s in d["sections"] for it in s["items"]
            if bs.creates_ambiguous_head(bs._clean(str(it.get("status", ""))))]
    print("=" * 72)
    print("⭐ 歧义行普查（⚠ 判据 = 权威 `backlog_status.creates_ambiguous_head`，⛔ 不自编）")
    print("=" * 72)
    print("  ⭐ 当前 = **%d 行**（⚠ 闸 `tests/test_ledger_status_marks_are_ambiguous.py` 的基线 = 26）"
          % len(rows))
    for it in rows:
        print("     %-7s %.70s" % (str(it["id"]), str(it.get("status", "")).replace("<br>", " | ")))
    print()
    print("  ⚠ 本器**只报不改** —— ⭐ 账本自己声明：这一族**逐条歧义**（有的尾巴写着「✅ 已收口…」"
          "⇒ 首标记是对的；有的逐字「待裁 A 还是 B」⇒ 首标记错了）⇒ **清零 = 逐条改判决 = 决定** ✓")
    if not rows:
        print("  ⛔ **0 行** ⇒ ⚠ 先核判据是否失效（⛔ 别读成「问题解决了」）")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
