# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v2（⚠️ 逐问调用 · ⛔ 不一次塞太长）。

## ⚠️ v1 的问题（⚠️ 照实）
```
⚠️ 我把 7 个问题 + 全部证据塞进一次 prompt ⇒ ⭐ DeepSeek 返回 < 200 字符
⇒ ⭐ 可能是长度/截断 ⇒ ⭐ 改成【逐问独立调用】✓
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

BASE = """我在做中国期货模拟大赛的因子研究。我的两个因子：

【因子A 外盘领先】用 NYMEX 原油当日收益正负决定国内商品方向，|CL ret|>1% 才做。
证据：四重OOS 训练t=+23.6/OOS+20.4/近3年+17.1/holdout+18.5。分钟级夜盘段+0.2054% t=+24.05（按天聚类+9.29）。
时点L1 t=+31.4。流动性分层：高流动层年化+30.07% IR+2.30 t=+14.66；中+11.33% IR+1.24；低+21.37% IR+2.30。

【因子B 横截面相对强弱逆】每日算各品种当日段收益减全市场均值得 rel，取|rel|最大前K个，方向取反。
证据：分档单调 |rel|≥0 −0.0008% t=−0.22；≥1% +0.0270% t=+3.21；≥2% +0.0599% t=+3.25；≥3% +0.0970% t=+2.68。
随机化打乱信号200次 p=0.0050（0/200）。BH-FDR 4/5阈值过。时间OOS 训练+0.0177%(t=1.16)→OOS+0.0449%(t=+2.17)。
流动性分层只2/3过。逐年只有2022(t=+2.49)和2025(t=+3.14)显著，2017-2020全为负。

数据：主连日线 KQ.m@（未复权，换月有假跳空）+ tqsdk 1分钟线。成本单边2bps。
执行：夜盘21:00开盘价建仓 / 次日开盘价建仓。中国商品期货。
"""

QS = [
    ("Q1 未检验的失效模式",
     "这两个因子里，还有哪些【我没有检验过】的失效模式？逐条列出每条并给出【具体可执行的检验方法】。"),
    ("Q2 成本假设",
     "中国商品期货的真实交易成本是多少（手续费+滑点+冲击成本，按 bps 表示）？我的单边2bps假设是否过低？给出具体数值和来源依据。"),
    ("Q3 执行与微观结构",
     "用【夜盘21:00开盘价】建仓（因子A）和【次日开盘价】建仓（因子B），各有什么微观结构与执行层面的致命问题？中国商品期货夜盘开盘的流动性和价格发现效率如何？"),
    ("Q4 逐年只2年显著",
     "因子B的逐年只有2年显著（2022和2025），2017-2020全为负。这是致命伤吗？有没有别的证据可以弥补？如果不能弥补，正确的做法是什么？"),
    ("Q5 可疑的相等IR",
     "因子A的高流动层IR=+2.30和低流动层IR=+2.30完全相等，这是巧合还是可疑信号？"),
    ("Q6 我漏掉的因子族",
     "中国商品期货上有哪些【公开文献/业界公认有效】的因子族是我完全没试过的？给出具体因子名称、构造方式和预期方向。至少5个。"),
    ("Q7 系统性错误",
     "我的方法论里最可能【系统性出错】的地方是哪个？请指出一个最可能的，并说明它会如何导致我反复犯错（我已经犯过4次同类错误：流动性假象、伪独立样本、小样本、重言式）。"),
]


def main() -> int:
    from src.agent.llm_client import LLMClient
    print("⭐⭐⭐⭐⭐ LLM 魔鬼代言人 v2（⚠ 逐问调用）")
    print("═" * 104)
    c = LLMClient(provider="deepseek", model="deepseek-chat", temperature=0.3, max_tokens=2500, timeout=180,
                  task="futures_cup_review",
                  origin="experiment")   # 账本 A131：离线审稿实验，⛔ 不是生产
    out_all = ["# LLM 魔鬼代言人审稿（DeepSeek deepseek-flash）\n"]
    for name, q in QS:
        print()
        print("── %s ──" % name)
        try:
            ans = c.chat(BASE + "\n\n问题：" + q,
                         system="你是极其严格的量化研究审稿人，专找统计与方法论缺陷。"
                                "直接、技术性、具体、不客套。用中文回答，不要复述我的证据。")
            print(ans if ans else "  ⚠ 空回答")
            out_all.append("\n## %s\n\n%s\n" % (name, ans or "（空）"))
        except Exception as e:
            print("  ⛔ %s" % str(e)[:120])
            out_all.append("\n## %s\n\n⛔ 调用失败：%s\n" % (name, str(e)[:120]))
        time.sleep(1.0)
    (ROOT / "logs" / "llm_adversarial_review.md").write_text("\n".join(out_all),
                                                            encoding="utf-8")
    print()
    print("═" * 104)
    print("  ✅ 已写 logs/llm_adversarial_review.md（%d 字符）"
          % len("\n".join(out_all)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
