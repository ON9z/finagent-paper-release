# -*- coding: utf-8 -*-
"""问 DeepSeek 顾问（第七次）：这个日频反转候选能不能部署？⚠ 只问具体设计。"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-futures-cup-7-20261008.md"

Q = """你是资深量化交易顾问。⚠ 只回答我问的，⛔ 不要复述背景。

## 候选的完整规格（⚠ 全部实测，非估计）

**信号**：每日横截面 z 分取 `−(close/open − 1)`（"日内涨 ⇒ 次日跌"）
**选品**：TOPN = 8 多 / 8 空（共 16 腿）
**仓位**：每腿 = `目标波动 ÷ 该品种滚动 60 日波动`，上限 3×，再归一到总权重 1
**杠杆**：0.788×（按"最大回撤 = 6%"二分反解）
**持有**：1 日；**调仓**：每日
**成本**：逐点实际换手 × 双边 × 0.70 bps（实测日均换手 1.000 ⇒ 年成本 ≈3.50%）

**样本**：中国商品期货 87 品种 · 2018-01-02 → 2026-09-30（2123 交易日）· 留出段 424 观测
**结果**：年化 **+9.80%** · 年化波动 **9.27%** · 最大回撤 **6.00%** · **IR +1.06** · t **+1.48**

## 我做的四个检验（⚠ 结果都给出）
1. **换月跳空污染**：剔掉 1181 个换月日 ⇒ IR **0.85**；剔掉 563 个跳空行 ⇒ IR **0.99**
2. **收益衰减曲线**：`r(1)=+0.0674% (t=+1.87)` · `r(2)=−0.0181%` · `r(3)=−0.0047%` · `r(4)=−0.0711%`
3. **降频**（持有仍 1 日，只改调仓间隔）：k=1 IR 1.14 · k=2 IR **0.86** · k=3 IR 0.80 · k=5 IR 0.32
4. **毛利**（成本=0）：H=1 IR 1.44 · H=2 IR 0.51 · **H=3 IR 1.06** · H=5 IR 0.33

## 我已知的弱点
- ⚠ **t 只有 1.48**（⚠ 我算过：`t = IR×√N÷√(250/H)` ⇒ IR=1 时 t 本就 ≈1.4）
- ⚠ **毛利形状不单调**（H=2 反而差、H=3 反而好）
- ⚠ **我试过很多配置** ⇒ 多重比较
- ⚠ 未含滑点（已实测单笔冲击 0.0003~0.0447%）
- ⚠ 18+ 个因子/算子中只有这一个过门槛

## 请裁五件（⚠ 每条：结论 + 一句话理由 + 一个可执行动作）

**Q1.** ⭐⭐ **这个候选在【实盘】上最大的风险是什么**？⚠ 它年化 9.8%、回撤 6%、
**每日调仓 16 腿**。⭐ 我最担心的是**中国商品期货的日频反转效应可能已被高频/做市商抹平**，
⚠ 或**它在 2026 年已失效**。⭐ 请判：**要不要按年份做子样本检验**？⚠ 若做，看什么？

**Q2.** ⭐⭐ **t=1.48 能不能接受**？⚠ 我的推理是：`IR=1.06` 配 424 个观测，
⭐ **t 的数学上限就是 `1.06×√424÷√250 ≈ 1.38`** ⇒ ⭐ **所以"t 低"不是缺陷** ✓
⚠ 请判：**这个推理对不对**？⚠ 若对，**那么"显著性"该怎么论证**？

**Q3.** ⚠ **毛利形状不单调**（H=2 差、H=3 好）⭐ 这暗示除"日频衰减"外还有别的效应。
⭐ 请判：⭐ **该不该去解释它**（⚠ 可能耗时），还是**当作噪声忽略**？⚠ 给一个判据。

**Q4.** ⭐⭐ **我这 18+ 次尝试里只有 1 个过门槛** ⇒ ⚠ 多重比较下"1 个过"是否就是运气？
⭐ 请给**一个具体的、可执行的**多重比较校正方案（⚠ 不是"要注意"，要数字）。

**Q5.** ⭐ **部署建议**：⚠ 若你在实盘用这个策略，
⭐ **首月该用多大仓位**（⚠ 相对最终杠杆 0.788×）？⚠ 给数字与理由。

## 输出要求
⭐ 每问先结论，再一次理由，再一个动作。⛔ 不要复述我的数据。⚠ 全文 ≤1200 字。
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
    OUT.write_text(
        "# DeepSeek 顾问（第七次，2026-10-08）：日频反转候选能不能部署\n\n"
        "## 我的提问（全文）\n\n" + Q + "\n\n### 结论（`content`）\n\n" + c +
        "\n\n### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
