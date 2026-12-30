# -*- coding: utf-8 -*-
"""问 DeepSeek（第三轮）：**机制拖累速度**要「解决」—— 怎么在不删内容的前提下压缩自动加载面，
并给出可证明「检索没变差」的判据。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ 顺序按用户要求（第三次点名）：**网络/文献/开源 → 问 DeepSeek → 我的深度思考 → 更新设计文档**。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-shrink-autoload-20260929.md"

Q = """⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。我这次是**带着检索结果**来的，请你复核并给**落地形状**。

【场景】单人-单机长期自动化系统，一个 Agent 会话式协作多日。用户原话：
「**诊断『机制拖累速度』必须优化解决，提高效率，优化 token，减少冗余等等**」
（⚠ 我此前只做了**诊断**，⛔ 没解决 —— 这次要落地。）

════ 我实测的数（⛔ 不是印象）════
| 项 | 值 | 频率 |
|---|---|---|
| 项目指令文件 | 11.1 KB | 每会话自动加载 |
| ⭐ 记忆索引 A | **33.9 KB / 126 行**（⚠ 均 **275 字节/行**） | 每会话自动加载 |
| ⭐ 记忆索引 B | **18.4 KB / 122 行** | 每会话自动加载 |
| ⇒ 自动加载合计 | ⭐ **52.3 KB**（⚠ 两者都是「**每行一段散文**」） | 固定税 |
| 全量索引 | 96.6 KB | 按需 |
| 跨轮接手（已改） | 993,873 → **1,609 字节**，且不再随轮次增长 | 接手时 |
| 提交前钩子 | **35,818 字节**的 shell 脚本 | 每次提交 |
| 启动钩子链 | **3.46 s** | 每次开窗 |
| ⭐ **本会话 64 笔提交里「机制类」= 49 笔** | ⚠ **77%** | — |

════ 我这次检索到的三份来源（⚠ 请判我读得对不对，特别是【能证明什么/不能证明什么】）════
**S1. 一个开放格式的官网**（该格式被 6 万多个开源项目使用，用途是「给编码 Agent 的指令文件」）
它给的**示例只有约 10 行**，并说这种文件应当**简洁、可预测、agent-focused**。
⚠ 我认为它证明的是「**社区惯例是简洁**」，⛔ **不证明「简洁在我的场景更好**」。

**S2. 一家模型厂商的「记忆/指令」官方文档**（我逐字摘）
- ⭐「**Size: target under 200 lines per instructions file. Longer files consume more context and reduce adherence.**」
- ⭐「auto memory 每会话**加载前 200 行或 25KB**」
- ⭐「**use path-scoped rules so instructions load only when the agent works with matching files**」
- ⭐「it treats them as **context, not enforced configuration**. To block an action regardless of what the model
   decides, use a **pre-execution hook** instead」
- ⭐「若一条是**多步流程**、或**只与代码库的某一部分有关** ⇒ **移到 skill 或路径作用域的规则里**」
⚠ 我的索引 A **字节超 25KB**（33.9 KB）但**行数未超**（126 < 200）。
⚠ ⚠ **文档写的是「前 200 行 **或** 25KB」，而那个「或」的绑定关系我【没核】** ⇒ **我不据此断言它被截断**。

**S3. 一份公开的长上下文劣化研究**：主流基准上模型近满分 ⇒ 人们以为没问题；
⚠ 而那种基准**本质是简单检索/字面匹配**，不能代表真实任务；受控最小条件下**输入变长仍然退化**。

════ 问题 ════
【Q1】⭐ S1/S2/S3 我各自的「能证明/不能证明」判对了吗？⚠ 请指出我**又**把哪条读成了它证明不了的东西。
【Q2】⭐⭐ **落地形状**：怎么在 ⛔ **不删任何内容** 的前提下，把**每会话自动加载的 52.3 KB**
  压下来？⚠ 硬约束：
  · **内容本身不许丢**（本仓铁律：**治长度不能做成删内容；削减的默认手段是【分层】，不是移除**）
  · ⚠ **而且要能与「按需检索」配套**（既有的检索纪律是「先用目录清单列名字，再 grep」）
  · ⭐ 我怀疑的病：**「每行是一段 275 字节的散文」** —— 那一行既要**当指针**又要**当摘要**。
  ⇒ 请给**具体的字段结构**与**一行应该长什么样**（给一个真实形状的例子）。
【Q3】⭐⭐ **怎么证明「压缩后检索没变差」**？⚠ 我需要一个**能当场跑**的判据，
  ⛔ 不要「人工看看」。⚠ 我手上的素材：索引里的**每一行都指向一个 .md 文件**，
  而每个 .md 有自己的**元数据头**（名称/描述/类型）。
  ⇒ 请给**冻结回放集**的具体构造法（⚠ 顾问上一轮说：**没有它，改任何东西都会被「感觉」骗**）。
【Q4】⭐ **优先级**：在「减少时间 / 优化 token / 减少冗余 / 防幻觉」四者冲突时，这次先动哪个？
  ⭐ 并且：⚠ **「77% 的提交是机制」这个数要怎么读**？（⚠ 我担心它是个**代理量**。）
【Q5】⚠ **我漏了什么**？（请主动列。）
【Q6】⚠ **为假条件**：什么观察会证明你给的方案是错的？

════ 共同约束 ════
· 单人系统，注意力是唯一稀缺资源 ⇒ 便宜可维护，⛔ 不接受「要天天盯」。
· 元规则：**先量再改**·「跑了」≠「数据变了」·⛔ 不许静默降级。
· ⚠ 我已付代价：「**我自编了尺子**」（旁边有权威判据时自己造了个未校准的版本）·
  「**以有限推全域**」（拿一个来源/实例/样本/代理量推出全域论断，然后当真）。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）"); print(rc[-600:] if rc else ""); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第三轮）：把自动加载面压下来 —— 不删内容、且能证明检索没变差\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 顺序按用户要求（**第三次点名**）：**网络/文献/开源 → 问 DeepSeek → 我的深度思考 → 更新设计文档**。\n"
        "> ⚠ 通路记录：搜索池仍降级 ⇒ **直连 curl**（实测 200 / 0.4–3.1 s）取到 S1/S2；\n"
        ">   S3 由上一轮取到。⚠ 一条 307 未跟随到底（厂商 research 页），**未读**。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
