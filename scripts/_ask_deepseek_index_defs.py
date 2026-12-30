# -*- coding: utf-8 -*-
"""向 DeepSeek 追问 `A-5e` 新增的设计问题（⭐ 要结论、限 600 字 ⇒ 避免推理链吃掉 max_tokens）。

⚠ 本脚本是**一次性**的（前缀 `_`），⛔ 不是生产件。
⚠ 两个字段都收（`content` 与 `reasoning_content`）—— 上次只读 `content` 得到空。
⚠ `max_tokens` 先截推理链 ⇒ 明确要短结论。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的数据基础设施 / 数据库运维架构师。请**深度思考**，并**主动指出我没想到的维度**。

## 背景（已抽象化，无项目细节）

单机、单人维护的一套本地数据库。有一个**每周运行一次的维护脚本**（建索引 -> ANALYZE）。
它建哪些索引，由代码里一张**硬编码的「定义表」**决定（表名 -> [(索引名, 列清单)]）。
脚本已经在跑（不是假成功），但我这次**只读地**拿真库 schema 把每条定义校了一遍，发现：

- 它报告「缺 13 个索引」，逐条查清后其实是：
  · **3 条定义永远建不出来** —— 它们引用的列在真库里**不存在**。
    ⚠ 根因可追：定义写的是**别的表的列名 / 一个函数参数名**，不是本表的列。
    脚本对每条有 try/except 打印警告 ⇒ **不崩**，但「只读预演」**永远把它们报成「缺」**而执行时永远建不上
    ⇒ **报表与结果不一致**（这被当成一个真缺陷记下来了）。
  · **6 条已被等价索引覆盖** —— 本表**已经有**列集相同（或前缀相同）的索引，只是**名字不同**
    （其中几条是 UNIQUE 约束自动建的隐藏索引）。
  · **剩下 4 条真的缺** —— 但它们所在的表只有 **0 到 342 行**。
- 唯一被反复担心的那个大索引（某张 **1700 万行**表上的复合索引）实测**已被隐藏索引覆盖**，
  且查询规划器的 EXPLAIN 显示**它早就在用**它了 ⇒ 「大表一直在全表扫」这个结论是**错的**。

## 我打算做的改动

把「有 / 没有」这个二分判据，换成**四态**：`invalid`（定义引用的列不存在）/ `present`（同名已有）
/ `covered`（本表已有等价索引）/ `missing`（真缺且可建）。
**只读预演**与**执行路径**共用这同一个判据；执行**只对 `missing` 动手**；
且「建了几条」改成**事后回读系统表核实**，⛔ 不再数「我调用了几次建索引」。

## 请只给结论，不超过 600 字，不要展示推理过程。回答：

(1) 这个「四态」设计是对的吗，还是**过度设计**？最强的**反对**理由是什么（一句话）。
(2) 那 3 条「永远建不出来」的定义：应当**改成真列**、还是**直接删掉**？**由什么决定**？
(3) 那 4 条「真缺但在 0–342 行小表上」的索引：**照建**（求与定义表一致）还是**删掉**（零收益）？
   判据是什么？
(4) 「硬编码的定义表当权威」 vs 「从 schema 现算」—— 对**单机单人**系统，哪个更对？为什么？
(5) 一个我**没想到**的风险维度（一句话）。"""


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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-index-defs-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜）：索引「定义表」的四态判据、坏定义与低价值索引\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。\n"
        "> ⚠ 两个字段都收（`content` 与 `reasoning_content`）。\n"
        "> ⭐ 提问原因：`A-5e` 前置①「修坏定义」在实测中长出了三个**设计问题**\n"
        "> （四态判据 / 坏定义改还是删 / 低价值索引建还是删）⇒ 按用户要求（遇到设计、\n"
        "> 按推荐等要「问 + 结合 + 一切手段」）问一次。\n\n"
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
