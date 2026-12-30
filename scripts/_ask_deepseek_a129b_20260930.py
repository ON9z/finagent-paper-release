# -*- coding: utf-8 -*-
"""问 DeepSeek：用户点名「本地 3B」，而那份裁定的前置（规则层）实测不存在 —— 怎么办。

⚠ 提问已抽象化（⛔ 不含项目内部路径 / id / 凭据）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-a129b-20260930.md"

Q = """⭐ 直接给**判决与动作**，⛔ 不要长篇推理。我要一个**在「用户已点名」与「前置不存在」之间**的处置。

【场景】单人维护、长期自动运行的量化分析系统。⭐ 它有一条**冻结合同**：机制变更默认冻结，
⭐ 只有三类解冻：① **人类明确指令** ② 可复现的任务阻塞 ③ 安全事故。

【涉及的一件事（下称 **A**）：把某个「格式层」从云端大模型下沉到**本地 3B 小模型**】
⭐ **三天前有一份外部裁定（也是我请的，⚠ 同一位顾问）**，它的结论逐字是：
- ⭐ **「『格式层下沉』现在不该做，排在『规则层校验/重试』之后」**
- ⭐ **排序判据**：**P0** = 是否解除「唯一 alpha 杠杆」的阻塞 / 产生可复跑反馈？（是 ⇒ 先做）·
  **P1** = 是否确定性、零训练、可立即验证？（是 ⇒ 先做）· **P2** = 是否只是降本/降延迟？（是 ⇒ 后做）
  ⇒ ⭐ **「规则层满足 P0+P1；格式下沉只满足 P2」**
- ⭐ **执行序**：**规则验证器 / 重试 / 回退 → 埋点＋黄金集 → 格式层影子 / 灰度 → 再谈下沉 / 训练**
- ⭐ **切流 Gate**：**「无 validator、无 shadow diff、无 cloud fallback ⇒ ⛔ 不切流」**
- ⭐ **若做**：**主选 (B) 云端小模型**；**（A) 本地 3B 只做「纯格式子集」的影子/降级，且必须规则兜底**；
  ⛔ **工具路由不选 A**（⚠ 本机实测该小模型的 `tool_call` = **7/10 = 70%** ⇒ 约 **30%** 风险）
- ⭐ **(A) 的升级门槛**（⚠ 须在**冻结金集**上）：`tool exact ≥98%` · `schema after retry ≥99.5%` · `语义错 <0.5%`
- ⚠ **强制**：A 上线必须有 **1 次重试 ＋ 云端 fallback ＋ 自动回滚**
- ⚠⚠ **最易忽略的隐藏代价**（它逐字）：「本地输出『**合法但语义错**』会**静默污染**反馈、标签、缓存和
  后续评估/训练 ⇒ 省下的 API 费可能小于清洗污染 ＋ 双路径维护的成本」

【⚠ 而【今天】用户点了一句话】
⭐ 用户今天的原话（针对 A）：**「本地 3B」** ⇒ ⭐ 即：**他选了 (A) 那一条**。
⚠ 而按本仓的冻结合同，这句话是「**人类明确指令**」= 三类解冻之一 ✓

【⚠ 而【本笔】的一手实测（⚠ 关键）】
⭐ **那份裁定说的那个前置 —— 「规则层校验/重试」—— 我查了，它【不存在】**：
- ⚠ 我 `grep` 了那个路由模块：里面**只有【注释】提到「格式层」这个概念**，⛔ **没有任何
  `validator` / `retry` / `fallback` 函数**（⚠ 按函数名 grep 全空）
- ⚠⚠ **全仓** grep `validate_json` / `json_validator` / `schema_valid` ⇒ **零命中**
⇒ ⭐⭐ **即：那份裁定的【执行序第一步】（规则验证器）【根本还没做】** ⚠
⇒ ⚠ **而它自己的切流 Gate 逐字是**：「**无 validator、无 shadow diff、无 cloud fallback ⇒ ⛔ 不切流**」

## 请你判（⭐ 每条给「怎么做」，⛔ 不要原理）

**Q1.** ⭐⭐ **核心**：⭐ **用户点名做 (A)，而 A 自己的前置（规则层）不存在** ⇒
⭐ **我该①先建规则层（按那份执行序），还是②按用户的字面直接做 (A) 的影子/降级？**
⚠ 我的倾向：**先建规则层** —— ⚠ 因为那份裁定逐字说 **(A) 必须【规则兜底】**，
⚠ **而规则层不存在 ⇒ 「规则兜底」这个词【没有对象】** ⇒ ⭐ **做出来的 (A) 是【没有兜底的 A】** ⚠
⭐ **请批判**：⚠ **我是不是在用「顾问的话」挡「用户的话」**？（⚠ 两者都是人给的授权类输入）

**Q2.** ⭐ **如果该先建规则层**：⭐ 它的**最小形态**是什么？⚠ 我的候选：
**一个纯函数** `validate(payload) -> (ok, reason)`（⚠ 查 JSON 语法 / schema / 字段缺失 / 非法工具名 /
参数类型 —— ⭐ 即那份裁定逐字列的「**可被规则层检出**」那几条）＋ **一次重试** ＋ **回退到云端** ⇒
⭐ **它不需要模型、不需要训练、可立即用金集验证** ✓ ⚠ **请批判并给更小的。**

**Q3.** ⭐ **「用户点名」与「前置不存在」的关系**：⚠ **如果我先建规则层再回头做 (A)**，
⭐ **那算不算「没执行用户的指令」？** ⚠ 我该怎么**在报告里措辞**，才能让用户看出
「**我不是没做，而是做了 A 的【前置】**」？⭐ 请给一句话的形状。

**Q4.** ⭐ **如果用户其实想的是「就试一下本地 3B 行不行」**（⚠ 探索性质，不打算切流）
⇒ ⭐ **那有没有一种【不违反任何 Gate 的试法】**？⚠ 我的候选：
**影子跑**（⚠ 只在本地记录「如果用它，它会输出什么」＋ 与云端输出 diff，⛔ 一行都不写进任何被消费的地方）✓

**Q5.** ⭐ 我漏了什么？
"""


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
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-30）：用户点名「本地 3B」，而它的前置实测不存在\n\n"
        "> ⚠ 提问已**抽象化**。⚠ 顺序按用户授权：**先检索 → 再问 DeepSeek → 最后我的深度思考**。\n"
        "> ⚠ 检索通路记录：`search` 结果见文件末尾附注（⚠ 若无关 ⇒ 记「通路没给出可用证据」，\n"
        ">   ⛔ 不写成「没有文献」）✓\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
