# -*- coding: utf-8 -*-
"""清单闸门 —— 从用户消息里**提取编号项**，逼我逐条打钩。

存在理由（2026-09-18，用户连续两次抓出遗漏）:
  用户在**同一条消息**里列了 27 项（编号 1-14 + 1-13），我只答了 **12 项**，**漏 9 项**。
  用户再问「你还没完成！你有遗漏！？」，我重数才发现漏 9 项 —— **而这次我又只答了一部分**。

  根因（三条，全部指向同一个缺失的动作）:
    ① 我按「**我刚做的**」组织回复，不按「**他问的清单**」—— 没做的项**不进视野**
    ② 长清单时，处理前几项就进入「写作模式」，后几项被冲掉
    ③ **我从来没有一个「逐条打钩」的动作** —— 这是唯一能防住的

  本脚本把那个动作**变成可执行的**：把用户消息（或任何文本）里的编号项抽出来，
  生成一张打钩表，**逼我为每一项标 [已答 / 部分 / 未答]**。

用法:
    python scripts/checklist_gate.py --text "1. xxx 2. yyy"      # 直接从文本抽
    python scripts/checklist_gate.py --file msg.txt              # 从文件抽
    python scripts/checklist_gate.py --file msg.txt --done 1,2,5 # 标已答的号
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 常见编号形态（用户实际用的）:
#   "1. xxx" / "**1. xxx**" / "① xxx" / "1 **xxx**" / "- 1. xxx" / "1) xxx"
# ⚠ 09-18 修（用户实测发现）：原三个模式都用 `^\s*` **锚行首**
#   ⇒ **单行多项**（`1. **甲**aa。 2. **乙**bb。`）**只抽到第 1 项**。
#   而 `checklist_hook._PAT`（提醒钩子）用的是**行内匹配** ⇒ **能抽到 3 项**。
#   ⇒ 两者**同一条消息抽出数量不同** = 钩子说「N 个编号项」而 gate 对账时对不上。
#   修法: 去掉 `^` 改行内匹配，并加**负后顾/负前瞻**（同 hook 口径，防 `2026.5`/`a(1)` 误判）。
PATTERNS = [
    # ⚠ 09-18 第 2 修（关键）：原 `(.{4,140})` 是**贪婪**的 ⇒ 单行多项时它**吞掉整行**
    #   ⇒ finditer 只产出 1 个匹配（证据: 模式0 命中 1, group(2) 含 "甲项**内容足够长。 2. **乙项**"）。
    #   改成「描述 = 到**下一个编号**或**行尾**为止」——
    #   用 lookahead `(?=\s*\*{0,2}\d{1,2}\s*[.、)]\s|\s*\*{0,2}[①-⑮]|$)` 划界。
    re.compile(r"(?<![\dA-Za-z(（.])\*{0,2}(\d{1,2})\s*[.、)]\s*\*{0,2}\s*(.*?)(?=\s*\*{0,2}\d{1,2}\s*[.、)]|\s*\*{0,2}[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮]|$)"),
    re.compile(r"(?<![\dA-Za-z(（.])\*{0,2}([①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮])\s*\*{0,2}\s*(.*?)(?=\s*\*{0,2}\d{1,2}\s*[.、)]|\s*\*{0,2}[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮]|$)"),
    re.compile(r"(?<![\dA-Za-z(（.])\*{0,2}(\d{1,2})\s+\*{0,2}([A-Za-z一-鿿].*?)(?=\s*\*{0,2}\d{1,2}\s*[.、)]|\s*\*{0,2}[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮]|$)"),
    # ⚠ 09-18 补（用户要求「补边界用例」时实测发现两个缺口）：
    #   ① 圈号 `①` 在**混合编号**里抽不到（`1. 甲 ① 乙 2. 丙` ⇒ 只出 1,2）
    #   ② **中文编号 `一、二、`（中文写作极常见）完全不支持** ⇒ 0 项
    #   ⚠ **有意不支持**：`- ` 项目符号 —— 任何列表都是它 ⇒ 会大量误报。
    re.compile(r"(?<![\dA-Za-z(（.])\*{0,2}([一二三四五六七八九十]{1,3})\s*[、.)]\s*\*{0,2}\s*(.*?)(?=\s*\*{0,2}[一二三四五六七八九十]{1,3}\s*[、.)]|\s*\*{0,2}\d{1,2}\s*[.、)]|$)"),
    # ⚠ 09-19 补（**与 hook 口径不一致**之第 1 条根因）：
    #   `checklist_hook` 从 09-18 起就有 `_PAT_PAREN`（识别 `（1）` / `(1)`），
    #   而 gate 的 PATTERNS **完全没有括号模式** ⇒ 同一条消息
    #   `(1)甲(2)乙(3)丙`：**hook 报「3 个编号项」，gate 报「未抽到编号项」rc=1**
    #   —— 提醒说「有 3 项，去跑 gate 逐条打钩」，而 gate 说「没有编号项」。
    #   这与 `docs/lessons-taxonomy.md:485` 写下的判据直接冲突：
    #   「**两个同类解析器必须共用一套模式** —— 否则口径漂移」。
    #   修法：把 hook 的括号面**同一判据**搬到 gate（负后顾同样含 `(（` 两半角/全角，
    #   故 `a(1)` 不会误判）。⚠ 括号模式必须**排在最前**之外还需在 `_TAIL` 里
    #   加 `（n）` 分支，否则 `(1)甲(2)乙` 的描述会吞掉 `(2)乙`。
    re.compile(r"(?<![\dA-Za-z])\*{0,2}[（(]\s*(\d{1,2})\s*[）)]\s*\*{0,2}\s*(.*?)"
               r"(?=\s*\*{0,2}\d{1,2}\s*[.、)]|\s*\*{0,2}[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮]"
               r"|\s*\*{0,2}[（(]\s*\d{1,2}\s*[）)]|$)"),
]
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮"


def extract(text: str) -> list[tuple[str, str]]:
    """→ [(编号, 摘要)]，按出现顺序，去重（同号只留第一次）。

    ⚠ 09-18 修（关键）：原实现用 **`pat.match(line)`** —— 而 `match` 只从
      **字符串开头**匹配 ⇒ 即使模式里没有 `^`，**单行多项仍只抽到第 1 项**。
      ⇒ 改成 **`pat.finditer(line)`** 才能抽出同一行里的第 2/3 项。
      （这正是 `checklist_hook` 与 `checklist_gate` 数量不一致的根因。）
    """
    out, seen = [], set()
    for line in text.splitlines():
        found = []
        for pat in PATTERNS:
            for m in pat.finditer(line):
                found.append((m.start(), m.group(1), m.group(2)))
        found.sort(key=lambda x: x[0])
        for _, num, raw in found:
            # ⚠ 09-18 修（用户要求补边界用例时发现）：
            #   原实现把圈号 `①` **转成 `'1'`** 再去重 ⇒ 混合编号
            #   （`1. 甲 ① 乙 2. 丙`）里 `①`→`'1'` 与已有 `'1'`（来自 `1.`）冲突
            #   ⇒ **`①` 被去重滤掉**。
            #   修法: **保留原符号**（`①` 与 `1` 是不同编号空间，不该互相去重），
            #         转换只在**显示层**需要时做。
            if num in seen:
                continue
            desc = re.sub(r"\s+", " ", raw).strip().strip("*")
            # ⚠ 09-19 修（**静默丢弃**之第 2 条根因，与 hook 口径不一致）：
            #   原写 `if len(desc) < 4: continue` —— 一个**无出处、无注释**的长度阈值。
            #   实测：`1. a 2. b 3. c`（用户消息里的真清单）⇒ hook 报 **3 项**，
            #   而 gate **静默丢掉全部 3 项**、报「未抽到编号项」rc=1 ⇒
            #   我以为「他没有清单」，实际他列了 3 项。
            #   这正是 `work-style-silent-drop-confident-total`：
            #   **在自己选的维度上过滤掉不匹配的, 然后报一个自信的「0 项」**。
            #   判据（唯一必要的过滤）= **有没有内容**，不是「够不够 4 个字」。
            #   ⚠ 空白描述仍要滤掉，否则 `1. 2. 3.` 这类纯数字序列会被当成 3 项
            #   （hook 用前瞻 `(?=[A-Za-z一-鿿*"'`])` 达到同一效果 ⇒ 口径一致）。
            if not desc:
                continue
            seen.add(num)
            out.append((num, desc[:100]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--done", default="", help="已答的编号, 逗号分隔")
    ap.add_argument("--partial", default="", help="部分答的编号")
    # ⚠ 09-18 新增（用户问「无编号时能否识别并显式列出」）：
    #   无编号的消息**无法保证 95% 无遗漏** —— 没有 ground truth。
    #   ⇒ 能做的是：**不猜你有几项，而是把我的解读显式列出来给你看**
    #      ⇒ 我切了几个、切在哪，一眼可见 ⇒ 漏没漏由你判定。
    ap.add_argument("--enumerate", action="store_true",
                    help="无编号时也切分并**显式列出**我的读法（仅供核对, 非客观分区）")
    a = ap.parse_args()

    if a.file:
        text = Path(a.file).read_text(encoding="utf-8", errors="replace")
    elif a.text:
        text = a.text
    else:
        text = sys.stdin.read()
    # 把 "\n" 字面量还原（从对话里粘贴常带）
    text = text.replace("\\n", "\n")

    items = extract(text)
    if not items and a.enumerate:
        # 无编号 ⇒ 退化为「按句/列举词切分」，**明确标注这是我的解读**
        segs = re.split(r"(?<=[。！？；\n])\s*|(?:以及|另外|还有|此外|同时|并且)", text)
        segs = [s.strip() for s in segs if len(s.strip()) >= 8]   # ⚠ 09-18: 12 太高, 会滤掉「依赖项没验证。」这类短论点
        print("=" * 78)
        print(f"🔎 无编号列举 —— **我读到 {len(segs)} 个论点**（⚠ **这是我的解读，非客观分区**）")
        print("=" * 78)
        for i, s in enumerate(segs, 1):
            print(f"  [{i:>2}] {s[:56]}")
        print()
        print("  ⚠ **不保证不漏** —— 无编号时没有 ground truth。")
        print("  ⇒ 请核对上面 N 个是否等于你想说的个数；**少了就说明我漏了**。")
        return 0
    if not items:
        print("⚠ 未抽到编号项 —— 请检查：是否用了「1. / ① / - 1)」这类编号？")
        print("   （若消息**本就没有编号** ⇒ 加 `--enumerate` 让脚本显式列出我的读法）")
        return 1

    done = {x.strip() for x in a.done.split(",") if x.strip()}
    part = {x.strip() for x in a.partial.split(",") if x.strip()}

    print("=" * 78)
    print(f"📋 清单闸门 —— 从文本抽出 **{len(items)}** 项。**逐条打钩，不许整段跳过。**")
    print("=" * 78)
    miss = []
    for num, desc in items:
        if num in done:
            mark = "✅"
        elif num in part:
            mark = "⚠️部分"
        else:
            mark = "❌ **未答**"
            miss.append(num)
        print(f"  {mark:>9}  {num:>3}. {desc}")
    print()
    print("=" * 78)
    if miss:
        print(f"❌ **还有 {len(miss)} 项未答**: {', '.join(miss)}")
        print("   ⇒ 逐条补齐再回复。**「我已做完 X」不是「我答了 Y」。**")
    else:
        print(f"✅ 全部 {len(items)} 项已标注")
    print("=" * 78)
    return 0 if not miss else 2


if __name__ == "__main__":
    sys.exit(main())
