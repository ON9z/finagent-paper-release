# -*- coding: utf-8 -*-
"""问 DeepSeek：**这条「训练」路线，用途该定成什么？要不要做？**

⭐⭐ 2026-09-28 用户新规（永久）：「**以后都要包完整详细内容（切勿断章取义）问 deep seek，
最后结合你的深度思考得出最优并执行（我授权）**」
⇒ ⚠ 本文件**不再做"抽象化"**：真实代码、真实数字、真实因果链、我的完整推荐与反面**全部给全**。
⛔ **唯一不给的 = 凭据值**（API key/token），⛔ 且不贴他人隐私数据。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**量化系统架构师 + ML 工程负责人**。请**只给结论，不超过 1800 字**，
⛔ 不展示推理过程。⚠ **如果我给的推荐有缺陷，请直接说**；⛔ 不要顺着我。

========== 背景（给全，⛔ 请勿把它当成"大概是个量化项目"就跳过）==========

**系统**：单人在家维护的 A 股量化 + **模拟盘**系统（无实盘资金）。两个模拟账户：
猎豹（5 万，盘中快交易）+ 鳄鱼（50 万，盘后深分析）。日线/分钟线/财务/资金流/新闻公告
落 SQLite，约 1800 万行分钟线。**没有任何真实下单**（下单入口被代码闸死，只产信号）。

**唯一的 alpha 杠杆**：一个「LLM 研究员化」的因子循环 —— LLM 提因子假设 → 回测 → 过
多道反作弊闸门（覆盖度/置换检验/DSR/过拟合概率 PBO）→ 进因子库。**目前 44 个因子、
只有 2 个接线进策略**。

========== 与本问题直接相关的三条既有事实（⚠ 都实测过，⛔ 不是转述）==========

**(A) 曾经的「训练」用途已被【证据驱动】关闭（2026-08-30）**
训练的是**方向预测**（预测个股次日涨跌方向）。实测 AUC：**0.496 / 0.503 / 0.588**
（三个版本）。0.5 = 抛硬币 ⇒ 关闭。
⚠ 但**训练能力仍在且完整**：`src/ml/` 下 `trainer.py`/`predictor.py`/`data_pipeline.py`/
`evaluation.py`/`backtest.py`；**PyTorch**（4 个文件 import torch）；
模型结构 `DirectionPredictor`(MLP) 与 `LSTMPredictor`(3 层 LSTM, hidden=128, dropout=0.5)；
盘上**有已训权重** `ml_model_v4.pt`(1.4MB) 等；训练脚本 `scripts/train_all.py`。
**自带的防作弊三件**：严格时序切分 · 滚动窗口验证 · OOS 终评。

**(B) 蒸馏（把大模型能力蒸到小模型）的裁决 = 【不做】（2026-09-23）**
四条腿，其中最硬的一条逐字：「**收益上界可算** —— 结构化/格式三族**已达 22/24 题**，
QLoRA 全套换来的上界是 **2 题**，而另一条路（few-shot + 类型正确 schema）**半天**拿到同样东西」
⇒ 结论**不是**「蒸馏这技术不行」，是「**上界低于成本**」。
⚠ 其余三条：老师在某维曾是常数函数（**这条已过期**，提示词修了、标签分布变了）·
没有 verified 标签 · 语义族没有 ground truth。
**重启条件已写死**：若某个 SFT/LoRA 在同批题上比 **22/24** 高出 **≥6 题**（= 噪声带宽），才重启。

**(C) 一条外部线索（用户 09-23 递给我的链接，2026-09-28 我实测取到）**
小米的 HuggingFace collection `XiaomiMiMo/mimo-v26`，共 **5 个模型**：
- `MiMo-V2.6-Pro-RL`（1T）· `MiMo-V2.6-Flash-RL`（311B）—— RL 版本
- `MiMo-V2.6-Distill-Qwen-9B`（**9B**）—— 模型卡逐字：「**SFT of Qwen3.5-9B on
  MiMo-generated data**」+ `base_model: Qwen/Qwen3.5-9B` + `base_model:finetune:` 同名
  + `license: mit`；覆盖 **coding / general-purpose agent tasks / visual coding / cybersecurity**
- `MiMo-V2.6-Pro-MOPD`（1T）· `MiMo-V2.6-Flash-MOPD`（311B）—— 约 8 小时前更新
⇒ ⭐ 它是「**强模型生成数据 → SFT 小模型**」这条路的**一个真实实例**（而且**权重公开、MIT**）。

**(D) 项目自己的既定指示**（一个 skill 文件里逐字）：
「**方向预测已证伪关闭**（2026-08-30）……要挖新 alpha，**走 LLM 研究员化因子流程，
不是换模型重训**。」

========== 用户的直接问题 ==========
⭐ 用户问：「**要训练吗？**」—— ⚠ 而账本里那条待裁的收尾逐字是：
「**先答『训练来做什么用途』，再谈配方**」。

========== 我的完整推荐（⚠ 请攻击它）==========
⭐ 我认为：**先把「用途」定义清楚再谈训练**，而我倾向于**在现有三类候选用途里选第 2 类**：
1. **方向预测（重训）** —— ⛔ 已被 AUC≈0.5 的证据关掉，**重开需要新证据**（新特征/新标签/
   新目标）而不是新模型 ⇒ 我**不推荐**；
2. ⭐ **成本敏感的【非方向】分类器**，例如：公告/新闻的**结构化抽取与打标**
   （现在由外部 LLM API 逐条调用，**每次都要钱与网络**）⇒ ⭐ 若把这一个**窄任务**
   用「强模型生成标注 → SFT 9B/更小模型 → 本地推理」替代，**收益是可算的**：
   省 API 调用 + 离线可跑 + 不受限频。⚠ 而它**恰好是 (C) 那条路的形状**；
3. **给因子循环当「评判/提假设」的小模型** —— ⚠ 但我担心：这类任务**没有 ground truth**，
   而 (B) 的裁决正是「没有 verified 标签 ⇒ 上界不可验证」⇒ 我会**排除**它。

⭐ **我的建议的操作形状**：先做**用途 2 的可行性度量**（⛔ 不训模型）：把现在走 API 的那条
链路的**调用量与成本**量出来（条数 × 单价），再算「训一个 9B 本地小模型 + 推理显存/时间」
的代价 ⇒ 只有当**节省 > 成本**时才开始。⚠ 判据要**预注册**（先写死阈值再看结果）。

========== 请只给结论，逐条回答 ==========
**(1)** ⭐ 我把「用途」收敛到上面 3 类，**漏了吗**？⚠ 若漏，请给第四类（⚠ 要具体到**任务形状**，
⛔ 不要「可以试试」这种）。

**(2)** ⚠ **我的用途 2（公告/新闻结构化抽取的本地小模型替换 API）成立吗**？
⚠ 特别是：它的**收益上界**会不会也像 (B) 那样「可算而且很小」？⚠ 请给一条**可复跑的计算式**
（要哪些量、怎么算），⛔ 不要「看情况」。

**(3)** ⭐ **MiMo 那条线索（9B、MIT、SFT-on-generated-data）在用途 2 上有优势吗**？
⚠ 还是说「**它的训练数据域是 code/cyber/general/visual**」这件事会让它**根本不适合**
中文金融文本 ⇒ ⭐ 那我该找的是**中文金融域的基座**而不是它？⚠ 请给判据。

**(4)** ⚠⚠ **一个我拿不准的点**：⭐ (B) 的裁决说「**上界低于成本**」——
⚠ 而**训练一次 9B 的 LoRA** 的成本（一张消费级显卡、几天）与「省掉的 API 调用」
在**多长的时间尺度**上才划算？⚠ 请给一条**分界判据**：**什么条件下「训」优于「不训」**。

**(5)** ⭐ 如果我**什么都不做**（继续全走 API），**代价是什么**？⚠ 请如实说 ——
⭐ 我需要知道「不做的代价」才能判断这件事**值不值得占用我的注意力**。

**(6)** ⭐ 一个我**没想到**的维度（一句话）。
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
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-training-usage-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**这条「训练」路线，用途该定成什么？要不要做？**\n\n"
        "> ⭐⭐ 用户 2026-09-28 新规（永久）逐字：「**以后都要包完整详细内容（切勿断章取义）"
        "问 deep seek，最后结合你的深度思考得出最优并执行（我授权）**」\n"
        "> ⇒ ⚠ **本份提问【不做抽象化】**：真实代码路径、真实数字、真实因果链、"
        "我的完整推荐与反面——**全部给全**。\n"
        "> ⛔ **唯一不给的 = 凭据值**（本仓铁律，与「要不要给全」无关）。\n\n"
        "## 我的提问\n\n```\n" + Q + "\n```\n\n"
        "### 结论（`content`）\n\n" + (c or "（空）") + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + rc + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % p.name)
    print()
    print(c if c else "(content empty; tail of reasoning below)")
    if not c and rc:
        print(rc[-3000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
