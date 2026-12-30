# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v3（⚠️ 攻击【能源系专一化】这个新假设）。

## ⚠️ 为什么（⚠️ 用户第 5 条：网络/文献/顾问）
```
⭐ 新发现：⭐ 核心能源（sc/lu/fu/bu）年化 **39.8%** · IR **5.85** · 逐年 **11/11** · 置换 p=0.0050
⚠️ 而全品种只 3.8% ⇒ ⚠️ **我怀疑其中有选择偏差或遗漏**
⇒ ⭐ **让 LLM 攻击它** ✓
```
"""
from __future__ import annotations

import pathlib
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

BASE = """我在做中国期货模拟大赛的因子研究。我的核心发现：

【因子】外盘领先：用 NYMEX 原油(CL)的日收益符号决定国内品种方向，|CL ret|>1% 才做，进场在次日09:00开盘（或夜盘21:00），出场在当日15:00。

【专一化】我把它做在【核心能源系】4个品种上：sc(国内原油)、lu(低硫燃油)、fu(燃油)、bu(沥青)。
结果（0.25x杠杆，逐品种真实成本=手续费+2×1tick价差）：
- 核心能源4个：日数1526 · 日均+0.159% · t=+15.43 · 年化+38.9% · IR+6.17 · 最大回撤-4.10%
- 全品种58个：日数1548 · 日均+0.011% · t=+2.66 · 年化+2.8% · IR+1.06 · 最大回撤-5.25%
- 剔交割月(公历1/5/9/10月)后核心能源：年化+39.8% · IR+5.85 · t=+12.21
- 逐年11/11为正（2016到2026）
- 留一法：剔sc ⇒ t=+13.46；剔lu ⇒ +14.62；剔fu ⇒ +15.74；剔bu ⇒ +16.37（都不跨0）
- 置换检验(打乱CL信号200次)：真实t=+15.43，置换t范围-4.32~+1.16，p=0.0050

【我已排除的】1)换月污染 2)涨跌停不可执行 3)进场时刻敏感性(21:00/21:01/21:05/VWAP都不衰减) 4)流动性分层(高流动层IR更高) 5)极端日驱动 6)多重比较(置换Reality Check通过)

【数据】主连日线(KQ.m@，未复权)+tqsdk 1分钟线。CL数据来自akshare futures_foreign_hist。

请回答以下问题，每条都要具体、技术性、可执行：

1. 这个"能源系专一化"里，最可能的选择偏差是什么？我该怎么检验？
2. 4个品种的样本只有1526个交易日，但它们是高度相关的（都是原油下游）——这会让t=+15.43被高估多少？怎么正确计算有效样本？
3. 我该用什么方法检验"专一化 vs 分散化"的优劣？给出具体的统计检验。
4. 中国期货市场上，"用外盘原油预测国内能源系"这个策略在公开文献或业界是否已知？如果是，通常报告什么夏普比率？我的IR=6.17是否不可信？
5. sc(原油)一手名义711,000元，我的账户500万，0.25x杠杆下只能持1手sc。这种整数手约束对策略的影响有多大？怎么量化？
6. 还有什么我完全没想到的失效模式？

请直接、技术性、具体。用中文。"""


def main() -> int:
    from src.agent.llm_client import LLMClient
    print("⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v3（⚠ 攻击能源系专一化）")
    print("═" * 104)
    c = LLMClient(provider="deepseek", model="deepseek-chat", temperature=0.3,
                  max_tokens=3000, timeout=200, task="futures_cup_energy_review",
                  origin="experiment")   # 账本 A131：离线审稿实验，⛔ 不是生产
    try:
        ans = c.chat(BASE, system="你是极其严格的量化研究审稿人与期货从业者，"
                                  "专找统计与方法论缺陷，也熟悉中国期货市场的实务与文献。"
                                  "直接、技术性、具体、不客套。用中文回答。")
        print(ans)
        (ROOT / "logs" / "llm_energy_review.md").write_text(ans, encoding="utf-8")
        print()
        print("  ✅ 已写 logs/llm_energy_review.md")
    except Exception as e:
        print("  ⛔ %s" % str(e)[:150])
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
