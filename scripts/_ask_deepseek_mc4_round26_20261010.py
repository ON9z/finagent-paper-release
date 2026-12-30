# -*- coding: utf-8 -*-
"""问 DeepSeek（第 26 轮）：MC-4 的【评分标准 / 训练 / 蒸馏】怎么更新 —— 融合已完成马拉松的实测。

⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界/改裁决，动手前先问；判『不需要问』也要写下理由」。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
⚠ 本问**不改任何东西**，只求裁形状与判据。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261010" / "deepseek-mc4-round26-method-20261010.md"

Q = """⭐ 直接给结论 + 可执行形状。我会照着动手，所以请写清「动手条件 / 停手条件 / 什么观察算我错了」。

【场景】本机微调一个小模型（Qwen2.5-3B-Instruct，QLoRA），让它学会一套**工具调用契约**。全部数字都是本机实测。

【① 尺子（评分标准）】= `evals/frozen/tool_contract_v1/tasks.jsonl`，203 题，冻结，
由 `evals/run.py` 的 `_score_*` 判分。分 4 类（实测）：
```
tool_call 53 (26.1%) · classify 50 (24.6%) · extract 50 (24.6%) · format 50 (24.6%)
```

【② 语料（训练）】= `evals/frozen/mc4_corpus_v1`，512 题，目标 = 每题自带的 `good_of(task)`
（一个**确定性函数**，把 criteria 归一成规范 JSON）。**无老师答案**。分 4 类（实测）：
```
tool_call 208 (40.6%) · classify 160 (31.2%) · extract 96 (18.8%) · format 48 (9.4%)
```
⇒ ⚠ 我实测出的**配比错位**：`format` 在语料里的权重 = 尺子的 **0.38×**（2.6 倍欠训）；
`tool_call` = 尺子的 **1.56×**（超训）。

【③ 已跑完的马拉松（同工具链、同尺子，全部实测）】
- **五臂分离**（每臂 3 次，temperature=0，num_ctx=4096）：
  `A`(基线GGUF)=**164.67** · `B_q4`=155.33 · `B_f16`=158.33 · `T_q4`=**165.00** · `T_f16`=**173.00**
  ⇒ `Δ训练@f16 = +14.67` · `Δ训练@q4 = +9.67` · 量化负担_B=+3.00 · 量化负担_T=+8.00 · **交互项 +5.00**
- **上一轮马拉松的分类型**（bf16/NF4 两档）：`classify` **两档都退化**（−4 / −6）；`extract` 两档都涨（+7 / +8）。
- **训练 loss 降到 ~0.0005** = 512 题被背下来了（3 epoch）。
- ⚠ 已发现 `T_f16` 三次跑出**完全相同的 173**（零方差）⇒ 那个"3 次"量的是**解码确定性**，⛔ 不是训练种子方差。
  （训练种子方差**正在补测**：4 个新 seed × 训练+评测，约 2 小时。）

【④ 蒸馏（老师）的现状 —— 这是我最想被批判的一段】
老师 = 一个云端强模型。**采纳规则**（已冻结）：
- `tool_call` 类：训练目标**永远是 `good_of`**，老师只用来**验题**（不进语料）。全类 208 题。
- 其余三类：老师答案**只有同时满足** `score_*(老师答)==1` **且** `canonical(老师答)==canonical(good_of)`
  才被采纳为训练目标。⛔ 注意这个 `canonical 等价` 是**采纳的必要条件**
  ⇒ ⭐ **被采纳的老师目标，按构造就与 `good_of` 规范等价** ⇒ 它换的是**表面形式**，⛔ 不是内容。
- 采 32 题探针时用了 R=5 ⇒ **32×5 = 160 次调用**（这就是"160 老师调用"的来源）。
- 另有一条门：某类采纳率 < 0.70 ⇒ **该类整体不接入**；而它**只在 n ≥ 128/类 时才生效**。
  ⇒ 实测：语料里**只有 `classify`(160) 越过 128**；`extract`(96) 与 `format`(48) **都不触发这条门**。

【我查到的外部依据（arXiv 摘要，我读过原文摘要，⛔ 不是搜来的二手话）】
- **CURLoRA**（arXiv:2408.14572）：用 CUR 分解做 LoRA，U 初始化为零、反向概率选行列当隐式正则
  ⇒ 在**数据有限**时缓解灾难性遗忘，且**保持基座困惑度不变**。
- **CF 实证**（arXiv:2308.08747）：1b–7b 模型在持续指令微调中**普遍**发生灾难性遗忘；
  且 ⭐「**通用指令微调可以缓解后续微调中的遗忘**」。

【你怎么看 —— 请逐条裁，⛔ 别顺着我说】

【Q1】⭐⭐⭐ 用户的原话是「**160 老师不够我加到 300+**」。但按 ④ 的构造，
      老师调用买到的似乎是：`tool_call`=**纯验题（对训练零作用）**· 其余三类=**表面形式**。
      ⇒ **「多加老师调用 ⇒ 更好的蒸馏」在这个设计下成立吗？** 请正面回答。
      若不成立：⭐ **那 300+ 次调用应该花在哪、以什么形状花**，才能**真的改变训练目标**、
      而不是只改表面形式？（我看到的一条路：把老师用在**模型答错的题**上，
      让老师答案**替换** `good_of` 当目标 —— 但这要一个**不碰尺子**的 dev 分裂。
      ⚠ 请指出这条路的风险，以及它与「`good_of` 是确定性函数」是否冲突。）
【Q2】⭐ **评分标准**该怎么改？具体三问：
  (a) 头条指标用 **4 类宏平均**（每类等权）还是 **总正确数/203**？给判据。
      （⚠ 我实测到 4 类配比 26.1/24.6/24.6/24.6 ⇒ 二者在**尺子上**几乎相同；
       但在**语料上**差很多 —— 这影响吗？）
  (b) 训练种子方差（正在补测）该做成**报告里的一个带**（mean±std），还是**一条硬门**
      （Δ 不超过噪声带 ⇒ ⛔ 不许宣布为胜利）？给判据。
  (c) `classify` 两档都退化 —— 评分标准**该不该**加一条「**任一子类退化 ⇒ 不许宣布整体提升**」的否决项？
【Q3】⭐⭐ **防、减**（用户点名：「n 次后的防、减交给你了」）。我看到四条候选，
      请**选并给判据**，⛔ 别全都要：
      (A) **语料重新配比**，照尺子（把 `format` 从 9.4% 提到 ~24.6%，`tool_call` 从 40.6% 压到 ~26%）；
      (B) **掺一条通用/回放切片**（文献说的"通用指令微调缓解遗忘"）；
      (C) **CURLoRA 式初始化**（换 LoRA 初始化，治有限数据下的遗忘）；
      (D) **分类损失加权**（给弱类更高权重）。
      ⚠ 并回答：`classify` 的退化，**根因**更可能是「配比」（A/D）还是「遗忘」（B/C）？
      你怎么**用一个实验**把这两个根因分开？（⭐ 设计里请给出可观测的判别信号。）
【Q4】⚠ 语料与尺子**实例级零重叠**已核，但**模板级未核**（MANIFEST 自述 `heldout_template: "unverified"`）。
      ⇒ **怎么量"模板级泛化 vs 记忆"**？给一条**可执行的判据**（能跑出一个数的那种）。
【Q5】⭐ 如果这一夜只能做**一件事**，你选哪件？为什么？
【Q6】⚠ **什么观察会证明「按你判的做」是错的**？给**可观测信号**，⛔ 别给「出问题就回滚」。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
· 本项目的可引用反制（若相关请引用）：
  「**存在 ≠ 有意**：代码库是沉积层，不是考古现场」·
  「**隐患被一个默认值挡着：它看起来像不存在**」·
  「**判据的粒度不得粗于事实的粒度**」·
  「**优化类任务没有『完成』，只有『停止』**」·
  「**可见的阈值会被优化掉**」·
  「**在变化前后读数相同的证据，判不了这次变化**」·
  「**代理量当锚点会双向错：能直接量，就别用代理**」。
"""


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); print(c[:400]); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-10 · 第 26 轮）：MC-4 评分标准 / 训练 / 蒸馏 的更新形状\n\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状/口径边界，动手前先问」。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
