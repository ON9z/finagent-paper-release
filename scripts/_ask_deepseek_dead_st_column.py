# -*- coding: utf-8 -*-
"""问 DeepSeek：**一个「从不填充」的过滤列，全仓十几处都在用它**，该怎么处置（⚠ 抽象化）。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 按本仓 `_ask_deepseek_*` 惯例：带**我的倾向 + 实测数**，并明确请它**直接说我的推荐有没有缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**数据治理 / 交易系统**架构师。请**深度思考**，
**只给结论，不超过 1300 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景（已抽象化）

一个单人维护的 A 股量化 + 纸面交易系统。有一张**标的元信息表**，其中有一列
语义是「是否风险警示股（ST）」，**注释写着它用于把 ST 从选池/信号/交易里排除**。

⚠ **实测（只读）**：这一列**从来不填真值** ——
全表 `= 0` 有 **7709 行** · `IS NULL` 有 **908 行** · **`>= 1` 零行（从无 1）**。
⇒ ⭐ **所以「排除 ST」这个动作【一次都没生效过】**。

⚠⚠ **而它还有一个【不显眼但真实的副作用】**：
SQL 里写 `WHERE is_st = 0` 时，`NULL = 0` **不成立** ⇒ **NULL 行会被剔掉**。
实测那 908 行 NULL 里，**341 行不是 ETF 前缀** ⇒
⭐ **所以那个过滤的实际效果是「剔掉 341 只没填这一列的标的」，与「排除 ST」无关**。

⚠ **现状**：全仓读这一列做判断的处**约 12 处**，分布在：
选池 SQL（`WHERE ... AND is_st = 0`）· 涨跌停价计算（传 `is_st` 决定 5% 还是 10%）·
订单/账本校验 · 一个**重放（回测）引擎** · 一个 ORM 仓库层。
⚠ 而**另有 3 处**已经改成了「**用名字前缀判 ST**」（`startswith('ST')` / `'*ST'`），
它们**各自的注释都写着**「本列从不填充，所以不用它」。
⚠⚠ 而且：**回测引擎里的那一处与实盘里的那一处【逐字同款】** ⇒ 两边一致（⛔ 没有分叉）。

## 请只给结论，回答：

**(1)** ⭐ **该不该处置**？⚠ 还是说「它是**低频**且**无方向**的偏差，不值得动」？
⭐ **请给一条判据**（什么条件下必须动、什么条件下可以不动）。
⚠ 我的直觉是「必须动，因为注释在说谎会误导下一个人」—— ⚠ **这个理由够吗？**

**(2)** ⭐ **若动，形状是什么**？我想到的候选（⭐ 请评估，⛔ 不必限于）：
- (a) **12 处统一改成「名字前缀判 ST」** —— ⚠ 但那也只是**当前**的名字，⛔ 不是历史
- (b) **给那一列回填真值** —— ⚠ 需要一份**历史 ST 名单**，而我手上**没有**（免费源里也没有）
- (c) **什么都不动**，只把**注释改成真话**（「本列恒 0，不要用它做 ST 判定」）
- (d) **分级处置**：交易链路上的先改，只读/归因类的后改
⚠ **我倾向 (c)+(d)**：理由是「⚠ **没有历史源就做不了真 PIT**，
而 ⭐ **最便宜的止损是【让注释不再骗人】+【先把最危险的几处改掉】**」。
⚠ **这个推荐成立吗？** ⚠ 特别是：**(c) 会不会退化成「只是写句免责声明」**？

**(3)** ⚠⚠ **一个我拿不准的结构问题**：⚠ 如果**只改其中几处**，
那么**回测（重放）与实盘就会【分叉】**—— ⚠ 而它们现在是**一致的**。
⭐ **「一致地做错」与「不一致地对」，哪个更坏？**
⚠ **请给一条可执行的判据**（什么时候必须同笔全改、什么时候可以分批）。

**(4)** ⚠ **那个「剔掉 341 只」的副作用**：⚠ 它**不在任何人的预期里**（⚠ 连注释都只写了「排除 ST」）。
⭐ 该把它当成**缺陷**（要修），还是**当成一个「未声明的选池口径」**（要写明）？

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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-dead-st-column-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**一个「从不填充」的过滤列，全仓十几处都在用它**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，\n"
        "> 之后结合你的深度思考得到最优并处理（我授权）」\n"
        "> ⚠ 带了**我的倾向 + 全部实测数**，并明确请它**直接说缺陷**。\n\n"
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
