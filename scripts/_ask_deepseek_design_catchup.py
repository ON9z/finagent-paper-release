# -*- coding: utf-8 -*-
"""补问：本轮我自己定的两处**实现设计**（⭐ 用户点名「你怎么把这个忘了」）。

⚠ 一次性脚本（前缀 `_`），⛔ 不是生产件。⚠ 抽象化，⛔ 无项目细节、⛔ 无凭据。
⚠ 两个字段都收；`max_tokens` 先截推理链 ⇒ 明确要短结论。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的数据架构 / 量化研究基建评审者。请**只给结论，不超过 700 字**，⛔ 不展示推理过程。

## 共同背景（已抽象化）

单机单人维护的一套系统。有一条**已由人裁决**的处置（「暂不归类，只记候选」），
我要把它**落地成代码**。⚠ 下面两问都是**落地形状**，⛔ 不是重开那个裁决。

## 问题一：一张「候选标签」表该怎么放

有一张权威的**分类表**（`名 -> 类别`），其中 6 个对象**故意没有类别**（裁决 = 维持不归类）。
但我拿到了一组**候选标签**（3 个属于候选 A、2 个属于候选 B、1 个「单列待定」）。

我打算新增**第二张表** `名 -> "候选:X"`，理由是「让当时想过什么，跟着对象走，
而不是只躺在待办清单文件里（那类文件裁完就归档了）」。并且：
· 第二张表的值加一个**前缀**（`候选:`），⚠ 为了让它在**视觉上**就不会被当成类别读；
· 「单列待定」那一个的值**留空串**（⚠ 于是它与「压根没考虑过」**在值上同形**），
  我**另加一条测试**保证「它必须在这张表里、且值为空串」来区分二者；
· 原来的权威分类表**一个字不改**（那 6 个的类别字段**仍是空**）。

请答：
(1) 「两张表 + 前缀」是对的形状吗？最强的反对理由是什么？
(2) 「单列待定」用**空串**、再用测试区分「想过但待定」与「没想过」—— 是否有更好的形状？
(3) 这张候选表**没有生产消费者**（只进一份报告产物）。⚠ 我担心它变成死数据。该怎么办？

## 问题二：一个「影响评估」的口径该收到哪里

一个统计判决线的参数（用于多重检验校正的**试验次数**）**已裁决保持不动**。
前置要求我产出一份「**判决线移动影响评估**」（即：若把它从 48 改成约 45，会翻转多少条结论）。

我实测到：
· **结构性的那一半可算**：二分反解出「门槛位移 ≈ 0.65%–0.78%（相对）」（用真实的公式实现解的）；
· **逐条的那一半算不出**：所有历史产物里**只存了最终统计量的【值】**，
  ⛔ **没存重算所需的输入**（样本量、偏度、峰度、每期统计量）⇒ 无法反推某一条会不会翻转；
  ⭐ 要逐条清单 ⇒ **必须重跑整套回测**（那是另一件更重的工作）。

于是我把评估**收在结构性结论 + 明确写出「逐条不可算」**，并建议将来把输入一起存进产物。

请答：
(4) 「算不出就只交结构性的那一半，并把不可算写清楚」—— 这个收口**对不对**？
    还是我**低估了**能从现有产物里榨出的东西（例如用最终统计量的**裕量**做上界估计）？
(5) 一个我**没想到**的维度。"""


def main() -> int:
    # ⚠ 2026-09-26 改：原先这里直接读 `.env`。⭐ 改成**调权威加载器**
    #   `llm_client._ensure_dotenv_loaded()` —— 它逐字做的就是「先 `.env`、再 `.env.local`
    #   覆盖（`override=True`）」⇒ ⭐ **顺序由它保证，⛔ 我不复制那段逻辑**（复制会漂）。
    #   ⚠ **理由与 `.env` 当前内容的形态无关**（⚠ 这一点很重要）：
    #     当晚 `.env` 曾被改成 tracked 空壳（`P11` 第二步），⚠ 22:56:47 又 **revert** 了
    #     （`994c8c8`：「它把一个清扫风险换成了【活故障】」）⇒ ⚠ 我不再拿那个当理由。
    #   ⭐ 留下的理由只有一条、且不依赖它：**与全仓读取方（`llm_client` / `ipo_reminder`）一致**，
    #     于是 `.env` 与 `.env.local` 的**优先级永远只有一处定义**。
    import os
    from src.agent.llm_client import _ensure_dotenv_loaded
    _ensure_dotenv_loaded()
    key = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 8000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-design-catchup-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜）：两处【落地形状】的补问\n\n"
        "> ⚠ 补问的原因照实记：用户 2026-09-26 点名「**你怎么把这个忘了（DeepSeek）**」。\n"
        "> ⭐ 本轮我**只消费**了已有的三份 verdict（C-4b / C-5(B) 的 T 值 / A-5e 的 VACUUM），\n"
        "> ⚠ **没有为这一轮自己的【实现设计】开口问** —— 而这两处（候选表形状、评估口径的收口）\n"
        "> **全是我自己定的**。⇒ ⭐ 这一问是补课，⛔ 不是重开已裁的事项。\n"
        "> ⚠ 抽象化，⛔ 无项目细节、⛔ 无凭据。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-1500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
