# -*- coding: utf-8 -*-
"""UserPromptSubmit 钩子 —— **自动检测用户消息里的编号清单**，若有则提醒我逐条打钩。

存在理由（用户 09-18 评审 #6）:
  我建的 `checklist_gate.py` 是「按需跑」的 —— 但**「按需」= 靠自觉**：
  记得跑 → 跑；忘了 → 不跑；不知道 → 不跑。**而这正是要解决的问题本身。**
  ⇒ 必须由**钩子**在用户提交消息时**自动**触发。

  ⚠ SessionStart 钩子**看不到**用户消息 ⇒ 只有 `UserPromptSubmit` 能做这件事
  （它在提交时触发，且 stdin 收到含 `prompt` 字段的 JSON）。

行为:
  - 从 stdin 读 JSON，取 `prompt`
  - 若检测到**编号清单**（≥3 项）⇒ 输出 systemMessage 提醒 + 打印抽出的项数
  - 否则**静默退出**（不打扰）
  - **绝不**改 prompt，只加提醒
"""
from __future__ import annotations

import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 编号形态（**行内**匹配，不锚行首 —— 用户实测有「1. aaa 2. bbb 3. ccc」单行形式）
# ⚠ 用 `(?<!\d)` 防「2026.」这类误匹配；`(?<![A-Za-z])` 防「a1.」。
_PAT = re.compile(
    # ⚠ 09-18 补：负后顾加 `(（` —— 否则 `a(1) 和 b(2)` 里的 `1)` 会被当编号
    #   （`1)` 后是中文「和」⇒ 满足前瞻）⇒ **误报**。实测 `a(1) 和 b(2) 和 c(3)`
    #   被误判为「3 个编号项」。加 `(（` 后，括号编号统一交给 `_PAT_PAREN` 处理。
    r"(?<![\dA-Za-z(（])\*{0,2}(\d{1,2})\s*[.、)]\s*\*{0,2}\s*(?=[A-Za-z一-鿿*\"'`])"
)
_PAT_CIRCLED = re.compile(r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮]")
# ⚠ 09-18 补（用户要求「补测剩余格式」时当场抓到缺口）：
#   `（1）（2）（3）` **全角括号编号**不被 _PAT 识别（它的面是 `1.`/`1、`/`1)`）。
#   中文写作里全角括号编号很常见 ⇒ 实测漏检。加第二个模式。
#   · 同时收半角 `(1)` —— 但要求左括号前不是字母/数字，防 `a(1)`/`v2(3)` 误判。
_PAT_PAREN = re.compile(r"(?<![\dA-Za-z])[（(]\s*(\d{1,2})\s*[）)]")
# ⚠ 09-18 补（用户要求 hook/gate 口径一致时发现）：
#   **中文编号 `一、二、三、`（中文写作极常见）之前完全不被识别** ⇒ hook 无输出
#   而 `checklist_gate` 已支持 ⇒ **两者口径不一致** ⇒ 同步。
_PAT_CN_NUM = re.compile(r"(?<![\dA-Za-z一-鿿])([一二三四五六七八九十]{1,3})\s*[、.)]\s*(?=[A-Za-z一-鿿])")
MIN_ITEMS = 3          # ≥3 项才算「清单」（1-2 项不需要提醒）


def count_items(text: str) -> list[str]:
    """→ 抽到的编号列表（去重，保序）。

    ⚠ 首版用 `^` 锚行首 ⇒ **单行多编号（「1. a b 2. c d 3. e」）检测不到**。
    改 `finditer` 行内匹配；且用 `(?<![\\dA-Za-z])` 排除「2026.」「v1.」这类。
    """
    t = text.replace("\\n", "\n")
    nums = [m.group(1) for m in _PAT.finditer(t)]
    nums += [m.group(1) for m in _PAT_PAREN.finditer(t)]   # 09-18 补：全角/半角括号编号
    nums += [m.group(1) for m in _PAT_CN_NUM.finditer(t)]  # 09-18 补：中文编号 一、二、
    # ⚠ 09-19 修（**与 gate 口径不一致**之第 3 条根因）：
    #   原写 `str(CIRCLED.index(c) + 1)` —— 把圈号 `①` **折算成 `'1'`** 再去重。
    #   实测 `1. 甲项目内容 ① 乙项目内容 2. 丙项目内容`：hook 报 **2 项**（`①`→`1` 与
    #   `1.` 撞号被去重），gate 报 **3 项**（保留原符号）。
    #   而 `checklist_gate.extract` 的注释与 `tests/test_checklist_extractors.py::
    #   test_mixed_numbering_keeps_circled_symbol` **都把「保留原符号」定为有意设计**：
    #   「`①` 与 `1` 是不同编号空间，不该互相去重」。
    #   ⇒ 把 hook 对齐到该设计（改显示/计数口径，**不改提醒逻辑**）。
    nums += list(_PAT_CIRCLED.findall(t))
    out, seen = [], set()
    for n in nums:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0                       # 读不到 JSON ⇒ 静默
    prompt = payload.get("prompt") or ""
    if not prompt:
        return 0

    items = count_items(prompt)
    if len(items) < MIN_ITEMS:
        return 0                       # 不是清单 ⇒ 不打扰

    msg = (f"📋 检测到你的消息含 **{len(items)} 个编号项**"
           f"（{'/'.join(items[:12])}{'…' if len(items) > 12 else ''}）。"
           f"⇒ **先逐条打钩再回复**："
           f"`python scripts/checklist_gate.py --text \"<消息>\"` "
           f"—— 未答的项会被显式列出，**不许沉默跳过**。"
           f"（依据：本会话我答 12/14 项被用户抓出遗漏）")
    print(json.dumps({"systemMessage": msg, "suppressOutput": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
