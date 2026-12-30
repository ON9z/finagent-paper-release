# -*- coding: utf-8 -*-
"""问 DeepSeek：A27（词表闸分不清「断言」与「引用/自省」）—— 架构该怎么定。

⚠ 一次性脚本（前缀 `_`），⛔ 不是生产件。
⚠ 抽象化：⛔ 无项目细节、⛔ 无凭据。
⚠ 两个字段都收（`content` + `reasoning_content`）—— `max_tokens` 先截推理链 ⇒ 明确要短结论。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的**软件工程治理 / 静态检查工具**架构师。请**深度思考**，并**主动指出我没想到的维度**。

## 背景（已抽象化，无项目细节）

一个**单人维护的自动化系统**里，有一类**「措辞闸门」**：它是一个 **hook**，
在每次助手准备发出报告时用**正则/词表**扫描报告文本；命中了「缺陷 / 故障 / 坏 / 失效 …」这类词，
就**拦住这一次输出**，要求作者先补一段「我查过设计文档 / 我查过历史结论」的标记才放行。

**它为什么存在**：过去作者多次把「看起来像故障的东西」当故障报，
而真实原因是**设计如此/有意为之/被一个默认值挡着**。这个闸门确实抓到过真错。

**问题**：它**分不清「断言」与「引用 / 自省」**。已记录的实例（同一个闸，均已发生）：

1. 作者**引用一条历史事故的原话**（那句原话里含关键词）⇒ 被拦。
2. 作者**自我批评**：「我写的这条判据有缺陷」⇒ 被拦（他说的是自己的判据，不是系统）。
3. 作者**逐字引用该闸自己的词表**（为了诊断它）⇒ 引文喂进它自己的正则 ⇒ 被拦。
4. **用户的自查清单本身就要求**作者抄一段日志行（含关键词）进报告 ⇒ **每次自查必被拦一次**。
5. 作者写 `{"state": false}`（表示**不**冻结）⇒ 被拦（闸对**极性**失明）。
6. 报告结尾固定写「**本轮无新增缺陷**」（= 没有缺陷）⇒ 被拦（⚠ 这是**每 2 小时必发生一次**的固定误拦）。
7. 作者**谈论这个词本身**（元语言，如「那个两字词」）⇒ 被拦。

**已经打过的补丁**（都是「形状补丁」）：加了「否定相邻判定」「引文识别（行首时间戳 / 附近有 .log 字样）」
「元语言后缀识别」。⚠ 每次只覆盖**看到过的那一种形状**，⚠ 而闸自己的记录里逐字写着：
「**通解 = 「断言 vs 引用」在词表层面根本做不到**（要读懂语义）
⇒ **可能的缓解 = 「出口更便宜」，而不是「更准的触发词」**」。

**目前的结构**：命中关键词 ⇒ 若报告里出现「已查设计文档 / 已查历史结论」之类的**放行标记** ⇒ 直接放行；
⚠ 而这个「直接放行」也意味着：**只要写了标记，后面更硬的要求（比如必须附一段工具栈回溯）就被跳过了**。

## 请只给结论，不超过 700 字，⛔ 不要展示推理过程。回答：

(1) 「**出口更便宜**」这个方向对吗？⚠ 它最强的**反对**理由是什么（一句话）？
(2) 「打形状补丁」（每见一种漏就补一种）在这里**是不是正确的工程策略**？
    如果是，什么时候该停止；如果不是，替代架构是什么？
(3) ⚠ **治理问题**：**被这道闸约束的人，正是维护它、并有权放松它的人**
    （今晚就是他在讨论要不要放开）——⚠ 这个利益冲突该怎么在**机制上**处理（一句话）？
(4) 「放了行就跳过后面更硬的要求」这个结构，有什么已知的坏法（一句话）？
(5) 一个我**没想到**的维度（一句话）。"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-a27-wording-gate-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜）：词表闸「断言 vs 引用」的架构 —— `A27` 本体\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。\n"
        "> ⚠ 用户 2026-09-26 逐字指示：「**A27 问 deep seek**」。\n"
        "> ⭐ 为什么值得问：这一条在账本里**挂了两天**，当天已对那道闸打过 **3 次形状补丁**，\n"
        "> ⚠ 且闸自己的记录里逐字写着「通解在词表层面**做不到**」。\n"
        "> ⚠ 而我（提问者）**正是被这道闸约束的人** ⇒ ⭐ 这正是第 (3) 问要问的那个利益冲突。\n\n"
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
