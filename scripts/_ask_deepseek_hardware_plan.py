# -*- coding: utf-8 -*-
"""问 DeepSeek：**在【本机这台设备】上，「学 MiMo 训小模型」有没有可落地的用途**（⚠ 给全）。"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**端侧/小模型训练架构师 + 量化研究负责人**。请**只给结论，不超过 2000 字**，
⛔ 不展示推理过程。⚠ **如果我或用户的前提有缺陷，请直接说**；⛔ 不要顺着任何一方。

========== 一、设备（⚠ 实测，⛔ 非估）==========
- **GPU**：NVIDIA **RTX 4060 Laptop**，**8,188 MiB（8 GB）显存**，compute_cap **8.9**（Ada），driver 596.21
- **CPU**：AMD Ryzen 9 7945HX，**16 核 / 32 线程**
- **RAM**：**15.7 GiB**
- ⚠ 本项目**已经撞过内存墙**：一次数据处理涨到 ~5GB 且仍在涨，我主动中止（⚠ 15.7 GiB 是硬约束）

========== 二、本项目 ML 的【权威定论】（⚠ 实测，⛔ 非转述）==========
**全量重训后的诚实指标**（chrono 切分，无泄漏）：
| 模型 | test AUC | 结论 |
|---|---|---|
| **GBDT 基线（48 特征）** | **0.4957** | **特征无信号** |
| 日线 LSTM（超额目标，去 beta） | 0.4983 | 掷硬币 |
| 分钟 LSTM（修复特征后） | 0.5696 | ⚠ 数值伪影（MCC 0.007），不可信 |

⭐ **核心判据逐字**：「**GBDT（强模型，能捕捉任何非线性）在同特征上 AUC 0.496 低于掷硬币
→ 这不是 LSTM 弱，是【特征本身无信号】**」
⭐ 且**换架构已被证伪**：后来核验一段外部批评时结论逐字「**别重训 LSTM 别换 GBDT，瓶颈是特征**」。
⭐ 项目自己的 skill 逐字：「**方向预测已证伪关闭（2026-08-30）**……**要挖新 alpha，走 LLM 研究员化因子流程，不是换模型重训。**」
⭐ 该方向还引了外部文献：汇率+NASDAQ100 **无方法持续胜过朴素预测**（Beck/Dovern/Vogl 2025）；
**技术指标有害**、裸 OHLCV 基线反而最高（Saidd 2026 消融）。

========== 三、用户的意图（⚠ 逐字，这决定了问题该怎么读）==========
> 「**我说的训练模型，并不是专门为因子代码生成这一个领域；
>    学习 mimo，不是学习其不存在的金融行为，而是学习其如何训练小模型。**」
> 并要求：「**基于设备情况优化提升修改**，以及**别的方法（请你去寻找方法）**」

⚠ 即：**用户要的是【小模型训练方法论】的可迁移性**，⛔ 不是「训出来做某一件具体事」。

========== 四、MiMo 的方法（⚠ 逐字取自公开模型卡，经 hf-mirror 取到）==========
- **SFT**：基座 **Qwen3.5-9B**，在 **MiMo 自生成数据**上 SFT；**数据 77.4B tokens，其中只 27.2B 计 loss（35%）**；
  四域 Code/Cyber/General/Visual；`language: [en, zh]`（⚠ 有中文）
- **RL**：**「You Only RL Once」**（一次混合，⛔ 不分域）· 全异步 GRPO（1568 prompts × 16 rollouts/step）·
  **Groupwise Agentic Grading**（逐字「**Binary pass/fail cannot rank passing solutions**」；
  GRS 离线建 rubric + GAR 在线排名）· **Aligned RL**（自我纠正 + 环境加固 + **对抗筛检** + 验证器交叉，防 reward hacking）
- **MOPD2**（多教师 on-policy 蒸馏）
⚠ 我实测：1.02T 参数、`--tp 16` ⇒ **本机绝对跑不动** ⇒ 「非基座」成立

========== 五、我另外找到的一条方法（文献，⚠ 已取到摘要）==========
**Magpie**（arXiv 2406.08464）：逐字「**self-synthesis method for generating large-scale alignment data**……
Is it possible to synthesize high-quality instruction data at scale by **extracting it directly from an aligned LLM**?」
⇒ ⚠ 即**无需人工标注**就能造指令数据。⚠ 本项目**没有 verified 标签**，所以它看着对症。

========== 六、我的假设（⚠ 请攻击它）==========
⭐ 我判：**「学 MiMo 训小模型」在本项目【方向预测】这条路上没有落点** ——
⚠ 因为 08-28 的定论说**瓶颈在特征不在模型**，⭐ **再先进的训练方法也改不了「输入没信号」**。
⭐ 而**唯一可能的落点是【标签可验证】的任务**（⚠ 不依赖 alpha），例如
**公告/新闻的结构化抽取**（⚠ 它现在逐条调外部 API，且有历史失败：「2/37 空响应」）。
⚠ 即：**方向预测 = 已被证伪的用途；结构化抽取 = 标签可验证 ⇒ 训练方法才有意义**。
⚠ **这个二分对吗？有没有第三类我没看到？**

========== 请只给结论，逐条回答 ==========
**(1)** ⭐ **我的假设（方向预测没落点 / 只有可验证标签的任务有落点）成立吗**？
⚠ 若**不成立**，请给**第三类用途**（⚠ 要具体到任务形状 + 标签从哪来，⛔ 不要「可以试试」）。

**(2)** ⭐⭐ **在这台设备上（8GB 显存 / 15.7GB 内存），「训练小模型」的真实可行边界是什么**？
⚠ 请给**一张表**：模型规模 × 方法（全参/LoRA/QLoRA）× 数据量 → **能不能跑**。
⚠ 特别是：**9B QLoRA 在 8GB 上到底行不行**（⚠ 我想要一个**由显存算术推出来的**答案，⛔ 不要"通常可以"）。

**(3)** ⚠ **MiMo 的方法里，哪几条在【本机 + 本项目体量】下【根本不可能复现】**？
⚠ 我要一份**明确的排除清单**（⚠ 逐个点名，⛔ 不要泛泛说"RL 太贵"）。

**(4)** ⭐ **Magpie 那条（自合成指令数据，无需人工标注）在本项目成立吗**？
⚠ 特别是：⚠ 它要求一个**已对齐的强 LLM** 来抽取指令 —— ⚠ 而本项目**没有本地强模型**
（⚠ 外部 API 是 DeepSeek；⚠ 本地最大能跑 3B 级别）⇒ ⭐ **那还能做吗**？

**(5)** ⚠⚠ **连锁风险**：⭐ **如果本机跑训练，最先坏掉的会是什么**？
（⚠ 我要的是**最先**，⛔ 不是全部；⚠ 已知：本项目是单人维护 + 15.7GB 内存 + 已有一次内存事故）

**(6)** ⭐ **一个我完全没想到的角度**（一句话）。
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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-hardware-plan-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**在这台设备上，「学 MiMo 训小模型」有没有可落地用途**\n\n"
        "> ⭐ 按用户新规**给全**（⛔ 不抽象化）；⛔ 唯一不给的 = 凭据值。\n"
        "> ⭐ 用户逐字：「**基于设备情况优化提升修改**，以及**别的方法（请你去寻找方法）**」\n"
        "> ⚠ 本问**带上硬件实测 + 本项目 ML 的权威定论 + MiMo 方法 + Magpie 线索 + 我的假设**。\n\n"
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
