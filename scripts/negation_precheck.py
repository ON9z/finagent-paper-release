# -*- coding: utf-8 -*-
"""**下断言之前**：把那个对象原文里的【否定性声明】全部打出来。

## 为什么有它（2026-09-26 实测：一天内同族栽 **5 次**）

本节不是新准则 —— 本仓早有「**先读工件自己声明的规矩**」这一条，**我读了，还是栽**。
⭐ 因为「读」的形态是**打一个标记**（本仓缺陷闸门要的就是「设计文档已查」四个字），
⚠ 而**我写了 N 次标记，5 次全栽**。⇒ 结论：**要的不是态度，是一条能跑的命令。**

### 那 5 次（每次都是「我以为读过了」）

| # | 我的断言 | 对象自己怎么写的 | 我漏在哪 |
|---|---|---|---|
| 1 | 「重复登记该合并」 | 账本逐字「**⛔ 不合并**」 | 读了相邻行，没读那一句 |
| 2 | 「7 组条目矛盾待裁」 | 是**正常聚类**（概括↔细节 / 同根因） | 只看了分片的**标签** |
| 3 | 「`_is_done` 规则④是残留的洞」 | docstring **首行**写「先看首标记，**再看旧口径**」 | **读了函数体，没读它上面 35 行的 docstring** |
| 4 | 「`N1b` 只记数、不写库」 | 代码**早已落地** | 按了**旧行号**（⚠ 读的是死资金止损那一段） |
| 5 | 「`W38` 不是 completed」 | **格尾**写着裁决与执行 | **只读了前 160 字** |

⭐ **共同形状**：我从**外部标签**（分片的 class · 一个 id · 一段摘要 · 一个旧行号）出发，
⚠ 而答案在**对象自己文本里、我没读到的那个位置**。

## 用法

    python scripts/negation_precheck.py --text "要断言的那段原文"
    python scripts/negation_precheck.py --file docs/backlog-master-20260917.md --grep "E2"
    python scripts/negation_precheck.py --file src/agent/trading_daemon.py --grep "_log_gate_rejection"

⭐ 命中 ⇒ **⛔ 停手，先把命中那几句读完再下断言。**
⚠ 零命中 **≠** 可以断言（它只挡「对象明写过相反的话」这一种错，不是万能闸）。
"""
from __future__ import annotations

import argparse
import io
import os
import re
import sys

# 「否定我」的词族 —— ⛔ 不是通用关键词表，是**针对「我要下判断」这个动作**的
NEGATIONS = [
    # 声明「这是有意的」
    "不合并", "非取代", "按设计", "有意", "设计如此", "设计使然", "故意", "刻意",
    "record-only", "record_only", "只登记", "不立项", "记录性", "仅登记", "留底",
    # 声明「这是已知的/预期内的」
    "已知", "局限", "限制", "暂无", "暂时", "待", "无对象", "不适用",
    # 声明「已完成 / 前提已变」
    "已修", "已改", "已落", "已完成", "已裁", "已处置", "前提已变", "已过时",
    # 声明「别动 / 不动」
    "别动", "不要改", "⛔ 不", "⛔ 未", "不改变", "只增加可见性",
    # 反向证据的常见外形
    # ⚠⚠ **2026-09-26 收窄**：初版这里放了 `但` / `例外` / `边界` 这类**高频虚词**，
    #   实测扫 `backup_data.py` 命中 7 处、其中 `[但]` 就占 2 处 —— ⚠ **噪声压过信号**。
    #   ⚠ 本仓有明确教训：「**信噪比低的检测器会训练出『先解释掉再说』的习惯，那是不可逆的**」
    #   ⇒ ⭐ **改成【有指向的具体词】**（⛔ 不用「但」这种在任何中文文本里都必然出现的词）。
    "残留", "未核", "未复核", "待另核", "⚠ 然而", "⚠ 但", "即便", "即使",
    # ⚠⚠ **2026-09-26 喂靶补**：第一次建表时上面这些词【挡不住我今天栽的第 3 次】。
    #   那次的对象 `scripts/backlog_status.py:117` 首行逐字
    #   「⚠ **2026-09-24 修：先看首标记，再看旧口径（子串 + DONE 优先）。**」
    #   ⚠ 而「旧口径」【不在】上面的表里 ⇒ 直接喂那一行是**零命中**。
    #   ⭐ 补下面这族：「声明【还有一层/旧的/之前的】逻辑」。
    "旧口径", "旧实现", "旧版", "此前", "原有", "原文", "上层", "外层", "外面还",
]

_CMT = re.compile(r"^\s*(#|//|--|;)")


def scan(text: str, label: str = "") -> list[tuple[str, str]]:
    """返回 [(命中词, 那一行的 200 字窗口), ...]"""
    out = []
    lines = text.split("\n")
    for n, ln in enumerate(lines, 1):
        for w in NEGATIONS:
            if w in ln:
                i = ln.find(w)
                out.append((w, "行%d: …%s…" % (n, ln[max(0, i - 40): i + 120].strip())))
                break          # 一行只报一次，⛔ 不刷屏
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", help="直接给一段原文")
    ap.add_argument("--file", help="给一个文件路径")
    ap.add_argument("--grep", help="配 --file：只看【包含这个词】的行（± 上下文行）")
    ap.add_argument("--ctx", type=int, default=0, help="--grep 时额外带前后 N 行")
    a = ap.parse_args()

    if a.text:
        src, label = a.text, "(--text)"
    elif a.file:
        if not os.path.exists(a.file):
            print("⛔ 文件不存在: %s" % a.file); return 2
        raw = io.open(a.file, encoding="utf-8", errors="replace").read()
        if a.grep:
            keep = []
            L = raw.split("\n")
            hit = [i for i, ln in enumerate(L) if a.grep in ln]
            if not hit:
                print("⚠ --grep %r 在该文件里 **零命中** —— ⚠ 换通路再确认一次（准则 07）" % a.grep)
                return 1
            for i in hit:
                lo = max(0, i - a.ctx); hi = min(len(L), i + a.ctx + 1)
                keep.append("\n".join(L[lo:hi]))
            raw = "\n".join(keep)
        src, label = raw, "%s%s" % (a.file, (" --grep " + a.grep) if a.grep else "")
    else:
        ap.print_help(); return 2

    hits = scan(src, label)
    print("=" * 72)
    print("反向关键词预检 —— %s" % label)
    print("=" * 72)
    # ⚠ **2026-09-26 加的第二道**：关键词挡不住「只读了一段」这种错（今天第 3、5 次都是它）。
    #   ⇒ 打印**扫描规模**，让我自己对照「我断言时读的量」是否等于「对象的全量」。
    _all = a.text or (io.open(a.file, encoding="utf-8", errors="replace").read() if a.file else "")
    print("  扫描规模: %d 字符 / %d 行   %s" % (
        len(src), src.count("\n") + 1,
        ("⚠ **这是 --grep 过滤后的一段** —— 对象全量 = %d 字符。⛔ 别把这一段当全文。"
         % len(_all)) if (a.grep and len(_all) > len(src)) else
        ("✅ 这是对象全量" if not a.grep else "")))
    print()
    if not hits:
        print("  零命中。")
        print("  ⚠ **零命中 ≠ 可以断言** —— 本闸只挡「对象明写过相反的话」这一种错。")
        print("  ⚠ 另请自问：我读的是【全文】还是【一段】？我引用的【行号】是不是旧的？（今天 5 次里 2 次栽在这里）")
        return 0
    print("  命中 %d 处 —— ⛔ **先读完这些，再下断言**：\n" % len(hits))
    seen = set()
    for w, s in hits:
        if s in seen: continue
        seen.add(s)
        print("   · [%s] %s" % (w, s[:170]))
    print("\n  ⚠ 提示：命中里若有「已修/已完成/已裁/前提已变」⇒ 你的断言可能是 **stale**；")
    print("     若有「不合并/按设计/只登记/记录性」⇒ 可能是 **设计如此**，⛔ 不要报成缺陷。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
