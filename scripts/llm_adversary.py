# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ LLM 魔鬼代言人：⭐ 攻击我的【证据表】（⚠️ 找我没看到的伪证）。

## ⚠️ 为什么（⚠️ 用户点名的 LLM，且这是它最该做的）
| 我此前的用法 | ⚠️ 问题 |
|---|---|
| ⛔ 只用自己的统计尺子 | ⚠️ **我可能反复犯同一类错**（⚠️ 已犯 4 次）|
| ⭐ **让 LLM 攻击我的结论** | ⭐ **换一个视角找盲区** ✓
## ⚠️ 复用 FinAgent 的基础设施（⚠️ ⛔ 不重造）
⭐ `src.agent.llm_client.LLMClient`（⚠️ DeepSeek/Qwen/OpenAI 三 key 在 `.env`）
"""
from __future__ import annotations

import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
sys.path.insert(0, str(ROOT))

EVIDENCE = """我在做【中国期货模拟大赛】的因子研究。请以【最严苛的审稿人】身份攻击以下结论。

## 我的两个"有效因子"
1. 层3「外盘领先」：用 NYMEX 原油(CL)当日收益的正负决定国内商品方向，|CL ret|>1% 才做。
   - 四重 OOS：训练 t=+23.64 · OOS +20.39 · 近3年 +17.06 · holdout 品种 +18.49
   - 分钟级：夜盘段(21:00→02:30) +0.2054% t=+24.05，按天聚类后 t=+9.29
   - 时点检验：L1(CL 日历日=D−1) t=+31.39
   - 流动性分层：高流动层年化+30.07% IR+2.30 t=+14.66 回撤−8.17%；中流动 +11.33% IR+1.24；低流动 +21.37% IR+2.30
2. 「横截面相对强弱逆」：每日算每个品种当日段收益减去全市场均值 = rel，取 |rel| 最大的前 K 个，方向取反（强者做空）。
   - 分档单调：|rel|≥0 −0.0008% t=−0.22；≥1% +0.0270% t=+3.21；≥2% +0.0599% t=+3.25；≥3% +0.0970% t=+2.68
   - 随机化(打乱信号 200 次)：p=0.0050，0/200 次随机 t 超过真实 t
   - BH-FDR：4/5 个阈值通过(q=0.05)
   - 时间 OOS：训练 +0.0177% (t=1.16) → OOS +0.0449% (t=+2.17)
   - 流动性分层：只 2/3 通过
   - 逐年：只有 2022(t=+2.49) 和 2025(t=+3.14) 显著，2017-2020 全为负

## 我已经自己推翻的（供参考，说明我知道这些坑）
- 层2 σ归一跳空反转：含退市死品种时 t=+3.60，剔流动性后 t=−0.46 ⇒ 流动性假象，已撤回
- 基差因子：n=67566 但只来自 31 个品种序列重复计数 ⇒ 伪独立样本，随机化 p=1.0000，已撤回
- 长假跳空：小样本 t=+3.81，全样本 3944 观测 t=−0.95，已撤回
- 一个板块相对强弱：t=+85 是重言式（信号与目标共享同一项），修正后 t=−10.64

## 请回答（⚠ 每条都要具体、可执行）
1. 这两个因子里，**还有哪些【我没检验过】的失效模式**？逐条列出并说明怎么检验。
2. 数据是【主连日线】（KQ.m@ 未复权，换月日有假跳空）和【tqsdk 1分钟线】。
   我用的成本是单边 2bps。**成本假设是否过低**？中国的期货实际成本是多少？
3. 是否可能存在**微观结构或执行层面的致命问题**（我用 21:00 夜盘开盘价建仓、次日开盘价建仓）？
4. 「横截面逆」的**逐年只 2 年显著**是致命伤吗？还是可以用别的证据弥补？
5. 层3的**高流动层 IR=低流动层 IR=2.30 完全相等**，这是巧合还是可疑？
6. 还有什么**别的因子族**是我完全没试过、但在中国商品期货上公开文献里有效的？给出具体因子名和构造方式。
7. 我的方法论里最可能**系统性出错**的地方是哪个？

请直接、技术性、不要客套。用中文回答。"""


def main() -> int:
    print("⭐⭐⭐⭐⭐ LLM 魔鬼代言人（⚠ 攻击我的证据表）")
    print("═" * 104)
    try:
        from src.agent.llm_client import LLMClient
    except Exception as e:
        print("  ⛔ 导入失败：%s" % str(e)[:120])
        return 2
    print("  ✅ 已导入 LLMClient")
    for prov in ("deepseek", "qwen", "openai"):
        try:
            c = LLMClient(provider=prov, temperature=0.2, max_tokens=4096, timeout=180,
                          task="futures_cup_review",
                          origin="experiment")   # 账本 A131：离线审稿实验，⛔ 不是生产
            print("  ⭐ 试 provider=%s …" % prov)
            out = c.chat(EVIDENCE, system="你是一位极其严格的量化研究审稿人，"
                                          "专门寻找统计与方法论缺陷。直接、技术性、不客套。")
            if out and len(out) > 200:
                print()
                print("═" * 104)
                print("  ⭐⭐ LLM 回答（provider=%s · %d 字符）" % (prov, len(out)))
                print("═" * 104)
                print(out)
                (ROOT / "logs" / "llm_adversarial_review.md").write_text(
                    "# LLM 魔鬼代言人审稿（provider=%s）\n\n%s" % (prov, out),
                    encoding="utf-8")
                print()
                print("  ✅ 已写 logs/llm_adversarial_review.md")
                return 0
            print("     ⚠ 回答太短")
        except Exception as e:
            print("     ⛔ %s：%s" % (prov, str(e)[:100]))
    print("  ⛔ 三个 provider 都失败")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
