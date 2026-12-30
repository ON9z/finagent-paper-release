# -*- coding: utf-8 -*-
"""问 DeepSeek：**「因子代码生成走 API 路径」该不该启动，以及护栏是什么**（⚠ 按新规**给全**）。

⭐ 用户 2026-09-28 新规（永久）逐字：「以后都要包完整详细内容（切勿断章取义）问 deep seek，
最后结合你的深度思考得出最优并执行（我授权）」⇒ ⚠ 本文件**不做抽象化**。
⭐ 且用户本轮**明确纠正了我的框架**（逐字见下），并要求「慎重、深度思考、确保最优、无缺陷无遗漏、
不犯批评/教训/连锁等问题」—— ⭐ 所以本问**同时请它审查【用户那张决策表】本身的缺陷**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**量化研究工程负责人 + LLM 训练/推理架构师**。请**只给结论，不超过 2000 字**，
⛔ 不展示推理过程。⚠ **如果我或用户的想法有缺陷，请直接说**；⛔ 不要顺着任何一方。

========== 背景（⚠ 给全）==========

**系统**：单人维护的 A 股量化 + **模拟盘**系统（**无实盘资金**）。两个模拟账户（5 万 / 50 万）。
数据：日线/分钟线/财务/资金流/公告落 SQLite（分钟线约 1800 万行）。
**唯一的 alpha 杠杆** = 一个「LLM 研究员化」的因子循环：LLM 提因子假设 → 回测 →
过**四道反作弊闸门**（覆盖度≥20% · 缺失机制随机 · 置换检验 p<0.05 · DSR≥0.95）→ 进因子库。
**现况：44 个因子，只有 2 个接线进策略。**

========== 用户刚给的【决策表】（⚠ 请审查它本身有没有缺陷/遗漏）==========
| 项 | 裁决 | 动作 |
|---|---|---|
| 训练议题 | 关闭（当前量级下） | 已落记忆 |
| ④ 因子代码生成 | **API 路径启动，训练路径关闭** | 从候选移入"API 路径待启动"，**小规模试跑** |
| ⑤ MiMo | 仅线索，非基座 | 标注，不投入微调 |
| ⑥ 老师-学生偏差 | 现在建金标审计 | 查当前状态，若无则建 |
| "注意力是真正代价" | 制度化 | 写进决策规则 |
| 成本审查触发 | **月均 token 增长 10 倍时重算** | 写入审查条件 |
⭐ 用户说：「**唯一需要你确认的是 ④ 的启动 —— 它是当前最大的遗漏**」。

========== ⭐⭐ 用户对我的【框架纠正】（逐字，⚠ 这是本问最关键的一句）==========
> 「**我说的训练模型，并不是专门为因子代码生成这一个领域**；
>    **学习 mimo，不是学习其不存在的金融行为，而是学习其如何训练小模型。**」

⚠ 即：我把问题读成了「**训出来的模型要用来做哪件事**」（用途框架），
而用户要的是「**从 MiMo 学【怎么训小模型】这套方法**」（**方法可迁移性**）。

========== ⭐ 我实测取到的 MiMo 方法（⚠ 从公开模型卡逐字，⛔ 不是转述）==========
**(A) SFT 阶段**（`MiMo-V2.6-Distill-Qwen-9B` 卡）：
- 基座 = **Qwen3.5-9B**（开源）；做法 = **在 MiMo 自己生成的数据上做 SFT**
- 数据混合 **77.4B tokens，其中【只有 27.2B 计 loss】（= 35%）**：Code 23.2B(7.3 计loss) ·
  Cyber 11.0B(4.8) · General 22.0B(5.7) · Visual 21.2B(9.4)
- 增益：SWE Pro 32.0→**44.6** · MiMo Code 19.5→**51.6** · Cyber 5.7→**31.3** · JobBench 2.6→**18.3**
- 逐字：「we release this SFT checkpoint as a **starting point for open research in agentic RL**」

**(B) RL 阶段**（`MiMo-V2.6-Pro-RL` 卡，`1.02T` 参数 / `tp 16`）：
1. ⭐ **「You Only RL Once」**：**一次混合 RL**（coding/general/visual/cyber 混在同一批）
   ⛔ 不是分域分别跑 ⇒ 逐字「strategies transfer to **harnesses never seen in training**」
2. **异步 GRPO**，**1,568 prompts × 16 rollouts / step**
3. ⭐⭐ **Groupwise Agentic Grading**：逐字「**Binary pass/fail cannot rank passing solutions**」
   ⇒ **GRS**（**从对比 rollout 离线建 rubric**，与测试结果融合）
   + **GAR**（**在线给通过的轨迹排名**，把 advantage 移向更优解）⇒ 闭环自改
4. ⭐⭐ **Aligned RL**：**自我纠正冷启动** + **环境加固 / 对抗筛检 / 验证器交叉核对**
   ⇒ 逐字：防 **reward hacking**
5. ⭐⭐⭐ **MOPD2**（Multi-Prefix Multi-Teacher On-Policy Distillation）：混合 RL **之后**，
   把**学生自主 rollout** 与 **prefix 条件的单轮 rollout**（Teacher-Prefix / SFT-Prefix）结合，
   **复用教师轨迹与 SFT 示范的历史** ⇒ ⭐ **决策点能训，而不用重新生成前面的轮次**

**(C) 我核实的两条**：⑴ 该卡 `language: [en, zh]` ⇒ ⚠ **推翻**了「它缺中文」的说法 ✓
⑵ 1.02T + `--tp 16` ⇒ **本机绝对跑不动** ⇒ 「非基座」成立 ✓

========== ⭐ 我自己的批判性审查（⚠ 请攻击它）==========
① ⚠ **「当前量级下关闭训练」的依据是一个我【未完全核实】的量**：我量到的 API 年成本
   A ≈ 90 元，来自一张 `llm_calls` 表 —— ⚠ 它只有 5 天、334 行，其中 **209 行 `task=(none)`**，
   ⚠ **我【没有】证明所有 LLM 调用都记在那张表里** ⇒ ⭐ **用户的「10× 触发」因此需要挂在一个可信的计量器上**。
② ⚠⚠ **④ 走 API 路径的最大风险不是成本，是【护栏缺席】**，我列出四项连锁风险：
   ⑴ **未来函数**（LLM 极容易写出用了未来信息的因子代码）
   ⑵ **对着闸门过拟合**（= **reward hacking**，⭐ 而 (B)-4 正是防这个）
   ⑶ **任意代码执行**（生成的 Python 会被直接跑）
   ⑷ **不可复现**（同一 prompt 再跑得到不同代码）⇒ ⭐ 我建议 **④ 启动但先建「沙箱 + 静态检查 +
   未来函数闸」**，再让第一批代码进管线。
③ ⭐ **我认为用户表里【漏了 MiMo 最贴本项目的那一条】**：
   (B)-3 逐字「**Binary pass/fail cannot rank passing solutions**」
   ⇒ ⚠⚠ **本项目的因子管线正在这里**：四道闸是**通过/不通过**，
   而**「通过的因子里谁更好」现在靠什么排序？**（我实测：有一个 `vs_best_single` 的增量字段，
   但它只比「组合 vs 最好的单因子」，⚠ **不是组内排名**）⇒ ⭐ 我认为这才是 MiMo 对本案**最有价值**的一条。
④ ⭐ **⑤ 该改口径**：「非基座」对（跑不动），但「**仅线索**」低估 ⇒ 它其实是**方法教科书**。

========== 请只给结论，逐条回答 ==========
**(1)** ⭐ **④ 该不该启动**？⚠ 若该，**第一步应该是什么**（⚠ 我倾向「先建护栏，再放第一批」，
但**我不确定护栏该有多重** —— ⚠ 太重会让 44 因子这种慢循环更慢）。
⚠ 请给一条**可执行的启动判据**（什么条件下算「试跑成功，可以放量」）。

**(2)** ⭐⭐ **用户的框架纠正，我接得对吗**？
「学 MiMo 怎么训小模型」⇒ ⚠ 那**到底该学哪几条**？⚠ 请**从上面 (A)(B) 里点名**，
并给**每一条在【本项目这个域】的对应物**（⚠ 要具体，⛔ 不要「可以借鉴」这种）。

**(3)** ⚠⚠ **(B)-3 那条「binary pass/fail 排不出通过者的优劣」** ——
⭐ 我判它是本项目最该学的一条。⚠ **成立吗**？
⭐ 若成立，**在本项目里「给通过的因子排名」应该怎么做**？（⚠ 本项目没有 RL，只有离线回测
+ 四道闸；⚠ 且样本量小、因子数少 ⇒ **GRS/GAR 那套离线+在线的双轨在这里可能根本跑不起来**）

**(4)** ⚠ **我的护栏四项（未来函数 / 闸门过拟合 / 任意代码 / 不可复现）漏了吗**？
⚠ 特别是：⭐ **在一个「用回测闸门当判据」的系统里，加一个【LLM 生成代码】的新产能，
最先坏掉的会是什么**？（⚠ 我要的是**最先**，⛔ 不是全部）

**(5)** ⚠ **用户的表里还有没有别的缺陷/遗漏**？（⚠ 请具体点名，⛔ 不要泛泛）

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

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-factor-codegen-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**「因子代码生成走 API 路径」该不该启动 + 护栏**\n\n"
        "> ⭐ 按用户 2026-09-28 新规**给全**（⛔ 不抽象化）；⛔ 唯一不给的 = 凭据值。\n"
        "> ⭐ 用户本轮逐字纠正了框架：「我说的训练模型，**并不是专门为因子代码生成这一个领域**；"
        "学习 mimo，**不是学习其不存在的金融行为，而是学习其如何训练小模型**」\n"
        "> ⚠ 并要求「**慎重、深度思考、确保最优、无缺陷无遗漏、不犯批评/教训/连锁**」"
        "⇒ 本问**同时请它审查用户那张决策表本身**。\n\n"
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
