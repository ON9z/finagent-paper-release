# -*- coding: utf-8 -*-
"""问 DeepSeek（第 29 轮）：B 臂（Dolly 回放）的**落地形状** —— 我量出它撞在训练器的硬约束上。

⚠ 触发（动作触发，⛔ 不是"想起来才问"）：用户 2026-10-10 点名「B 臂 Dolly 跑」。
   我做完侦察后发现：**B 臂不是一个"照 A 臂抄一遍"的任务** —— 它撞在 `mc4_qlora_train` 的
   三处硬约束上，而**形状类错测试抓不到**（顾问第 25 轮原话）。⇒ 动手前问。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261010" / "deepseek-mc4-round29-armb-shape-20261010.md"

Q = """⭐ 接着 MC-4 第 28 轮。这次**不是**问方向，是问一个**落地形状**：B 臂（Dolly 通用回放）该长什么样。

【A. 背景】§8.2 的三臂：C0（原配比）· A（重配比到尺子）· **B（原配比 + ~15% 通用指令回放）**。
    C0 vs A 已于 2026-10-10 06:55 判完 ⇒ **【不可区分】**（Δmacro=+0.91pp · 95%CI=[+0.10,+1.71] ·
    δ_min=1.5pp ⇒ 未跨过；无子类否决）。用户随后点名「B 臂 Dolly 跑」。

【B. 我实测到的四件事实（⛔ 不是推断，都是当场量的）】

（1）Dolly 已到手：`hf-mirror.com` 拉到 `databricks-dolly-15k.jsonl`，**15,011 行 / 0 坏行**。
    ⚠ 完整性：下载字节 sha256 = `2df9083338b4abd6bceb…`，**恰好等于**响应头 `X-Linked-Etag`（HF 的 LFS oid）。
    ⚠⚠ 但 `huggingface.co` 直连 **000**（不可达）⇒ **hash 只是镜像自述**，我**没有第二条独立通路**核它。
    类别：open_qa 3742 · general_qa 2191 · classification 2136 · closed_qa 1773 · brainstorming 1766 ·
    information_extraction 1506 · summarization 1188 · creative_writing 709；带 context 的 4467 行。
    response 长度 中位 186 字符 / 最大 26,018 字符。

（2）**训练器的预算我已经量成两个数**（`logs/tmp/_mc4/_arm_token_budget.py`，用训练器自己的 `load_corpus`+`encode`）：
      arm  rows  steps  label_tok  tok/row
      C0   330   61     6857       20.8
      A    330   61     7326       22.2     ← ⚠ A 的监督 token 比 C0 多 **+6.8%**（已在 §10 记为混杂）
    ⭐ 步数公式实测 = `(rows*3)//16` ⇒ **步数相等 ⇔ rows ∈ {326,...,330}**。
    ⇒ ⚠⚠ **"加 ~15% 回放"与"同步数"在算术上互斥**：加 ~58 行 ⇒ (388*3)//16 = **72 步**，不是 61。

（3）`mc4_qlora_train.load_corpus`（源码逐字，⛔ 不改这个文件——它被跟踪）：
      · 要三份件 `tasks.jsonl` / `y_hard.jsonl` / `train_prompts.jsonl`，**id 集合必须相等**；
      · 对**每一行**断言 `prompt == build_prompt(task)` —— 不逐字节相等 ⇒ **SystemExit**；
      · 而 `build_prompt(task)`（`evals/run.py:236`）**硬取** `task["criteria"]`、`task["input"]`、
        `task["type"] ∈ CONTRACTS`（四个契约类型之一）。
      ⇒ ⭐ **一条 Dolly 行在结构上不可能满足这个断言**（它没有 criteria、类型不在四类里）。

（4）`encode()` 把答案写成 `json.dumps(row["answer"], ensure_ascii=False)` ⇒ 助手段恒是 **JSON**；
    且 **答案本身超 `seq=1024` 的样本会被丢弃**（返回 None，由上层数出来）。Dolly response 中位 186 字符、
    最长 26,018 ⇒ 不筛长度就会有一大批被丢。

【C. 我的思考（⛔ 若错请直接推翻）】

· **C1 表示法**：既然不许改被跟踪的训练器，我打算**只猴补 `load_corpus`**（写一个
  `run_seed_replay.py`，照 `run_seed.py` 已有的做法**只换 seed**那样，只换语料加载器），
  训练循环/遮罩/loss/优化器**逐字不动** ⇒ 唯一变量 = 语料。Dolly 行的 `prompt` 直接给（不再过 `build_prompt`）。
  ⚠ 副作用：那些行的题面**不含** MC-4 的契约串 ⇒ 回放行的"形状"与主训练行不同。
· **C2 答案格式**：`encode()` 会 `json.dumps` 一切。Dolly 是自由文本 ⇒ 会被包成 **JSON 字符串**
  （`"Virgin Australia commenced..."`）。我倾向**接受它**：理由是「回放句教模型"有时用散文答"会直接
  侵蚀冻结尺子的输出契约，而那个契约是我们要保的东西」。但我不确定——请裁。
· **C3 预算**：步数等不了（B2 已量）。我倾向 **保留 C0 的 330 行原样 + 再加 Dolly 行**（⇒ B ⊃ C0，
  B 与 C0 的**唯一差别就是回放**），并**把步数/ token 增量写成混杂**（照 A 的先例办）。
  ⛔ 另一条路是「砍 MC-4 行凑回 330」，那样 B 相对 C0 **同时**动了两个东西 ⇒ 我判断更坏。
· **C4 通用 holdout**：§8.2 要「一个通用指令 holdout（防回放只刷契约分）」。⚠ 问题：Dolly 的
  参考答案是**自由文本**，本仓的评分器全是**契约判分**（`_score_tool_call/_classify/_extract/_format`），
  **一条都用不上**。我的候选：⒜ 留出 summarization+information_extraction（doc 点名的那两类），
  在这些 **held-out 行上算 NLL**（客观、便宜、可预注册；⚠ 但它是**代理量**）⒝ 用 LLM 当裁判做成对比较
  （更贴"能力"，但多一个活动部件+一套评分口径要预注册）⒞ 本轮不做 holdout、写下来。
· **C5 判据落地**：B 需要**自己的冻结计划**（`baseline=C0, treat=B`，同 5 预注册 seed，
  同 δ_min=1.5pp / 子类否决 4 题），⛔ 且必须在**任何一条 B 读数产生之前**冻结 + 旁挂哈希
  （照 C0/A 那份 `docs/mc4-analysis-plan-20261010.json` 的形状）。
  ⚠ 我担心的是：**用同一批 seed 复用同一套阈值**会不会构成"第二发子弹"（打两次总有一次过）——
  如果你认为会，请给防它的落法。

════ 请逐条裁（⛔ 别顺着我） ════

【Q1】C1/C2：Dolly 行**该怎么进这个训练器**？特别是 **JSON 包不包**？（请给可执行判据，⛔ 不要说"看情况"）
【Q2】C3：预算该保「步数」还是保「MC-4 部分不动」？若都不保，请给第三条路。
      ⛔ 并请明说：**B 赢的话，能把多少归给"回放"** —— 在步数 +16% 的既成事实下。
【Q3】C4：通用 holdout 选哪条？若选 ⒜（NLL），请给**预注册的阈值形状**（什么叫"下降不超噪声"）；
      若选 ⒝，请给评分口径的最小可用形状；⛔ 若你认为本轮该 ⒞，直接说。
【Q4】C5：同一批 5 个 seed 跑第二个对照（B vs C0），**算不算多重比较**？
      若算，请给一个**现在就能写死**的修正（例如阈值怎么调、或要不要换一批 seed）。
【Q5】⚠ 什么观察能证明我这次**做 B 这件事本身**是错的？给**可观测信号**（可据此提前停手）。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
· 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
  「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
  「在变化前后读数相同的证据，判不了这次变化」·「一条不在自动通路上的断言 = 不存在」·
  「照你看见过的那一次失败造的守卫，只在那个方向上有效」。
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
        "# DeepSeek 咨询（2026-10-10 · 第 29 轮）：B 臂（Dolly 回放）的落地形状\n\n"
        "> ⚠ 触发：用户点名「B 臂 Dolly 跑」；侦察后发现它撞在训练器三处硬约束上 ⇒ 动手前问。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
