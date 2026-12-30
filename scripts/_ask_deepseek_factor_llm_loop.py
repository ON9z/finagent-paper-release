# -*- coding: utf-8 -*-
"""问 DeepSeek：**「LLM ↔ 因子」闭环该怎么设计才【能一直变强】**（⚠ 按用户新规**给全**）。

⭐ 用户 2026-09-28 逐字（⚠ 本问的全部出发点）：
  1. LLM 相关未收口：有什么问题、要裁决等问 deep seek
  2. 详细交给 deep seek 获得优化，补充，结合你的深度思考，得到最优方案然后执行（我授权）
  3. 「**LLM 参与到因子层面（不仅仅是因子里的某一层面），因子反馈到 LLM 进行优化调整等等，
     这个闭环，是必须的，未来所趋**，可能因为没有考虑到或者思考到的原因一直判 Fail。
     我的思考存在缺陷遗漏不严谨，请你深度思考，利用一切方法。」
  4. 「目前部署的 qwen 可能弱，**设计层面有没有考虑短期中期长期**，以及变强优化的计划」
  5. 「**MiMo 不能完全照搬**，我说学习优点、方法，是**一定要有机结合**，（**一种方法训练到死，
     是不能一直进步提升的，这一点你应该懂，像马拉松训练一样**）等等其他是怎么训练的
     （可以在同一个网站寻找，或者其他开源社区，论文等），**走一条适合我们不断变强的道路**。」
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

Q = """你是资深的**AI-for-quant 系统架构师 + LLM 自改进方法论专家**。请**只给结论，不超过 2200 字**，
⛔ 不展示推理过程。⚠ **如果我的推荐或用户的设想有缺陷，请直接说**；⛔ 不要顺着任何一方。

========== 一、现场（⚠ 全部一手实测，⛔ 非转述）==========

**系统**：单人维护的 A 股量化 + 模拟盘（无实盘）。**唯一的 alpha 杠杆** = 一个 LLM 因子循环。

**(A) ⭐⭐ LLM 在因子路径上【只有 2 个触点】**（我逐文件 grep 过）：
- `src/agent/factor_researcher.py:548` —— `propose()`：LLM **提因子假设**（单因子或组合）
- `src/agent/factor_generator.py:324` —— `_llm_propose()`：LLM **写因子代码**（沙箱+未来函数检测+回测+人审）
- ⛔ **而下游全部是纯机械的**：`param_tuner`（扫参/调参）· `constraint_judge`（约束审判）·
  组合权重（`compute_composite` 里 `weights` 被硬性限为符号 `{-1,0,1}`）⇒ ⭐ **LLM 一个都没参与**

**(B) ⭐ 反馈腿【是存在的】，而且带一条很细的防泄漏**（逐字读码）：
`factor_researcher.build_prompt()` 由五段拼成：`DEAD_CONCLUSIONS` · 语义上下文 · 因子字典 ·
`_corr_text(correlated_pairs)`（去重）· **`_past_results_text(limit=15)`**（**历史回喂**）。
`_past_results_text` 回喂的字段：名字 · 因子/参数/分量 · `semantic.event` · 方向 · 持有期 ·
**`status`** · ⭐ **`reject_reason`（「被否决: <原因>」）** · `metrics`。
⭐ **防泄漏逐字**：「**只喂拟合段(前 70% train+tune)统计，不喂 validate 段(后 30%)。
否则 LLM 下一轮候选会看到 validate 段表现 → 间接 fit validate 段 = 伪 OOS。**」
⭐ 且 prompt 里有**研究纪律**：「若上面历史里所有 train 超额都 ≈0/负，说明『价格/成交量动量反转』
这个家族**已枯竭**；请优先探索**新家族**……不要重复提交；不要只改持有期赌运气；
不要翻方向救活失败结果；不要提与已试因子高度相关(|r|>=0.95)的。」

**(C) ⚠ 但数据量极小，且结果全负**：`factor_hypotheses` 表 **共 17 行，100% 是 `rejected`**；
⚠ 回喂窗口是 `limit=15` ⇒ ⭐ **窗口几乎覆盖全表 —— 但那是因为总共只有 17 行**。
实测过的具体失败：`test_t = -0.16 / -0.44 / +0.96`（**均 < 2**）；其中
`analyst_net_upgrade_momentum` 被**未来函数检测正确抓**（没 shift(1) 就用了未来数据）、
`insider_net_persistence` 被**输出契约正确抓**（NaN 占比 100%）。

**(D) ⚠ 本项目 ML 的权威定论（2026-08-28，实测）**：**方向预测已证伪** ——
GBDT 基线（48 特征）test AUC **0.4957**（**低于掷硬币**）⇒ ⭐ **是【特征无信号】，⛔ 不是模型弱**；
换架构也已证伪。⇒ 所以**"训一个更好的方向预测模型"这条路是关的**。

**(E) ⚠ 设备（实测）**：**RTX 4060 Laptop 8 GB 显存** · **15.7 GiB 内存** · Ryzen 9 16 核。
已本地部署 `qwen2.5-3b-instruct`（ollama · GGUF · Q4_K_M · 2.1 GB）。
⭐ **它的能力实测（32 题三元组）**：本地 3B **72%** vs `deepseek-flash` **97%**；
**去水分后明确能力失败 ≈ 6/32**，且**集中在语义类** —— `format` 5/6 过 · `tool_call` 7/10 过，
而 `classify` 5/8 · `extract` 6/8 ⇒ ⭐ **结论是「部分支持」：格式层可下沉，语义层不行**。
⚠ 而它**目前【零业务消费者】** —— 设计里唯一"活的"待办是「L2 的路由代码（格式层下沉）」，**没写**。

========== 二、我找到的四条文献（⚠ 逐字摘要，⛔ 未读全文）==========

**(1) ⭐⭐⭐ `arXiv:2510.04618` Agentic Context Engineering (ACE)**
逐字：「**context adaptation: modifying inputs with instructions, strategies, or evidence,
rather than weight updates**」；两个失效模式：「**brevity bias**, which drops domain insights for
concise summaries, and **context collapse**, where iterative rewriting erodes details over time」；
解法：「treats contexts as **evolving playbooks** that **accumulate, refine, and organize** strategies
through a **modular process of generation, reflection, and curation**」；
结果：「**+10.6% on agents and +8.6% on finance**」；⭐ 「could adapt effectively **without label**…」

**(2) ⭐⭐ `arXiv:2608.24794` CAFE**
逐字：「a coupled problem: **the agent must learn when to request and use feedback, while the critic
must learn corrections from outcome-confounded rollouts as the agent's failure patterns evolve**」；
解法：「a **shared-parameter model alternates between search-agent and critic roles**」

**(3) ⭐⭐⭐ `arXiv:2508.06312` Chain-of-Alpha**
逐字：「a **dual-chain** architecture, consisting of a **Factor Generation Chain** and a
**Factor Optimization Chain**, which **iteratively generate, evaluate, and refine** candidate alpha
factors using only market data, while leveraging **backtest feedback and prior optimization knowledge**」
（⚠ 实验在 **A 股**真实基准上）

**(4) ⭐ `arXiv:2403.01244` Self-Synthesized Rehearsal**
「Mitigating Catastrophic Forgetting in LLMs with **Self-Synthesized Rehearsal**」——
⚠ 用**自合成的旧数据**做复习，⛔ 不依赖保留全部历史训练数据

========== 三、用户的原话（⚠ 决定本问怎么读）==========
> 「**LLM 参与到因子层面（不仅仅是因子里的某一层面），因子反馈到 LLM 进行优化调整等等，
>   这个闭环，是必须的，未来所趋**，可能因为没有考虑到或者思考到的原因**一直判 Fail**。
>   我的思考存在**缺陷遗漏不严谨**，请你深度思考，利用一切方法。」
> 「目前部署的 qwen **可能弱**，**设计层面有没有考虑短期中期长期**，以及变强优化的计划」
> 「**MiMo 不能完全照搬**……**一种方法训练到死，是不能一直进步提升的，像马拉松训练一样**……
>   走一条**适合我们不断变强**的道路」

========== 四、我的推荐骨架（⚠ 请攻击它）==========
⭐ **短期（本周，零训练成本）**：走 **(1) ACE 那条路** —— ⭐ **改"context 当 evolving playbook"，
⛔ 不改权重**。理由：**8 GB 显存下改权重基本不可行**，而 ACE 明确是「without label」且 **+8.6% finance**。
⚠ 而本项目已有回喂的**雏形**（`_past_results_text`）⇒ ⭐ **要做的是把「一段文本」升级成「结构化的 playbook」**
（⚠ ACE 警告的两个失效模式**本项目都会踩**：`limit=15` 就是 brevity bias，反复重写就会 collapse）。

⭐ **中期（本月）**：走 **(3) 的双链** —— ⭐ **把 `param_tuner` 那一层也交给 LLM**，
形成「Generation Chain + Optimization Chain」；⭐ 并用 **(2) CAFE** 的**多角色**（提议者 ↔ 批评者）
⚠ 而不是现在**只有一个角色**。

⭐ **长期（季度）**：⭐ **等数据攒够**（⚠ 现在 17 行，杯水车薪）再谈**续训本地模型**，
且**必须配 (4) 的复习机制防遗忘**。

========== 请只给结论，逐条回答 ==========
**(1)** ⭐⭐ **用户说「这个闭环是必须的、未来所趋」—— 而我实测【闭环已经存在一条腿】
（`_past_results_text` 回喂 `reject_reason`+metrics，且带防泄漏）**。
⚠ **那用户的判断错了吗？还是它对但缺了别的？** ⚠ 请**分别评价**「已有那条腿的质量」与
「还缺哪些腿」。⛔ 不要笼统说"要建闭环"——⚠ 那会把已经有的重做一遍。

**(2)** ⭐⭐ **我的「短期走 ACE」推荐成立吗？** ⚠ 特别是：⚠ 本项目现在**只有 17 行数据、
且 100% 失败** ⇒ ⭐ **在这种"全是负样本"的状态下，"演化 playbook"会不会只是把
17 条失败固化成 prompt 里的教条**？（⚠ 那正是 ACE 说的 **context collapse** 吗？）
⚠ 请给一条**判据**：什么条件下该扩 playbook，什么条件下该**先闭嘴多跑几轮**。

**(3)** ⭐ **「LLM 参与更多层」到底该参与哪几层？** ⚠ 我现在只有 2 个触点。
⚠ 请**排序**（哪一层最该先做），并给每层的**收益/成本**。⚠ 特别是 `param_tuner` 那一层 ——
⭐ 它现在是**扫参**（机械），⚠ **交给 LLM 会不会只是把"赌运气"变得更贵**？

**(4)** ⭐⭐ **用户问「qwen 可能弱，短期中期长期怎么办」** —— ⚠ 我实测它是 **72% vs 97%**。
⭐ **请给一条判据：这 25 个百分点的差距，在【什么用途上】是可以接受的，什么用途上不能？**
⚠ 以及：⭐ **在 8 GB 显存下，"变强"的可行路径到底有哪些**（⚠ 请按**性价比**排序，
⛔ 不要列一堆让我自己挑）。

**(5)** ⚠⚠ **一个我认为最重要、但用户没明说的问题**：
⭐ 用户说「**一直判 Fail**」—— ⚠ 而我实测 `factor_hypotheses` **17 行 100% rejected**。
⚠ **请判断：这更像 (a) 提示词/闭环不够好，还是 (b) 这个市场在这个数据/特征面上确实没有 alpha？**
⭐ 并给一条**能区分 (a) 与 (b) 的可复跑判据**（⚠ 我要的是"怎么知道"，⛔ 不是"多试几次"）。
⚠ 因为我担心：⭐ **如果真是 (b)，那把闭环做得再好也只是更快地撞墙。**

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
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), ch.get("finish_reason")))

    p = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-factor-llm-loop-20260928.md"
    p.write_text(
        "# DeepSeek 咨询（2026-09-28）：**「LLM ↔ 因子」闭环该怎么设计才【能一直变强】**\n\n"
        "> ⭐ 按用户新规**给全**（⛔ 不抽象化）；⛔ 唯一不给的 = 凭据值。\n"
        "> ⭐ 用户五点逐字见 §三；★ 本问**带上现场实测 + 四条文献 + 我的推荐骨架**，\n"
        "> 并明确请它**分别评价「已有的腿」与「缺的腿」**（⛔ 免得把已有的重做一遍）。\n\n"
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
