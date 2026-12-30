# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（第九次）：11年10年为正 + 近年偏强，该怎么处置？"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-futures-cup-9-20261008.md"

Q = """你是资深量化交易顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 我这轮的结果（⚠ 全部一手实测，非估计）

**策略**：中国商品期货 85 品种，日盘段反转
- 信号：前一日 **09:00→15:00** 收益的横截面 z 分取负 ⇒ 多前 8 / 空后 8
- 进场：次日 **09:00**；出场：当日 **15:00**
- 暴露：`clip(6%/年 ÷ 过去20日已实现波动, 0, 3)`，平均 **0.365**
- 成本：手续费 0.70bps×2×换手 + 滑点 2bps + 择时换手

**实测**：
| 项 | 值 |
|---|---|
| 全样本 2548 日（2016-04 → 2026-09） | 年化 **+6.43%** · **IR +0.92** · 日胜率 **53.1%** |
| 留出段（>2023-12-31，665 日） | 年化 +12.96% · 回撤 6.83% · IR +1.69 · t +2.76 |
| 训练段（1457 日） | 年化 +4.16~5.18% · IR +0.61~0.79 |
| **年度为正** | **10 / 11**（仅 2019 为 −3.94%） |
| **去掉最好的一年（2025）后** | 年化 **+4.69%** · IR **+0.69** · 仍为正 |
| block bootstrap | p = **0.0002**（block=10）/ 0.0005（block=20） |
| Deflated Sharpe（25 次试验） | **+0.91 / +0.84**（正值） |
| Bonferroni 25 次（阈 t≈2.77） | 实测 t = **+3.21** ⇒ 过 |
| 滑点 | 20bps 时 IR 仍 0.89 · 平仓点在 50~100 bps |

## ⚠ 我知道的弱点
1. ⚠ **近 3 年才强**：三等分 IR = **+0.11 / +0.89 / +1.85**（单调上升）；四等分 IR = +0.31 / +0.01 / +1.67 / +1.78
2. ⚠ **2016–2018 的 IR 只 0.19~0.40**，**2019 为负**
3. ⚠ 随机起点窗口：**250 日窗有 27% 为负**（中位 IR +0.50）· 500 日窗 20% 为负（中位 +1.28）
4. ⚠ 最好的 5 个月占总收益 **37.8%**
5. ⚠ 我做过 25+ 次不同尝试（⚠ 上面 N_TRIALS 就是按这个设的）

## ⚠ 一个关键的口径纠正（⚠ 我先前错了）
⭐ 我先前一直把 `close/open` 当"日内"⇒ ⚠ 用分钟数据验证后发现 **`futures_daily.open` 是【前夜 21:00 夜盘开盘】**（13 个样本 H1 命中 12 / H2 命中 0）
⇒ 所以我先前做的其实是 **18 小时段**的反转；⭐ **真正的 09:00→15:00 是这一轮才第一次测**，而它 明显更强
⭐ 三段对照：夜盘段 IR **−0.88/−0.20** · 日盘段 **+1.00/+1.63** · 全日 **+0.35/+1.08**

## 请裁五件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ **"近 3 年才强" 该怎么处置**？⭐ 单调上升（0.11→0.89→1.85）⭐ 是"策略变好了"还是"我在拟合近年"？
⭐ 给**判别方法**。

**Q2.** ⭐⭐ **2016–2019 几乎无效** ⇒ ⭐ **该不该只用 2020 年以后的数据重估**？⚠ 给结论与理由。

**Q3.** ⭐ **PandaAI 期货大赛 2026-10-08 开盘、6 个月、500 万虚拟资金**，⭐ 评分 = 收益率25% + 净值30% + 最大回撤20% + 净利润25%（⚠ 都是名次分）。
⭐ 请给**首月暴露建议**（⚠ 绝对数字，⚠ 相对上面"平均暴露 0.365"）。

**Q4.** ⭐ **每日调仓 ≈20 笔/月**，⭐ 而我读过的一条规则说"每日委托上限 100 笔"（⚠ 我未能复现原文）。
⚠ 请判：**每日调仓有什么我没考虑的风险**（⚠ 如冲击、被跟单、日内流动性时段）？

**Q5.** ⭐ **我这个结果最大的【未检验假设】是什么**？⭐ 给**一个**能证伪它的检验。

## 输出要求
⭐ 每问先结论，再一次理由，再一个动作。⛔ 不要复述数据。⚠ 全文 ≤1100 字。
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
        print("⛔ 空/截断")
        return 2
    OUT.write_text(
        "# DeepSeek 顾问（第九次，2026-10-08）：11年10年为正 + 近年偏强怎么处置\n\n"
        "## 我的提问（全文）\n\n" + Q + "\n\n### 结论（`content`）\n\n" + c +
        "\n\n### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
