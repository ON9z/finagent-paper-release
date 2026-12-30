# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v4（⚠️ 攻击 vol target 与实测成本）。

## ⚠️ 为什么（⚠️ 用户第 5 条 + 第 4 条）
```
⚠️ 我最新加了两个改进：
   ① ⭐ **波动率目标化**（⚠️ IR 7.09→9.01 · 回撤 −44%）
   ② ⭐ **成本从 2×1tick 改为实测 1.8 bps**（⚠️ 效应/成本 7.4→19.5）
⇒ ⚠️ 而它们的证据基础比主因子【弱得多】
   ⚠️ vol target：⭐ 只 1 个 OOS 切分 · ⚠️ 逐年 6/9
   ⚠️ 实测成本：⭐ 只 **3 笔**样本！
⇒ ⭐ **让 LLM 攻击它们** ✓
```
"""
from __future__ import annotations

import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

Q = """我在中国期货模拟大赛的量化策略研究。主因子已充分验证（下面会给），但我最近加了两个【证据较弱的改进】，请你重点攻击这两个。

【主因子（已验证）】用 NYMEX 原油(CL)日收益符号决定国内能源系品种方向，|CL ret|>1% 才做。品种：lu(低硫燃油)+fu(燃油) 等权。进场在信号日21:00夜盘，出场次日15:00。2018-2026：年化+57.6%、t=+18.48、IR=8.20、最大回撤-3.51%、胜率67.7%。七重验证：品种宇宙置换p=0.0100、同期比较p=0.0043、逐年10/11、留一法(只lu t=+16.01/只fu t=+13.02)、置换检验p=0.0020、滚动选品(无前视)t=+23.07、spanning test α=+0.596%/日 t=+15.18。

【改进1：波动率目标化】仓位 = 基础手数 × clip(中位波动/当前波动, 0.5, 2.0)，波动=CL的20日收益标准差，中位用截至信号日的历史中位数。
证据：固定0.25x 年化+55.1% IR 7.51 回撤-4.65%；vol target 年化+57.5% IR 8.45 回撤-2.61%。
唯一OOS切分(2018-2022训练/2023-2026验证)：基准 IR 7.09 回撤-4.65%；vol target IR 9.01 回撤-2.61%。
逐年：vol target 回撤更小 6/9 年，但 2022 年收益从+67.2%降到+51.2%、2026 从+30.8%降到+23.0%。

【改进2：成本假设】我把往返成本从"手续费+2×1tick价差"(lu 3.91bps/fu 5.56bps)改为"手续费+实测滑点1.8bps"(lu 2.00/fu 2.80)。依据是我3笔真实成交：(hc)成交价=分钟close(0.00bps)、(rb)+3.25bps、(bu)+2.13bps，平均约1.8bps。
效应/成本比从 7.4 升到 19.5（我的判据需>10）。

【平台事实】官方保证金率 lu/fu = 18%。maxDrawdown 是【单日】口径（不是累计）。滑动成本只3笔样本。

请回答（每条要具体、技术性、可执行）：
1. 波动率目标化在这里最可能是什么陷阱？我的 OOS 切分只有1个，够吗？该怎么做？
2. clip 上下限 0.5~2.0 是我选的，这算不算过拟合？怎么检验？
3. 用"历史中位数"作目标波动率是否合理？如果波动率长期漂移会怎样？
4. 3笔成交估计滑点，统计上完全不可靠。我该如何正确地估计执行成本？在只有3笔的情况下，应该保守假设什么？
5. vol target 在 2022 和 2026 削减了收益——这两个年份有什么共同点？这是否说明 vol target 在【趋势年】有害？
6. 我的"效应/成本>10"判据本身合理吗？还是我一直在用一个错误的判据自我安慰？
7. 还有什么我完全没想到的？

直接、技术性、具体。用中文。"""


def main() -> int:
    from src.agent.llm_client import LLMClient
    print("⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v4（⚠ 攻击 vol target 与实测成本）")
    print("═" * 104)
    c = LLMClient(provider="deepseek", model="deepseek-chat", temperature=0.3,
                  max_tokens=3500, timeout=240, task="futures_cup_vol_target_review",
                  origin="experiment")   # 账本 A131：离线审稿实验，⛔ 不是生产
    try:
        ans = c.chat(Q, system="你是极其严格的量化研究审稿人，专找统计与方法论缺陷，"
                               "熟悉波动率目标化、执行成本建模与多重检验。"
                               "直接、技术性、具体、不客套。用中文回答。")
        print(ans)
        (ROOT / "logs" / "llm_voltarget_review.md").write_text(ans, encoding="utf-8")
        print()
        print("  ✅ 已写 logs/llm_voltarget_review.md")
    except Exception as e:
        print("  ⛔ %s" % str(e)[:150])
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
