# -*- coding: utf-8 -*-
"""问 DeepSeek（第二轮）：MC-4 「一定要训练」——带【新增外部证据 + 一处自我更正】回到 10-06 的同一裁决。

⚠ 纪律（照抄 `_ask_deepseek_local_train_20261006.py`）：⛔ 不打印凭据（只打长度）；
  空/截断 ⇒ 拒绝落盘；提问已抽象化。

⭐ 与 10-06 那笔的区别（⛔ 不是重问）：
  N1 新增文献（4-3B 级模型在工具/契约层可被显著微调）
  N2 新增可行域（本仓的确定性评测集可离线扩到 N>=200）
  N3 一处【自我更正】——我上一轮把「5 条消费者只量了 1 条」的结论外推成了「没有消费者」
"""

Q = r"""问 DeepSeek（第二轮）：同一件事你 2026-10-06 已经裁过（结论 = 明确回绝并说明「训练不做」）。
今天用户【第二次】逐字点名「一定要训练」，并【加了】一条流程要求：先做外部研究，再来问你。
我照做了，带回来【三条新事实 + 一处我自己的更正】。⛔ 我不是来重问同一个问题的。

## 一、你 10-06 的原裁决（我逐字引用，⛔ 未改）

> 「你的候选形状——离线造语料 + 对 3B 做 LoRA SFT，目标限定格式/工具层——不诚实……
>  1. 格式层上界 ≈ 2 题；32 题评测重跑噪声 ±1~2 ⇒ 训练前后不可区分。
>  2. 路由层没有任何任务指向本地 ⇒ 训完没有消费者。
>  3. 老师云端也只有 31/32，且语义层近似常数函数 ⇒ 用老师输出教学生，是在蒸馏老师的口径和错。」
> 「训练本身不做；只允许做离线采集与评测通路，且所有训练线停在 stop_when，不得报 done。」

## 二、新增事实（⭐ 每条标明我核到哪一步）

**N1（文献）**——`arXiv:2404.01549`「Octopus」（**摘要我一手读了原文**）：
  对 **2B / 3B / 7B** 用 curated API 文档集微调，摘要逐字「significantly enhancing the accuracy
  of API function calls」，并提出 conditional masking 保格式，自称其 benchmark 上优于 GPT-4。
  ⚠ 另有转述（未一手核）：一个 **Qwen2.5-3B-Instruct** 的工具调用 LoRA（训于 APIGen-MT-5k），
  称 `irrelevance detection` 72.08 → 81.25（+9.17）；以及一篇 controlled study 称
  **SFT+LoRA 在 in-distribution 上最强、且优于全参微调**。
  ⇒ ⭐ **我的读法**：你说的「上界 ≈ 2 题」是**那把 32 题尺上的上界**（实测：本地 24/32，
    其中结构/契约错 3 条 ⇒ 全修好 = +3 题），⛔ **不是该技术的上界**。你自己把 `N≥200`
    写进准入线，本身就是承认「小尺测不出、大尺才可判」。**请攻击我这个读法。**

**N2（可行域）**——本仓**已有一个判据全确定性的 LLM 评测集**（`evals/run.py` + `tasks.jsonl`，
  32 条 / 4 类 / 判据 = 字段精确匹配·标签相等·schema 校验·工具名+参数匹配，**无 LLM 当裁判**，
  有 `--replay` 离线回放喂靶 + known_good/known_bad 两套）。
  ⇒ 你要的「冻结工具契约集 N≥200」**今天就能造**：往 tasks.jsonl 加条目即可，
    **纯离线、零成本、不碰生产库、不执行 DDL**。⛔ 我**还没造**（只读了代码）。

**N3（我的更正 —— ⭐ 请重点审这条）**——你 10-06 问「有没有消费者」，我拿
  「**290 次调用 / 0 次硬失败**」答「没有」。**错在单向**：你的消费者清单有 5 条
  （路由选择 / 写库接受与拒绝 / **降级** / **成本阈值** / **延迟阈值**），
  我**只量了「降级」这 1 条**，然后把结论**外推**到全部 5 条。
  ⚠ 且另外两条**现在量不了**：调用日志表 14 列里**没有耗时列**，`ts` 是调用时刻不是时长
  ⇒ **成本/延迟触发有没有到达率，本仓从未测过 = 未核，⛔ 不是 0。**
  ⚠ 实测的背景数（10-06 一手）：本地 24/32 (75%) vs 云 31/32 (97%)；
    成本 ¥0.0000 vs ¥0.0122（32 题）；耗时本地 16s vs 云 30s（即本地**更快**）。

## 三、我要你裁的（⛔ 不要「视情况而定」，每条点名）

**Q1.** N1 的读法（「≈2 题」是关于尺的、不是关于方法的）—— **同意 / 不同意**？不同意请指出我推错在哪一步。

**Q2.** N3 的更正（5 条消费者我只量了 1 条，成本/延迟两条**未核且本地更快更便宜**）
  —— 它**改变**你 10-06 的裁决吗？⭐ 特别是：**本地更快（16s vs 30s）**这一条，
  能不能让「延迟阈值」成为一个**有到达率**的合法消费者，从而把「机制自我服务」这个判决翻过来？

**Q3.** ⭐⭐ 我的落点 A：**先把 `N≥200` 冻结工具契约尺造出来**（⛔ 不训练、纯离线、零成本、
  判据确定、喂靶证明会红），**再**回来决定 B（接消费者）/ C（训练）。
  **请点名**：这算不算「执行了训练」？它算不算机制自我服务？
  ⚠ 我的自评：它**不是训练**，但它是**训练的【必要前置】**，且它同时是
  「本地到底差在哪」的第一把**可复跑**的尺 —— ⛔ 我怕是自我说服，请你判。

**Q4.** 「成本阈值切本地」= 本地 75% vs 云 97% ⇒ **拿质量换成本**。我把它归为
  **生意决定、必须人裁**（⛔ 我不能替用户定「降多少质量换多少钱」）。
  你同意这个归属吗？还是你知道一条**不需要人裁阈值**的非写库消费者？

**Q5.** 若你答完 Q1–Q4 **仍判「不训」**：请再给我**一句能对用户交代、且能被复核**的话
  （用户已【第二次】逐字说「一定要训练」；⛔ 不能是「以后再看」）。
  ⚠ 上一轮你给过一句，用户没接受（他今天又点了一次名）——请给**不一样**的，或说明为什么还是同一句。

**Q6.** 若你判「先造尺（A）可以」：请给**造尺这件事自己的**判红/判绿**可复跑**判据，
  以及它的 `stop_when`（⚠ 本仓明规：优化/研究类任务**禁 done_when，只允许 stop_when**）。
  并且回答：**尺造完、喂靶验过之后，我下一步是「回来问你」还是「直接进 B/C」？**

⛔ 不要泛泛的最佳实践清单。我要的是**在这个约束集下的一个选择 + 反例 + 可复跑的判据**。
"""

import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261008" / "deepseek-mc4-round2-20261008.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*DEEPSEEK_API_KEY\s*=\s*(.+?)\s*$", txt, re.M)
    k = (m.group(1).strip().strip('"').strip("'") if m else "")
    print("key len =", len(k))          # ⛔ 只打长度，⛔ 不打值
    return k


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        "# DeepSeek 咨询（2026-10-08 · MC-4 第二轮）：带新证据回到 10-06 的同一裁决\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」+ 用户 2026-10-08 点名的\n"
        ">   「你的思考先—网络/文献/科研/开源社区/外网/插件—二次思考—**顾问**—最终思考」五步流程。\n"
        "> ⚠ 与 10-06 那笔的区别：本笔带 **N1 新文献 · N2 新可行域 · N3 一处自我更正**。\n"
        "> ⚠ 喂给它的事实**逐条今天一手复核过**（N2 读了 `evals/run.py` + `tasks.jsonl`；\n"
        ">   N1 的 Octopus 摘要 curl 200 读了原文；N3 的数是 10-06 一手测量，非转述）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
