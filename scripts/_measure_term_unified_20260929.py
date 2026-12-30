# -*- coding: utf-8 -*-
"""量：**术语统一之后**（待办 = 未收口 = 待处理），未收口会变成几。

## ⚠ 用户 2026-09-29 逐字
⭐ **「待办、未收口、待处理等以后同一概念」** ⇒ ⭐ 这是一次**口径统一** ✓
⚠ 而它的**直接后果**：⭐ **首标记是完成类、而文字说「待办/待做/待裁/待核」的那些行，
不再能被算作「已收口」** —— ⚠ 因为**它们的文字在说自己是待办** ✓

⚠ 只读，⛔ 不改任何判决（⚠ 口径变更是一个**决定**，⭐ 本脚本只给数）。
"""
from __future__ import annotations

import sys

sys.path.insert(0, "scripts")
import backlog_status as bs                                  # noqa: E402


def main() -> int:
    d = bs.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    cur = [it for it in items if not it["done"]]
    amb = [it for it in items
           if bs.creates_ambiguous_head(bs._clean(str(it.get("status", ""))))]
    amb_done = [it for it in amb if it["done"]]
    amb_open = [it for it in amb if not it["done"]]

    print("=" * 74)
    print("⭐ 口径统一（待办 = 未收口 = 待处理）后会变成几")
    print("=" * 74)
    print("  ① 当前未收口（账本口径）          = **%d**" % len(cur))
    print("  ② 其中【文字在说自己是待办】的     = **%d**  ← ⭐ 真正该并进来的" % len(amb_open))
    print("      （⚠ 它们本就已算未收口；口径统一**只影响下面的 ③**）")
    print("  ③ **首标记是完成类、文字却说待办**  = **%d**  ← ⭐ 口径统一后**新增**的" % len(amb_done))
    print("  ⇒ ⭐ **统一后 = ① + ③ = %d**" % (len(cur) + len(amb_done)))
    print()
    print("  ⚠ ③ 的明细（前 12）：")
    for it in amb_done[:12]:
        print("     %-7s %.64s" % (str(it["id"]), str(it.get("status", "")).replace("<br>", " | ")))
    print()
    print("  ⭐ 判据（⚠ 与今天开源的准则 29 同源）：")
    print("     · 判据单位 =「首标记」  vs  事实单位 =「这一行想说什么」")
    print("     · ⚠ 两者不等 ⇒ ⭐ **只报候选，⛔ 不直接改判决**")
    print("     · ⚠ 账本自己声明过：这一族**逐条歧义**（有的尾巴写着「✅ 已收口…」⇒ 首标记是对的）")
    print("       ⇒ ⭐ **清零 = 逐条改判决 = 一个决定** ⇒ ⛔ 归用户 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
