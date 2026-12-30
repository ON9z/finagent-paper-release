# -*- coding: utf-8 -*-
"""问 DeepSeek（第九轮 · 训练分支的**落地形状**）：五问，⛔ 不许视情况。

为什么必须问（[[work-style-ask-deepseek-is-action-triggered]]）：前八轮问的都是【判据】。
⚠ 落地形状（底座 / LoRA vs QLoRA / 预算 / 数据来源 / 一轮还是多轮）**从未问过** ——
而它是「按推荐动手」之前必须先问的那一类；判「不需要问」也要写理由（这里判不了）。

⚠ 本轮我**新查了外部材料**（WebSearch 综合，⛔ 数字未一手核），带来三条【反向】证据
（约束税 / QLoRA 毁选择 / per-field 劣化）—— 一并喂给它，⛔ 不藏。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值（准则：dump 整个对象 = dump 里面的凭据）。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第九轮 · MC-4 训练分支的**落地形状**：五问，⛔ 各选一个，不要视情况）。

═══ 背景（都是本仓已实测 / 已裁的，⛔ 非我编）═══
· 尺：`evals/frozen/tool_contract_v1/tasks.jsonl`，N=203（tool_call 53 / extract 50 / classify 50 / format 50），判据全确定性。
· 基线（v1 尺，temperature=0）：ollama qwen2.5-3b-instruct = 164/203；deepseek-flash = 192/203。
· 本地 39 个错按【失败面】拆 = **契约面 17 + 语义面 22**（云 11 错 = 契约 3 + 语义 8）。
  ⇒ 例外单只批「格式/契约面」⇒ 训练**上界 = 17/203 = 8.4%**。
· 你第三轮 Q1=(b)：仍走例外单，训练目标只做格式/契约面，上界 17，附 4 条件。
· 你第四轮 Q1=(b)：**本地主判口径剔 `tc32`** ⇒ 干净分子 = **16/203**；原始 17 另报；训练目标集仍列 17，`tc32` 标污染。
· 你第八轮（现行判据）：**通过 iff `net ≥ 3` 且 单侧 exact McNemar `p < 0.05`；否则回滚。**
  `net = b − c`（b=错→对，c=对→错）；`c=0` 不作硬条件；`p = P(Bin(b+c, 0.5) ≥ b)`。
· ⚠ 但**预注册绿线**（出自本项目 `docs/decision-*`，已回溯原文）是 **净提升 ≥ 16/200（8pp）**
  ⇒ 按字面**要修掉 16/17 ≈ 94% 的契约面错题**。⚠ **这两条线差很大，见 Q1。**
· 底座：用户此前落点是 `qwen2.5-3b` **GGUF** —— ⚠ 量化过的 GGUF **不能再训**（要回全精度底座）⇒ 底座要重定。
· 硬件：本机 GPU/显存 **我从未量过**（未核）。有 `ollama serve` 在跑。

═══ 我新查的外部材料（⚠ **只有 WebSearch 综合，⛔ 数字未一手核**，只作机制方向用）═══
  L6 约束解码把 schema 合法率抬到 ~100%，但 content accuracy 不到 1.0；
     **类型强转/结构错位 = 可救回；指令语义错 = 救不回**。
  L7 「约束税/格式税」：硬掩码保合法的同时**降低语义准确**（综合称 10–30%；某日历任务 −43.5 分）。
  L8 JSON-Schema 约束 + 工具调用同开时，开源模型**停止调用工具**（schema 仍合法）。
  L9 QLoRA 反例：某 LLaMA-8B，**QLoRA = JSON 合法 100% 但函数选择 6.15%**；LoRA = 84.62%。
  L10 「Valid JSON, Wrong Answer」：微调后总量变好而**特定字段劣化**，**枚举预测在各尺度都变差**。

═══ 我的自攻击（⚠ 已当场复算，⛔ 非手算）═══
  乙修 17 / 劣 0 ⇒ net=17, p=0.000008 ⇒ 通过
  乙修 8  / 劣 2 ⇒ net=6,  p=0.054688 ⇒ 回滚（差一点）
  乙修 17 / 劣 6 ⇒ net=11, p=0.017345 ⇒ 通过
  乙什么都不做   ⇒ net=0,  p=1.0      ⇒ 回滚

═══ 请你裁（⛔ 各选一个，不要视情况）═══
Q1. **哪条线管事**：预注册 `净提升 ≥ 16/200` 还是你第八轮的 `net ≥ 3 且 p<0.05`？
    ⇒ (a) 用第八轮（net≥3 ∧ p<0.05），预注册 16/200 降为「目标值、不作门」；
    ⇒ (b) 用预注册 16/200（⇒ 还要不要 p<0.05？）；
    ⇒ (c) 两门都要（取更严者）；⇒ (d) 别的（写明）。
Q2. **底座与适配器**（⛔ GGUF 不可训）：给一个**本机可训**的具体底座 + 路线。
    ⇒ (a) 全精度 Qwen2.5-3B-Instruct + LoRA(r=?)；
    ⇒ (b) 同底座 + 4-bit QLoRA（⚠ 但你要给我 L9 反例**不适用**的理由）；
    ⇒ (c) 更小底座（1.5B/1.7B）+ LoRA；(d) 别的（写明 r/alpha/lr/epochs 或给范围）。
Q3. **预算**：给**可抄的** `stop_when` 数值（⛔ 禁 `done_when`）：
    ⇒ 本机单轮墙钟 ≤ ? 小时 · 磁盘 ≤ ? GB · 训练样本数上限 ? · 最多几个 epoch ？
Q4. **数据来源**：训练集从哪来才**同时**满足 ① 不含 203 尺子/原 32 题/隐藏集的 prompt+answer（你第三轮条件 1）
    ② 能覆盖那 17 条契约面？⇒ 合法候选 = 生产 schema（工具 registry 的公开文档）。
    请给一个**可抄的合成规则**（谁产出、怎么去重、怎么防「把答案键抄进反例」）。
Q5. **一轮还是多轮**：第一轮不达线 ⇒
    ⇒ (a) ⛔ 立即回滚、永久停（与 `stop_when` 一致）；
    ⇒ (b) 允许**一次**预注册的配方修正后重跑（若是，请写明「修正」允许动什么、⛔ 不许动什么）。
    ⛔ 二者互斥，请选一个。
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
           / "deepseek-mc4-round9-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第九轮（训练分支的落地形状：五问）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round9_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 前八轮问的都是【判据】；本轮问**落地形状**（底座/路线/预算/数据/轮次）——\n"
        "> 按 [[work-style-ask-deepseek-is-action-triggered]]，这是「按推荐动手」前必须先问的那一类。\n"
        "> ⚠ 新查外部材料只有 WebSearch 综合（⛔ 数字未一手核）；三条反向证据已一并喂入。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
