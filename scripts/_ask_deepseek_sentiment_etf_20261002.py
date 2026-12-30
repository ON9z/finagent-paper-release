# -*- coding: utf-8 -*-
"""问 DeepSeek：**情绪极值反向信号，把「前向收益」的口径从指数换成可交易 ETF，会翻掉一个方向** —— 怎么落地。

⚠ 提问**已抽象化**：⛔ 不含项目内部文件名/id、⛔ 不含任何凭据。
⭐ 带**我的倾向 + 全部实测数**，并明确请它**直接说我的推荐有没有缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**量化研究（A股）与回测口径**专家。请**深度思考**，
**只给结论，不超过 1200 字**，⛔ 不展示推理过程。
⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

## 背景

一个 A 股研究仓库里有一个**「极端情绪反向」回测器**：用全市场**涨停家数 / 跌停家数**
的滚动 250 日 z-score 定义两类极值事件：

- **亢奋顶**：涨停家数 z > 2 ⇒ 押**反转下跌**（前向收益应 **< 无条件基线**）
- **恐慌**：跌停家数 z > 2 ⇒ 押**反弹上涨**（前向收益应 **> 无条件基线**）

事件本身来自**全市场广度**（涨跌停家数），与前向收益的度量标的是**两件事**。
前向收益目前用**市场指数**（上证综指）计算 —— 而指数**不可交易**。

该仓库有一条待办：「**用真 ETF 重跑**」，即把前向收益的**度量标的**从指数换成
**可交易 ETF**（有跟踪误差、可实际买卖）。

## 我实测的数

样本 2016-01-04 → 2026-09-30，共 **2611 个交易日**（ETF 与广度数据**窗口完全一致**，
⛔ 换 ETF **不会缩短样本**）。事件数：亢奋顶 **98**、恐慌 **67**（事件集合**不随口径变**）。

**10 日前向收益（均值 %），括号内为「事件 − 无条件基线」：**

| 度量标的 | 无条件基线 | 亢奋顶（押跌，要 <基线） | 恐慌（押涨，要 >基线） |
|---|---|---|---|
| 上证综指（不可交易） | +0.14% | **+0.41%（+0.27pp，方向错）** | +0.82%（+0.68pp ✓） |
| 上证50ETF | +0.18% | **−0.08%（−0.26pp，方向对）** | +0.80%（+0.62pp ✓） |
| 沪深300ETF | +0.18% | **+0.12%（−0.06pp，方向对但很弱）** | +0.82%（+0.64pp ✓） |

⭐ **同一个方向，在 5 / 10 / 20 三个 horizon 上都出现同样的现象**：
**亢奋顶的「事件−基线」差的【符号】随度量标的翻转**（指数口径全为正=押错，ETF 口径全为负=押对）；
**恐慌方向三种口径都为正**（押对），只是幅度略降。
⚠ 幅度都很小（0.3pp 量级 / 10–20 日），⛔ 我**没有做显著性检验**（没算 t 值）。

## 请只给结论，回答：

**(1)** ⚠ 这个「符号翻转」**是真实的经济现象，还是我把口径搞混了**？
   我的理解：涨停潮（亢奋）之后，**小盘股继续涨**（指数被带上去），
   而**可交易的大盘 ETF 不跟** ⇒ 对**可交易**的标的而言「亢奋后回落」成立。
   ⭐ 这个机制**站得住吗**？有没有更可能的替代解释（比如 ETF 净值口径、分红除权、
   停牌/涨跌停导致的 ETF 价格钝化、成分股调整）？

**(2)** ⚠⚠ **这个结果是【有意义的发现】还是【不可解释的噪声】？**
   幅度 0.06–0.26pp、n≈98、无显著性检验。
   ⭐ 请给一条**判据**：什么样的量级/检验，才够格把它写进结论？

**(3)** ⭐ **落地形状**（请评估，⛔ 不必限于）：
   - (a) 在**原研究模块**上**加一个可选开关**（`--source {index,etf}` + `--etf-code`），**默认保持 index**
   - (b) **另写一个对照脚本**，产出「指数 vs ETF」对照表，**⛔ 不动原模块**
   - (c) 把**默认值直接改成 ETF**（⚠ 我认为这会**静默改掉另一个证据收集脚本的输出**，⛔ 不该做）
   - (d) 其它
   ⚠ **我倾向 (b)**（仓库里一个姊妹模块当初就是这么做的：另立对照脚本、⛔ 不动生产模块）。
   ⚠ **这个推荐有没有缺陷？** 特别是：另立脚本会不会导致**两套实现缓慢分叉**？

**(4)** ⚠ 一个我**没想到**的风险或维度（一句话）。

**(5)** ⭐ 一句话：**在报告里我该怎么写这个结论**才算诚实（措辞强度 = 证据强度）？
"""


def main() -> int:
    env = dict(re.findall(r"^\s*([A-Z_]+)\s*=\s*(.*)\s*$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 16000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=420) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-sentiment-etf-20261002.md"
    p.write_bytes((
        "# DeepSeek 咨询（2026-10-02）：**情绪极值反向 —— 前向收益口径由指数换成可交易 ETF，翻掉亢奋顶方向**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部名/id、⛔ 不含凭据）。\n"
        "> ⭐ 用户 2026-09-27 逐字：「有什么要**设计、裁决等（注意是等）**问题，把详细内容问 deep seek，\n"
        "> 之后结合你的深度思考得到最优并处理（我授权）」\n"
        "> ⚠ 带了**我的倾向 + 全部实测数**，并明确请它**直接说缺陷**。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n").encode("utf-8"))
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-2500:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
