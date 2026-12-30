# -*- coding: utf-8 -*-
"""问 DeepSeek：账本 `#163` 步骤② —— 「LLM 空返回 / 推理吃光」这一类的**修复形状**该怎么选。

⚠ 纪律（照抄 `_ask_deepseek_a115_shape_20261006.py`）：
  ⛔ 不打印凭据（只打长度）；空/截断 ⇒ **拒绝落盘**；提问已**抽象化**（⛔ 无绝对路径 / 无凭据）。
⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界，动手前先问；判『不需要问』也要写下理由」。
⚠ 喂给顾问的事实**逐条自核过**（见下面「先量后问」；⚙ 本笔全部为 2026-10-06 一手只读实测）。

## 先量后问（已实测，不是转述）

· `LLMClient.chat()` 的返回是**逐字透传**：`return body["choices"][0]["message"]["content"]`
  —— **没有空值检查、没有长度检查**。
· `_completion(payload, task)` 的重试只覆盖三类：`Timeout` / `HTTPError`（5xx、429）/
  `ConnectionError`。⇒ ⭐ **HTTP 200 + content 为空 + `finish_reason='length'` 这一类【不重试】。**
· 观测（只读线上调用日志表，2,643 行 / 跨 15 天）：`finish_reason='length'` 共 **10 行**，
  其中 **7 行 `empty_content=1`**（另有 3 行非空）。
· ⚠ 决定性的一条：这 10 行里有 **4 行的预算本来就很大却仍是 0 字** —— `2000` 两行、`1000` 一行、
  **`3000` 一行**，`response_chars` 全是 `0`。⇒ 「把预算抬高」这条处方**实测不足**
  （⚠ 边界：**只测到 3000，更高未测**）。
· ⚠ 另一条：**同一个 182 字符的 prompt** 在相隔 **13 天**的两个时刻**两次完全同形地失败**
  （都是 `response_chars=0` / `length` / `empty_content=1`）；而紧跟在它后面的 243 字 prompt
  一次成功（回复 1312 字）、一次失败。⇒ 看起来**是这批 prompt 触发的**，像「推理打转吃光预算」。
· 同一族的上一条账本项（`#158`，已收口）当时的修法是**逐调用点**的：
  `if not body or len(body) < 20: body = None` ⇒ 走该调用方自己的降级路径。
· 调用面：该客户端有 **26 个调用点**（分布在生产源码 / 脚本 / 评测），
  ⚠ 其中**有些本来就该返回很短的东西**（JSON 分类器、yes/no、单个数字）。
"""

import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261006" / "deepseek-163-empty-response-20261006.md"

Q = """你是资深 Python 后端 + LLM 应用工程师。请给我一个**修复形状**的裁决与理由。
先复述你从我给的事实里读到的约束，再回答。

## 背景（一个长期在 Windows 上单机跑的量化系统，单进程；所有 LLM 调用走同一个客户端类）

客户端有两个公开入口（其实是一个下层方法加两个薄壳），签名近似：

    def _completion(self, payload, task=None) -> dict:   # 发 HTTP，返回原始 body
    def chat(self, prompt, system=None, temperature=None, max_tokens=None,
             json_mode=False, task=None) -> str:         # 返回 message.content
    def chat_structured(self, prompt, schema, ..., retry=1) -> dict   # 只对「schema 不合法」重试

## 已实测的事实（都在真实运行日志上核实过，不是推测）

1. `chat()` 的返回是**逐字透传** `body["choices"][0]["message"]["content"]` ——
   **没有空值检查、没有长度检查**。

2. 下层 `_completion` 的自动重试**只覆盖三类**：超时 / HTTP 5xx（含 429）/ 连接错误。
   ⇒ **HTTP 200 但内容为空、且 `finish_reason == "length"` 这一类，完全不重试**，
   直接把空串返回给调用方。

3. 只读线上调用日志（2,643 行，跨 15 天）实测：`finish_reason == "length"` 共 10 行，
   其中 7 行内容为空。⚠ 关键：这 10 行里有 4 行**预算本来已经很大**（2000 / 2000 / 1000 / 3000
   输出 token），而 `response_chars` 仍然是 **0**。⇒ 「把 max_tokens 抬高」这条处方实测不足
   （只测到 3000，更高未测）。

4. ⚠ 同一个 **182 字符的 prompt**，在相隔 **13 天**的两个时刻**两次完全同形失败**
   （都是 0 字符输出 / finish_reason=length / empty=1）；而**紧随其后**的 243 字符 prompt
   一次成功（1312 字符）、一次失败。⇒ 现象上更像「**这批 prompt 让模型推理打转、把预算吃光**」，
   ⛔ 不是「预算给小了」。

5. 这个 provider 的模型是**带思维链的推理模型**：token 先被推理消耗，剩下的才给正文。

6. 同一族的上一条账本项曾经以**逐调用点**的方式修过：
   `if not body or len(body) < 20: body = None`，然后走**那个调用方自己**的降级路径。

7. 该客户端有 **26 个调用点**（生产源码 / 一次性脚本 / 评测 harness）。
   ⚠ 其中**有些本来就该返回很短的东西**（严格 JSON 分类器、yes/no、单个数字）。

8. 本项目的硬纪律（我按它提问，也请你把答案落在这个框架里）：
   · 「**接线的判据是：它真的出现在被消费的输出里了吗**」—— ⛔ 只看「代码里加了守卫」不算。
   · 「**按你看见过的那一次失败造的守卫，只在那个方向上有效**」。
   · 加任何「如果 X 就 Y」的守卫/熔断/降级时，必须能回答：**X 是【我见过】的那一种，
     还是我【定义】的那一类？**
   · 「**半个修复比没有修复更误导**」。

## 请你回答（逐条，给理由，允许说「证据不足，先别改」）

**Q1 落点**：这条守卫该放在**客户端层**（下层方法里），还是**调用点层**（像第 6 条那样逐个改）？
   客户端层的**爆炸半径**具体是什么（结合第 7 条）？有没有第三种落点？

**Q2 动作**：若放在客户端层，遇到「HTTP 200 + 空内容 + finish_reason=length」时应该
   (a) 重试、(b) 抛异常、(c) 返回哨兵值、(d) 什么都不做只记日志 —— 选哪个？
   若选重试：**重试什么变了**？（同样的 prompt + 同样的参数重发，凭什么这次不空？
   如果答案是「抬高 max_tokens」，第 3 条已经把这条路削弱了。）
   如果有需要改参数的智能重试，请给出**可证伪的失败模式**。

**Q3 怎么区分**：「本来就该很短」（第 7 条）与「被推理吃光」这两者，在**不引入新元数据**的前提下
   分得开吗？如果分不开，最小需要加什么？

**Q4 根因**：结合第 4、5 条，你认为更可能的根因是什么？如果有**比「加兜底」更靠上游**的修法
   （例如：对推理模型不设 `max_tokens`、或设一个下限、或换一种 prompt 结构、
   或把「推理 token 与正文 token」在协议层分开），请给出来，并说明它在第 3 条的事实下为何更强/更弱。

**Q5 判据**：这个修复完成后，**「做完」长什么样**？请给一条**能拿已知坏样本喂进去、
   它必须变红**的判据（本项目要求：新守卫必须拿已知坏版本喂一遍证明会红，
   且要区分「它跑了」和「它真的出现在被消费的输出里」）。

**Q6 反对意见**：如果你认为**现在最该做的其实是「不改客户端」**，请直接说，并给理由
   （本项目有「机制冻结」纪律：改机制需要触发条件）。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); print(c[:400]); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-06）：账本 `#163` 步骤② —— 「LLM 空返回 / 推理吃光」的**修复形状**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含绝对路径/真实标识符）。\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。\n"
        "> ⚠ 由来：账本 `#163` 步骤②（① 的 `task` 传播已于 2026-10-06 实测【已交付】）。\n"
        "> ⚠ 喂给它的事实**逐条自核过**（见脚本 docstring 的「先量后问」）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
