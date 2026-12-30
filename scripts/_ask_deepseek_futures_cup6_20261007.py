# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（第六次）：言语反馈回路 + 在线权重，设计对不对？"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-futures-cup-6-20261007.md"

Q = """你是资深量化/LLM 交易系统顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 我照文献做了什么

读了 [An Adaptive Multi-Agent Bitcoin Trading System](https://ar5iv.labs.arxiv.org/html/2510.08068v1)
（LLM 多智能体，言语反馈机制）。它的**关键负结果**逐字：
> 「`Signals`（读文本）因反馈改善；`Quants`/`Decision`（读数字）**不受影响** ——
>  因为它们需要**结构化的数值调整**，而不是高层散文」

⭐ 我据此把系统分成两层，**分工明确**：
- **数值信号层**（10 个族：动量/反转/波动/持仓/量能/突破/carry/basis/EDB 宏观/LLM 状态）
  ⇒ ⚠ 实测**无一族过 |t|>2**；最好的 F2 单笔 t=3.02 但**组合回撤 17~22% 压不下去**
  ⇒ ⭐ 这一层**只求"攒够 60 个有效交易日"**（⚠ 赛事硬门槛）
- **新闻/文本层** ⇒ ⭐ **新建**，且反馈只加在这里

**已建成**（⚠ 全部跑通）：
1. `futures_news_shmet()`（实时商品快讯，⚠ 只有最近 100 条、**无历史**）
2. 新闻 → LLM ⇒ `{commodity, direction(±1/0), confidence, why}`（⚠ 限从 86 个库里真有的品种里选）
3. ⭐ **反馈回路**：每日让 LLM 评「**推理是否与【它当时可见的输入】一致**」（⛔ 不看盈亏），
   产出 ≤300 字的「注入准则」⇒ **接到次日的 system prompt**
4. ⭐ 两条**硬约束**（照文献的设计警告）：⛔ 禁止建议技术指标（它看不到）；
   ⛔ 禁止给具体仓位/权重（⚠ 我**硬校验**：命中"均线/RSI/仓位/权重/%/手"等词就**拒写注入**）
5. 周期反馈用**模板**（⛔ 不用 LLM，⚠ 照文献做法）

**首日实测**：评价 10 条 ⇒ 指出**推理不一致 3 条**，理由如
「**IIF 同一数据重复计数并分派 IF/IC**」「权益与债券资金流处理不对称」；
注入 171 字，通过禁止词校验。累计 15 条判断（看多 3 / 看空 2 / **判无关 10**）。

## 硬约束
- ⛔ **新闻无历史** ⇒ **无法回测** ⇒ ⭐ 只能**前瞻累积**（⚠ 我如实标了）
- 数据：日线 88 品种 + 逐合约结算价 + 现货/基差 + 217 个宏观指标(EDB) + 实时快讯
- 赛事 6 个月、虚拟 500 万、评分 = 收益类 80% + 回撤 20%
- ⭐ 门槛：月度**有效交易日≥10**、全赛程**≥60**（⚠ 未达标不入排名样本）
- 后端**从 14:25 起持续 503（已 7 小时）** ⇒ **到今天为止一笔都没交易**

## 请裁四件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ 我把反馈**只加在新闻层**、数值层用**在线权重**，这个分工**对不对**？
⚠ 我担心一件事：**新闻层无历史 ⇒ 反馈的效果永远无法被验证**（⚠ 只能靠"命中率"慢慢攒）
⇒ ⭐ 那这算不算"**做了但没法知道有没有用**"？⚠ 若算，**该怎么办**？

**Q2.** ⭐⭐ **在线权重**：我打算用 **exponential weights**（无悔算法）在数值层动态配权，
⭐ 目的是**治我先前"离线网格搜权重 = 在留出段过拟合"的病**。
⚠ 请判：**在"所有族都不过 t>2"的前提下，在线配权还有意义吗**？
⭐ 若有，给**具体形式**（学习率怎么定、初始化怎么定、多久重估）——
⛔ 不要给"可以考虑"，要数字。

**Q3.** ⚠⚠ **我的反馈判据是"推理与输入是否一致"**（⚠ 照文献），
⭐ 但**这个判据本身会不会被"刷"**？—— 即：LLM 反思员和判断员是**同一个模型**，
⚠ 它可能给出**自我一致但无信息**的判断，而反思员会说"一致" ✓
⇒ ⭐ 请判：**要不要换一个可外验的判据**？⚠ 若换，换成什么？

**Q4.** ⭐ **在后端持续 503、明天开盘的情况下**，我这 6 个月最该保的是什么？
⚠ 我的现有政策：只求**攒够 60 个有效交易日**（⚠ 极小仓位），收益项认输。
⭐ 请判这个政策**要不要调**，⚠ 特别是：**若后端连开盘都恢复不了**，该做什么？

## 输出要求
⭐ 每问先结论，再一次理由，再一个动作。⛔ 不要复述我的数据。⚠ 全文 ≤1300 字。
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
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))
    if not c or ch.get("finish_reason") == "length":
        print("⛔ 空/截断 ⇒ 不落盘")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 顾问（第六次，2026-10-07）：言语反馈回路 + 在线权重，设计对不对\n\n"
        "> ⚠ 提问已抽象化。\n\n## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
