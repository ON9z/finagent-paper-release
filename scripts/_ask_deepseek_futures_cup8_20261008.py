# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（第八次）：外盘驱动命中率 61~75% 是真的吗？⚠ 还是我的 P&L 有错？"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-futures-cup-8-20261008.md"

Q = """你是资深量化顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 我发现的东西（⚠ 全部一手实测）
**映射**：中国期货 ← 外盘（按产业常识写死，非数据挖掘）。例 `cu`←COMEX铜(HG) · `au`←COMEX金(GC) · `p`←马来棕榈(FCPO) · `i`←铁矿石掉期(FEF)
**数据**：`akshare.futures_foreign_hist`（HG 2589 期，2016-10-10 起）
**对齐**：用**外盘 lag=1 日的收益**（即外盘上一个完整交易日）预测**中国当日**收盘收益
**信号**：只取 `sign(外盘收益)`，同向交易中国品种

## 实测结果（⚠ 留出段 > 2023-12-31）
| 映射 | ρ(外盘, 内盘) | 训练年化 | 训练IR | 留出年化 | 留出IR |
|---|---|---|---|---|---|
| `i`←FEF | **+0.574** | +563% | +3.78 | +443% | +3.35 |
| `p`←FCPO | **+0.529** | +797% | +7.28 | +535% | +10.80 |
| `cu`←HG | +0.19 | — | — | — | +2.66 |
| 汇总 | — | — | — | **23 个映射中 21 个两段都为正** | — |

## ⭐ 命中率（⚠ 我直接量的）
| 映射 | 命中率 | 打乱后 |
|---|---|---|
| `cu`←HG | **68.35%** | **50.00%**（σ 0.010） |
| `au`←GC | **74.52%** | — |
| `ag`←SI | **72.20%** | — |
| **加权平均（25 个映射）** | ⭐ **61.30%** | 50.00% |

⚠ **打乱检验**：把中国收益随机打乱 ⇒ 命中率回落到 50.00% ⇒ 差异 **18 个标准差**

## ⚠ 我的怀疑（⚠ 这是我要你裁的核心）
1. ⚠ **年化 443%~535% 好到不可能** ⇒ 我怀疑 **P&L 代码有错**
2. ⚠ 但**命中率 68%~75%** 且**打乱后 50%** ⇒ ⭐ **方向信号看着是真的**
3. ⚠ **我的算术核对**：命中率 61.3% × 内盘平均 |日波动| 约 0.8% ⇒
   单日期望 ≈ 0.18% ⇒ 年化 ≈ 55%（⚠ 而不是 443%+）⇒ ⭐ **两者矛盾**
4. ⚠ **时区疑问**：外盘在中国夜盘时段交易，`akshare` 标的是**其本地交易日** ⇒
   ⚠ 我用 lag=1（外盘上一日）⇒ ⭐ **理论上应无前视**（⚠ 但我不确定对齐是否真严格）

## 请裁五件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ **年化 443%~535% 与命中率 61~75% 哪个更可信**？
⭐ 请给**判别方法**（⚠ 一句话能执行的检查）。

**Q2.** ⭐⭐ **P&L 代码最可能错在哪**？⚠ 我给的结构是：
`v = [(+1 if 外盘>0 else −1) × 中国当日收益 − 2×0.70bps]`，
⭐ 然后 `nav = Π(1+v)`，`年化 = nav^(250/N) − 1`。⚠ 请指出**最可能的 1~2 个错**。

**Q3.** ⭐ **时区对齐该怎么验**？⚠ 给一个**具体的、可执行的**检验。

**Q4.** ⭐⭐ 若这信号是真的，**为什么文献和产业界没人靠"外盘跟内盘"赚这么多**？
⭐ 请给**最可能的 2 个解释**（⚠ 如"已被套利抹平"、"我的对齐有前视"、"容量太小"）。

**Q5.** ⭐ **我下一步该做什么**（⚠ 一件事，⚠ 且要能判真伪）？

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
        "# DeepSeek 顾问（第八次，2026-10-08）：外盘驱动命中率 61~75% 是真还是错\n\n"
        "## 我的提问（全文）\n\n" + Q + "\n\n### 结论（`content`）\n\n" + c +
        "\n\n### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
