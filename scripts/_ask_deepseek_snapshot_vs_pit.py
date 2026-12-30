# -*- coding: utf-8 -*-
"""问 DeepSeek：**「某个分类维度用当前快照而非当时快照」该怎么处置**（⚠ 抽象化）。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 按本仓 `_ask_deepseek_*` 惯例：带**我自己的推荐** + **该系统的既有先例**，
  并明确请它**直接说我的推荐有没有缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**量化回测 / 数据治理**架构师。请**深度思考**，
**只给结论，不超过 1200 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景（已抽象化）

单人维护的 A 股量化研究 + 纸面交易系统。**回测器**有一个**统一的时点可得性（PIT）机制**：
- 所有**慢数据**（财报/事件）的可得日 = **真实公告日 + 1**；⚠ 且**「拿不到真实公告日的行【整行丢弃】，
  宁可陈旧也 ⛔ 不引入未来函数」**（代价：年报行覆盖约 84%）
- 事件类：**盘后事件 ⇒ 次日交易日**才进信号
- 该机制有**单一实现处**（一份代码，⛔ 无第二份逻辑）

⚠ **而有一个维度【例外】：行业分类。**
它读的是一张**当前快照**表里的行业列 —— ⚠ 即：**用今天的行业分类去回测历史**。
⚠ 该表**没有历史版本**；⚠ 仓内也**没有**任何「个股的历史行业分类」数据（⚠ 我查过一个疑似源，
它其实是**行业板块的行情历史**，⛔ 不是「个股在历史上属于哪个行业」）。

⚠ 我知道的两个事实：
- ⚠ **它不是「未来信息」，是「未来【修订】后的分类」** —— 行业分类表会被定期调整，
  ⚠ 而调过之后，回测里用的就是调后的分类（⚠ 于是「当时那家公司属于哪个行业」永远答不出）
- ⚠ 该维度**用在若干因子里**（如行业中性化、行业动量）—— ⚠ 不是全部因子

## 请只给结论，回答：

**(1)** ⭐ **该不该处置**？⚠ 还是说：「行业分类是**低频变动**的元数据，
用当前快照的偏差**小于**其他近似（⚠ 而回测本来就有一堆近似）⇒ 不值得为它做机制」？
⭐ **请给一条判据**（什么条件下必须处置、什么条件下不必）。

**(2)** ⭐ 若该处置，**形状**是什么？我想到的候选（⭐ 请评估，⛔ 不必限于）：
- (a) **去找历史行业分类源、建表、回填**（⚠ 成本：找源 + 建表 + 回填 + 维护；⚠ 而免费源通常只有当前成分）
- (b) **标出来但不做**（⚠ 在因子的可得性声明里写「本维度用当前快照」）
- (c) **把该维度从回测里去掉**（⚠ 代价：丢失行业中性化这一类做法）
- (d) **降级为「粗糙但当时可得」的代理**（⚠ 如用**当时已有的**某张表近似）
- (e) **接受它，但把「分类变动日」当成已知的噪声源，在结论里限定适用范围**
⚠ **我倾向 (b)+(e)**：理由是「⚠ **做 PIT 需要一个我可能拿不到的历史源**，
而 ⭐ **「标出来」的成本几乎为零、且它把『这个偏差存在』留在下一个读者眼前**」。
⚠ **这个推荐成立吗？** ⚠ 特别是：**(b) 会不会退化成「只是写句免责声明」**？

**(3)** ⚠ 一条**更一般的**：⭐ **一个回测系统里，「PIT 做全」与「PIT 做关键路径」的分界该怎么划？**
⚠ 请给一条**可执行**的判据（⛔ 不要只说「看影响大小」）。

**(4)** 一个我**没想到**的维度（一句话）。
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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-snapshot-vs-pit-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**某个分类维度用当前快照而非当时快照，该怎么处置**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部文件名/id、⛔ 不含任何凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，\n"
        "> 之后结合你的深度思考得到最优并处理（我授权）」\n"
        "> ⚠ 提问里带了**我自己的推荐**、**该系统的既有先例**（「宁可陈旧也不引未来函数」），\n"
        "> 并明确请它**直接说我的推荐有没有缺陷**。\n\n"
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
