# -*- coding: utf-8 -*-
"""问 DeepSeek：**回测的重放宇宙 API 是按天的，而实盘行为是按 tick 的 —— 粒度该加到哪一层**（⚠ 抽象化）。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 按本仓 `_ask_deepseek_*` 惯例：带**我的倾向 + 实测事实**，并明确请它**直接说我的推荐有没有缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**回测系统 / 交易架构**师。请**深度思考**，
**只给结论，不超过 1200 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景（已抽象化）

一个 A 股量化系统，**实盘**与**重放（回测）**两套代码。实盘有一个「扫描宇宙」概念：
- 每个 tick 扫一个**核心池**（持仓 + 活跃 Top60 + 流动性 Top50 + 流动性 ETF Top15）；
- ⚠ 而**每 10 个 tick**，两个账户**各扫一批 750 只**（⚠ 相位错开：一个相位 0、一个相位 5）。
  ⇒ 即 **750 只的轮转是【按 tick】发生的**，一天很多轮。

⚠ **重放侧**的对应函数是 **`universe(day)`** ——
⭐ **它只吃一个「日期」参数，返回「那一天的扫描宇宙」**（= 核心池）。
⚠ 它的 docstring 断言「**稳态只跑核心池，不是 750 轮转**」，⚠ **而那句已被证实是错的**
（实盘现在两个账户都拿到全批轮转）⇒ ⭐ 所以重放的宇宙**漏了 750 轮转这一层**。

⚠ **我的问题**：⚠ 一个**按天**的函数，**表达不了按 tick 的轮转**
（⚠ 一天里 750 只是**分批**扫的，⭐ 而**哪个 tick 扫哪一批**决定「某个信号在那个时刻能不能被看见」）。

## 请只给结论，回答：

**(1)** ⭐ **这个缺口该不该补**？⚠ 还是说「轮转只是**采样噪声**，
在**日频**回测里**不值得**建模」？⭐ **请给一条判据**
（⚠ 什么条件下必须建模、什么条件下可以用「上界/同分布」近似）。

**(2)** ⭐ **若补，粒度加到哪一层**？我想到的候选（⭐ 请评估，⛔ 不必限于）：
- (a) **给宇宙函数加一个 tick 或批次参数**（⚠ 但仍由【按天】的调用方驱动）
- (b) **让重放主循环【按 tick】调用**（⚠ 即把回测从「按天」升到「按 tick」）
- (c) **不建模轮转**，只把核心池**扩成「核心池 ∪ 全宇宙」**（⚠ 最保守，
  ⚠ 但那会让回测**看得见它当时看不见的股** ⇒ ⭐ **是前视**）
- (d) **把轮转建模成「每 K 天覆盖全宇宙一轮」**（⚠ 把 tick 折叠成天）
⚠ **我倾向 (d)**：理由是「⚠ **回测是日频的，而 tick 级粒度会推翻整个重放架构**，
⭐ 而 **(c) 会引入前视**（比不建模更坏）」。
⚠ **这个推荐成立吗？** ⚠ 特别是：**(d) 会不会把「分批的时序」抹掉，
从而**高估**或**低估**信号的可获得性**？

**(3)** ⚠⚠ **一个我拿不准的判据**：⭐ **「回测与实盘的宇宙必须【等价】，还是只须【同分布】」？**
⚠ 因为这两个要求会导出**完全不同的实现**：
- ⭐ 要**等价** ⇒ 必须按 tick 重放（⚠ 成本极高）
- ⭐ 只要**同分布** ⇒ 可以用「同规模、同口径的随机/轮转近似」（⚠ 成本低，⚠ 但回测结论不能逐笔对照）
⭐ **请给一条可执行的分界。**

**(4)** ⚠ **一个副作用**：⚠ 若重放的宇宙**变大**（从核心池扩到含轮转批），
⭐ 那么**同一个信号可能命中更多标的** ⇒ ⚠ **策略的换手/成本/容量估计都会变**。
⭐ 该在**改宇宙**的同时改什么（⚠ 一句话，⛔ 不要展开）？

**(5)** 一个我**没想到**的维度（一句话）。
"""


def main() -> int:
    env = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*)\s*$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=420) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-replay-universe-granularity-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**回测的重放宇宙 API 按天，而实盘行为按 tick —— 粒度加到哪一层**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，\n"
        "> 之后结合你的深度思考得到最优并处理（我授权）」\n"
        "> ⚠ 带了**我的倾向 + 实测事实**，并明确请它**直接说缺陷**。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
