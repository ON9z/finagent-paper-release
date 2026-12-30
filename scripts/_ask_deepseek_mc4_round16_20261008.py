# -*- coding: utf-8 -*-
"""问 DeepSeek（第十六轮）：**P3 这道门落地的形状** —— 冻结语义集 N≥60 怎么造 · 双盲金标怎么操作 · few-shot 基线确切定义。

背景：用户 2026-10-08 裁「能力门按 P3 走」⇒ 我需要把 P3 从一条**闸的措辞**变成**可执行的三件前置**。
⚠ 这是【实现形状】，按「问 DeepSeek 是动作触发」的规矩，动手前先问。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十六轮）：把一条**既有预注册闸 P3** 落成**可执行的前置工作**。⛔ 不重开 architecture/臂设计。

═══ 0. 我喂给你的事实，**逐条都是当场实测**（⛔ 不是转述别人的概括）═══

【尺子】`evals/frozen/tool_contract_v1/tasks.jsonl`，N=203 = tool_call 53 / extract 50 / classify 50 / format 50。
        打分器在 `evals/run.py` 的 `_score_tool_call/_score_extract/_score_classify/_score_format`。
【基线】本地 `qwen2.5-3b-instruct`（q4）temperature=0 ⇒ **164/203**，逐类 = tool_call 34/53 · extract 43/50 ·
        classify 39/50 · format 48/50。**失败 39 条**。
【语义失败】fails ∩ {extract,classify} = **18 条**（extract 7 + classify 11）。
【老师】deepseek-flash 在**202 题**（1 条空回复）上 **193 分**，失败 9 条。
【生成器】`evals/_gen_tool_contract_v1.py` = **人手字面量表**（`add_argument` 0 命中 · `random`/`seed` 0 命中）
        ⇒ 8 个模板、⛔ 无种子无采样 ⇒ **采不出同分布新样本**。
【语料】本仓**无现成语料**（fs 无 · `llm_calls` 2913 行只有元数据 · `agent_decisions`/`agent_memories` 0 行）。
【已验】`good_of(task)` 对**新写的**实例是 label-exact（我当场喂靶：4 条新实例全绿 + 同 4 条喂坏答案全红）。
【器械】RTX 4060 Laptop 8GB（可用 ≈6.5GB）· transformers **v5** · peft 0.21 · bnb 0.50 · **trl 未装**。

═══ 1. 用户刚裁的**那条闸**（原文逐字，来自 `docs/decision-llm-distillation-20260919.md`）═══
  `:26`/`:238` 「在**冻结的语义可判别集**上 **N ≥ 60**，相对**冻结 few-shot 基线** **净提升 ≥ 6 题**，
             且**所有确定性 `evals` 不红**」
  `:280` 「蒸馏后学生相对**冻结的 few-shot 基线**净提升 **≥6 题**，且 `format`/`tool_call` **不降**」
  `:385` 「语义冻结集不存在 / `N < 60` / **无人**工双盲金标 ⇒ **停语义蒸馏**」
  `:21` 「⚠ **噪声带宽就是 6 题**，写成『≥2 题算成功』= 自欺」
  `:240` 「分母从 24 提到 60 ⇒『+6 题』才是一个有意义的带宽」
  ⇒ 用户裁决：`能力门按 P3 走（N≥60 + 人工双盲金标 + 净提升≥6）`。

═══ 2. 所以我手上凭空多出三件前置（我的理解，请你**证伪或修正**）═══
  (a) 一份**新造、训练前冻结、与训练语料不泄漏**的**语义可判别集 N≥60**；
  (b) 它的**人工双盲金标**；
  (c) 一份**冻结的 few-shot 基线**（在与 (a) **同一集合**上量）。
  ⚠ 而**主确认门**另有一条：`C0 = 202`（203 剔 tc32）· `net ≥ 16` · **vs 训练前**（⛔ 与 (c) 不是同一个对照）。

═══ 3. 请你只裁下面五问 ═══
Q1. ⭐ **「语义可判别集」怎么划才不自我拆台？** 我的候选：(i) 新写 extract/classify 实例，≥3 个**新模板**，
    每模板 ≥20 条 ⇒ ≥60；(ii) 从 203 的 100 条 extract/classify 里**挑**。
    ⚠ 我担心 (ii)：203 的 criteria 是**规则构造**的（MANIFEST 自陈 known_good 由 `good_of` 从 criteria 生成，
    ⛔ 非人工金标）⇒ 拿它当「语义可判别集」，等于**用一把尺的答案去当另一把尺的金标**。
    ⇒ (i)/(ii)/别的？请说理由 + 说清「与训练语料的模板关系」（我能让新写的训练实例只用**另一批**模板）。

Q2. ⭐⭐ **「人工双盲金标」在【只有一个人类】时的确切操作形状。** 逐字问：
    (a) 「双盲」是**必须有 ≥2 个独立标注者**，还是「标注者**看不到模型输出**」就算双盲？
    (b) 只有一个人类（用户）时，这条门**算不算成立**？
    (c) 若不算，最低成本的**合规替代**是什么（例如：≥2 个**不同模型**独立标注 + 人裁分歧？
        ⚠ 我怀疑这**不满足**「人工」二字，请明确说）。⛔ 别和稀泥。

Q3. ⭐ **「冻结 few-shot 基线」的确切形状**：几个 shot？从哪取（同一 N≥60 集里取？⇒ 那会污染。
    从 203 取？⇒ 跨集）？「类型正确 schema」这个提示**原文怎么给的**？温度/重复次数？
    ⚠ 它是要**冻结**的 ⇒ 请给出**可复跑**的定义（我打算把 prompt 模板 + shots + 解码参数一起冻进一个 json）。

Q4. ⭐ **`N ≥ 60` 是下界还是目标**？门⑤ 的分母是 **60** 还是**我实际造出的条数**？
    ⚠ 若我造了 80 条，`net ≥ 6` 是在 80 上算（更松）还是在 60 上算？哪个**忠于原文**？

Q5. ⭐⭐ **漏泄面**：能力门⑤ 的集合要与**哪些东西**不相交？我数出至少三个：
    训练语料（模板+实例）· 203 本身 · **few-shot 基线的 shots**。
    ⚠ 有没有我**没想到**的第四个？（例如：`semantic18` 那 18 条失败**既是训练目标域 `T_true` 的一部分**，
    又是 203 的子集 —— 它们能不能同时出现在能力门集里？我认为不能，请你判。）

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。⛔ 独立判断，不要附和。
⛔ 若你认为 P3 落不成可执行形状，直说，并说**该回去改哪一条**。
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({
            "model": "deepseek-v4-flash",
            "messages": [{"role": "user", "content": Q}],
            "temperature": 0,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    rc = ch.get("reasoning_content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if len(c) < 300 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc4-round16-p3-shape-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十六轮（P3 落地形状：冻结语义集 / 双盲金标 / few-shot 基线）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round16_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 为什么要问：用户 2026-10-08 裁「能力门按 P3 走（N≥60 + 人工双盲金标 + 净提升≥6）」⇒\n"
        "> 需把 P3 从**闸的措辞**变成**可执行的三件前置**。这是实现形状，按动作触发的规矩先问。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
