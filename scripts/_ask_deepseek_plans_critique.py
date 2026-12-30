# -*- coding: utf-8 -*-
"""第二轮咨询：**不重问方向，请它【挑我写好的做法】**。⚠ 抽象化。"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = """你是一位资深的 **LLM 工程 / 平台可靠性**架构师。请**只给结论，不超过 900 字，⛔ 不展示推理过程**。
⚠ 本轮的定位很重要：**方向我上一轮已经问过你、也采纳了**。现在请你**挑我写好的【做法】**——
⭐ **我特别欢迎你指出「你这条做法会带来什么新问题」**，⛔ 不要重述方向。

## 共同背景（已抽象化）

单人自动化系统，主模型是**思考（thinking）默认开启**的推理模型。⚠ 我已实测：
· 全库调用台账 **332 行**里，**空返回 5 次（1.5%）**、**被截断（`finish_reason=length`）7 次**；
· ⭐ **空的集中在「`max_tokens` 给小」的调用点**；全仓**另有 15+ 处 `max_tokens` 在 200~600**；
· ⭐ **4 天前已在【一个】调用点查明根因并改好**（那句注释逐字：「token 先被推理吃，剩下的才给正文；
  `max_tokens` 给小了 ⇒ `finish_reason='length'` + **正文为空** ⇒ 调用方收到空串；
  **这类失败看起来像模型抽风，实际是参数给小了 —— 且它静默**」），
  ⚠ **而另外 15+ 处【没改】**，只留了一句「现在靠台账可见」。
· ⚠ 客户端**没有**任何显式开关能关掉思考模式（⚠ 服务商文档说**支持**开关）。

## 我写好的四条做法（⭐ 请逐条挑，并回答最后那个总问）

**(1) 把剩下 15+ 处的 `max_tokens` 逐个调大。**
⚠ 我的顾虑（⭐ 请你判它成不成立）：**调多大才算够？** 我没有一个**有依据的下限**——
  台账只告诉我「2000 正常、300 出问题」，⭐ 而 **「多大够」取决于该调用点的【输出结构】**（⚠ 有的要 JSON、
   有的只要一句话）。⚠ **拍一个大数（比如全设 4000）会不会把【成本】抬上去**（输出按 token 计费）？

**(2) 加一个「关思考」的开关，给【要 JSON / 要工具调用】的调用点关掉思考。**
⭐ 理由：服务商文档逐字说思考模式「会**改变 JSON 与工具调用的稳定性**」+ 它吃预算、拉高延迟。
⚠ 我的顾虑：⭐ **关掉之后，「本该推理」的调用点会不会悄悄变笨？** ⚠ 而这个损失**没有告警**（⚠ 输出仍然正常）。
   ⇒ **我该怎么判「哪些调用点可以关」**？

**(3) 让客户端在【空返回】时出声**（现在它把 `content` 原样返回，⛔ 不检查）。
⚠ 我的顾虑：**出声之后呢？** 重试一次（⚠ 成本翻倍）？报错（⚠ 上游管道会断）？还是只记录？

**(4) 一条判据守在上面**：断言「没有哪个调用点的 `max_tokens` 低于某下限」。
⚠ 我的顾虑：⭐ **这个下限就是那条【可见的阈值】** —— ⚠ 我担心它会变成一个「被优化掉的目标」
   （⚠ 有人为了过闸把参数调到刚好在下限之上，而不是按输出结构给足）。

## ⭐ 总问（最重要）

**这四条里哪一条最可能带来「新的、更隐蔽的问题」？为什么？**
⚠ 并请指一条我**根本没想到**的维度（一句话）。"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 12000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-verdict-plans-critique-20260926.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-26 深夜，第二轮）：**挑做法** —— 不是重问方向\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部细节、⛔ 不含任何凭据）。\n"
        "> ⭐ 用户 2026-09-26 逐字：「**仍待你点头：问 deep seek，结合你的深度思考**」\n"
        "> ⭐ 之所以是**第二轮**：第一轮（`deepseek-verdict-pending-five-20260926.md`）已给方向并被采纳；\n"
        "> ⚠ **同一件事重问方向 = 浪费**（本仓规矩：⛔ 不重复问已裁的）⇒ ⭐ 本轮改为**请它挑【已经写好的做法】**。\n"
        "> ⭐ 四条做法**都带上了我自己的顾虑**（⚠ 其中 (4) 的顾虑是「**可见阈值会被优化掉**」）。\n>\n"
        "> ⭐ **关键实测基础**（⛔ 非推断）：台账 332 行 · **空返回 5 次（1.5%）** · **截断 7 次**；\n"
        "> 4 天前已在一个调用点查明根因并改好，⚠ **另 15+ 处未改**（`max_tokens` 200~600）。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
