# -*- coding: utf-8 -*-
"""问 DeepSeek（第 53 轮）：MC-4 **换底座**这条线的【最优形状】—— 用户刚裁「要走,确保最优」。

⚠ 触发（动作触发，⛔ 不是想起来才问）：用户 2026-10-12 逐字「1.要走,确保最优」。我上轮把待裁②
   写成「换更大底座(7B)」，用户批「走」。⇒ **形状**（哪个底座 / 顺序 / 与蒸馏的关系）是设计类，
   而**形状类错测试抓不到** ⇒ 动手前问。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261012" / "deepseek-mc4-round53-base-choice-20261012.md"

Q = """⭐ MC-4，接第 52 轮（「容量不是瓶颈，底座先验已饱和」—— ⚠ 那是**断言、未实测**）。
本轮只问一件：**用户刚批「换底座，追求最优」，这条线的最优形状是什么。**

【A. 现状·逐字】
· 项目 = 本地 Qwen2.5-3B-Instruct + QLoRA(4bit NF4/double-quant/bf16)，单卡 **RTX 4060 Laptop 8GB**
  （实测 **8188 MiB 总 / 7435 MiB 空**，串行）。四类任务 tool_call/classify/extract/format，确定性打分。
· 冻结尺 cf4–cf7（cf5/6/7 = 主判）；基线 = **3B 宏均 164**（macro = 四类准确率均值）。WIN = 宏均 ≥ +1.5pp（4 seed）。
· ⭐ **已六败**：数据侧【同分布更多数据】整类**三证据判死**（§25 4×算力 · §26 训cf毁指标 · §30 措辞 r≈0）；
  改尺子题面（tools_hint v2）**对本地 3B 机制性净负**（−8、弄坏 11 条，已回滚）；换名/重复两杠杆净 0；训练路径 §25 收线。
· ⭐ **§31 容量探针（我实测）**：冻结 cf7 的题**逐字同一 `build_prompt`** 喂 **deepseek-v4-flash** 零样本、
  同一条 `SCORERS` ⇒ 3B 的 `iwencai_news` **0%→80%** · `cl_tsign` **61%→100%**。
  ⇒ 残败里有一块 = 【能力/容量】差距（⛔非题错·⛔非尺错）。⚠ 但探针**只证"大模型会"**，⛔ 未证"3B 学得到"。
· ⭐ **蒸馏 v2 已冻结**（`docs/mc4-distill-v2-frozen-20261010.md`，硬门 G1–G5 + 停手条件 + 旁挂哈希 + 官方入口
  `scripts/mc4_distill_v2_precheck.py`）：老师**只产 prompt+canonical**，criteria 由确定性脚本编译自证；
  30 条 pilot 才放大。⚠ **未执行**（冻结件逐字「今夜不执行 / 不是执行许可」）。
· 用户长设指令（逐字）：**「蒸馏、训练模型一定要做、一定要成功、长期做且不断进步」**。
· 本期新增裁决（逐字）：**「要走,确保最优」**。

【B. 我实测的候选底座（hf-mirror 可达 http 200；本地仅存 3B 快照，huggingface.co 超时 000）】
· **C1 = Qwen3-4B-Instruct-2507**：4.0B 总/3.6B 非嵌入 · 36 层 · GQA 32Q/8KV · 262K ctx · **仅非思考模式**；
  官方明列「**tool usage** 显著提升」（2507 代）。4-bit 权重 ≈ **2.5 GB**。
· **C2 = Qwen3-8B**：8B dense（2504 代）· 思考/非思考可切（须 `enable_thinking=False`）；官方列 agent 能力领先。
  4-bit 权重 ≈ **4.9 GB**。
· **C3 = Qwen2.5-7B-Instruct**：与现 3B 同族、成熟；4-bit 权重 ≈ **4.4 GB**。
⚠ **我的 VRAM 估算（⛔ 未实测，只是算术）**：NF4 权重 + LoRA(r=16, 7 proj) + PagedAdamW8bit 优化器 + 梯度检查点下
  seq=1024/bs=1 的激活 + CUDA 上下文/碎片。C2 ≈ **7.4 GB**（**贴 7435 MiB 上限 ⇒ OOM 风险**）；
  C1 ≈ **4.5 GB**（舒适）；C3 ≈ **7.0 GB**（偏紧）。

【C. 我的二次思考 + 怀疑（请逐条裁或推翻；⛔ 别顺着我）】
· **D1｜"换底座"是不是这条线上最优的那一步？** 我怀疑**蒸馏（老师→3B 学生）可能才是**：它直接搬 §31 探针证的
  「能力差」，而**不动底盘**（冻结语料/尺子/cf4–cf7 的 164 基线全部保住）；换底座反而**作废 3B 基线**（= 开新线）。
  ⚠ 但用户对"7B"逐字说了"走"。
· **D2｜若走容量轴，3B→4B 只 +29% 参数，够吗？** §31 探针用的是**远大于 8B** 的老师 ⇒ 若"容量"是主因，**4B 可能不够**，
  必须 8B；而 8B 的 VRAM 又贴上限。这是一个**夹逼**。
· **D3｜顺序**：先（i）8B 冒烟验 VRAM，还是先（ii）跑已冻结的蒸馏 v2 pilot 拿读数，还是（iii）并行？
  ⚠ 并行 = 两条线抢同一张卡（串行）⇒ 实际顺序执行，但我该先做哪条？
· **D4｜换底座后什么必须【重新冻结/重新登记】？** 本仓有预注册台账 `docs/v3-preregistry.jsonl`（按【因子】定形，⛔≠训练方法）；
  蒸馏 v2 用「正文+旁挂 .sha256」。新底座 = 新基线 ⇒ 我该冻结什么、登记什么，才不至于"换完底座与 164 不可比而不自知"？
· **D5｜我怀疑"确保最优"被我读窄了**：也许正解不是三选一，而是**「换底座 + 蒸馏」共用同一批老师数据**（老师产 4B 也能学的 canonical）。

════ 请逐条裁（⛔ 别顺着我；宁可说"你问错了"）════
【Q1】**该选哪个底座？** 请点名 C1/C2/C3 之一或给第四选项，并给**唯一判据**（⛔ 不说"看情况"、⛔ 不"都行"）。
【Q2】**"换底座"与"蒸馏"哪个是这条线的最优【主】杠杆？** 给**顺序**（先做哪个、另一个做完怎么上）。
【Q3】D2 的夹逼：在 8GB + 4-bit QLoRA 下，**容量增益** vs **OOM 风险**怎么裁？给一条**冒烟判据**
     （什么量到就继续 / 就退 C1），⛔ 不要"跑跑看"。
【Q4】D4：换底座时**必须同时冻结/登记什么**？给可执行清单（1 个文件 + 1 条断言级别）。
【Q5】⚠ 什么**可观测信号**能证明「换底座这件事本身就是错的」（= 该停手回 3B+蒸馏）？给信号，⛔ 不要"如果效果不好"。

════ 共同约束 ════
· 单卡 8GB 串行 · ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
· 可引用反制：「可见的阈值会被优化掉」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」·
  「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·
  「修好一个故障，会移除一条依赖这个故障的隐性路径」·「一条不在自动通路上的断言 = 不存在」·
  「先读它自己声明的规矩，再下断言」·「在【变化前后】读数相同的证据，判不了这次变化」。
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
        "# DeepSeek 咨询（2026-10-12 · 第 53 轮）：MC-4 换底座的最优形状（用户裁「要走,确保最优」）\n\n"
        "> ⚠ 触发：用户逐字「要走,确保最优」。形状（哪个底座/顺序/与蒸馏的关系）是设计类 ⇒ 动手前问。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
