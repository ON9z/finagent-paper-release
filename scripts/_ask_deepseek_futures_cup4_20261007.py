# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（第四次）：两个规则都无优势 ⇒ 剩下 6 个月怎么打？

⚠ 抽象化提问；⚠ 空响应/截断不落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-futures-cup-4-20261007.md"

Q = """你是资深期货模拟赛顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 我照你上一轮裁决做完后的实测结果（全部一手）

你上一轮裁：改「**低回撤主题狙击**」—— 默认空仓，只在日线+快照共振时做 1-3 笔/月，
主攻 M2/M6；风险参数收紧为单品种 0.25% NAV / 账户回撤止损 3% / 保证金 15%。

我实现了判据并**回测了它**（2021-01 → 2026-10，87 个品种，次日开盘入场，持 3 天，不计成本）：

**第一版判据**（突破 20 日高 + ATR20 ≤ 自身 60 日中位 + 偏离 MA20 ≤ 2ATR）：
逐条件计数 = 突破 22.90% · 低波动 6.81% · 不追高 70.98%；
⚠ 若三条独立，全中应 ≈ **1.107%**；**实测 0%**。
⭐ 只看突破日（23,415 个）：其中「低波动」只有 **8 个（0.03%）**。
⇒ **成因**：突破本身伴随波动放大，而「ATR20 ≤ 自身 60 日中位」要求波动**低于常态**
⇒ 与突破**结构性对立**。⚠ 我判**这条判据是我设计错了**（用了"水平"口径，而我要表达的是"变化"）。

**第二版判据**（把那条改成变化口径：ATR5(突破前) ≤ 1.5 × ATR20）：
三条全中 **1.12%**（1168 笔 / 5.8 年，年均约 203 笔）⇒ 可触发了。
但绩效：**均值 −0.155% · 胜率 47.3% · t = −1.74**（⛔ 未计成本，计了更差）。

## 还有一件背景
更早我按你第一轮处方做的**系统性横截面动量**也被回测否证：
12-1 年化 0.99%（回撤 13.49%）；换成 24-1 后 3.03%（回撤 7.00%）；
⚠ 换算到政策 6% 回撤预算内最好只有 **2.60% 年化 ≈ 赛期 +1.30%**。

## 硬约束（⚠ 请当边界）
- 数据**只有**：88 个品种**日线**（主连，未真复权 + 我用启发式剔伪跳空）+ **单品种实时快照**
  ⇒ ⛔ 没有分钟/tick、⛔ 没有全市场批量行情、⛔ 没有基本面、⛔ 没有期限结构/基差/仓单。
- 后端**至今仍 503**（今天 14:25 起，10 次探测全灭）⇒ ⛔ 到此刻一笔都没交易过。
- 赛期 6 个月；评分 = 收益类 80% + 回撤 20%；⭐ 空仓 = 85.82 分（回撤项满分）；
  榜前 10 是 3 天内 +15%~+92%。
- 六个月是六个主题赛：M2 按「收益率/回撤」评、M6 按「连续盈利交易日最多」评、
  **M4 须通过 QUBE 创建/托管策略**、**M5 须用赛事认可的 AI 辅助方式**（我资格路线 = AI辅助）。

## 请裁三件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ **我该继续找第三条日线规则吗？**
⚠ 我倾向**停** —— 理由：两个独立规则都是零/负，而**日线 + 88 品种 + 主连未复权**这个数据面
本身可能就不足以产出正 alpha（⚠ 而这与我早先读到的一个结论一致：
这套数据里"没有真 alpha，只有 β"）。
⭐ **请判**：是「样本还不够、再试 N 条」还是「**这个数据面没有 alpha，别找了**」？
⚠ 若你说继续找，请**直接给出那条规则的形状**（⛔ 不要给"可以试 XXX"这种），并说明它为何与已否证的两条**不同类**。

**Q2.** ⭐⭐ 若**停** ⇒ **剩下 6 个月的最佳形态是什么**？⚠ 请给**一个**，并说明它**要不要交易**。
⭐ 我能想到的三条（请判并排序，⛔ 不要都说"可以考虑"）：
 (i) **完全不交易**（保住 85.82 分那档，把比赛当合规演练）；
 (ii) **只在极端事件后出手**（⚠ 但我没有事件数据，只能从价格/持仓量反推）；
 (iii) **主攻 M4/M5 两个主题赛**（⚠ 它们考的是"有没有用官方方式做"，
      而 M4 须 QUBE 托管、M5 须 AI 辅助 ⇒ ⭐ 这两条**不考 alpha，考资格**）。

**Q3.** ⚠⚠ **我这套风险参数在"可能一笔都不做"的前提下还成立吗**？
现在是：单品种 0.25% NAV · 回撤硬止损 3% · 保证金上限 15% · ≤3 笔/月 · 持有 ≤3 天。
⭐ 若 Q2 你选了"不交易/极少交易"，请说**参数要不要改**（⚠ 若不用改，直接说不用改）。

## 输出要求
⭐ 每问先结论，再一次理由，再一个动作（具体到数字/命令）。⛔ 不要复述我的数据。⚠ 全文 ≤1000 字。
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
        print("⛔ 空响应/截断 ⇒ 不落盘")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 顾问（第四次，2026-10-07）：两个日线规则都无优势 ⇒ 剩下 6 个月怎么打\n\n"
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
