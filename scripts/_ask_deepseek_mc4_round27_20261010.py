# -*- coding: utf-8 -*-
"""问 DeepSeek（第 27 轮）：第 26 轮之后【我量了一遍】—— 两条结论被推翻，请重裁今夜形状。

⚠ 触发：第 26 轮 Q1 的答案建在一条**我当时没量的前提**上；我量完发现它对 3/4 类**不成立**。
       且 Q3 的 B 臂（回放）依赖一份**本机没有的通用指令数据**。两件事都要重裁。
⚠ 纪律：⛔ 不打印凭据（只打长度）；空/截断 ⇒ 拒绝落盘。本问**不改任何东西**。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261010" / "deepseek-mc4-round27-reshape-20261010.md"

Q = """⭐ 接着上一轮（MC-4 评分标准/训练/蒸馏）。你说过「如果 Q1 那条路不成立，就把它毙掉」。我照做，并把该量的量了。现在**你上一轮的答案有两处被我实测推翻**。请重裁，⛔ 别护着上一轮。

【A. 我按你 Q4 的建议做了模板隔离，实测结果】
- 工具：`scripts/mc4_template_overlap.py`（签名=空白归一/小写/URL→<ID>/引号串→<S>/数字→<N>，含 100% 自证）。
- 又新增 `scripts/mc4_template_split.py`：先按签名拆，发现 **7 个 skeleton 跨份泄漏**
  ⇒ 改用 **并查集把(skeleton_id, 签名)连成原子单元**再拆 ⇒ **两级泄漏都=0**（这是实测，不是设计意图）。
- 三分（512 题 / 按类型分层 / seed=20261010）：
  `train_fit 330 行 / 80 单元` · `mine 91 行 / 42 单元` · `local_test 91 行 / 37 单元`。
  ⚠ 按 **单元**（不是行）算比例 ≈ 80/42/37 ⇒ 不是 70/15/15，因为 tool_call 是「少 skeleton、多实例」。

【B. ⭐⭐ 我量了「scorer 对每个类型到底接受多少种解」——读 `evals/run.py:80-183` 源码，不是推断】
| 类型 | scorer 接受集 | 语料/尺子的 criteria 键 | ⇒ `score==1 且 canonical≠good_of` 能发生吗 |
|---|---|---|---|
| tool_call | 多工具(`crit.tools`)·多参数组(`args_any`)·**且不拒多余 args**(只查 `forbid_args`) | 语料208全plain；尺子 45plain/5no_tool/2tools/1args_any | ✅ 能 |
| extract | `allow_extra` **默认 False** ⇒ 严格最小集 | 两文件 **0 个** `allow_extra` | ❌ **单解** |
| classify | `_norm(label)==_norm(crit.expect)` ⇒ 唯一标签 | 160 / 50 | ❌ **单解** |
| format | ⚠ **只校"键在+类型对"，完全不校值** | 48 / 50 | ✅ 结构上能 —— 但那是**"教错值"** |

⭐⭐ **这就是我推翻你 Q1 的地方**：你 Q1 的核心处方 =「改采纳规则，让 `score==1` 但 `canonical≠good_of` 的答案进目标」。
但按上表：`classify`/`extract` 是**单解** ⇒ 这条路**结构性不存在**；
`format` 的"多解"是因为 **scorer 不校值** ⇒ 采纳一个"结构对、值错"的老师答案 = **主动教错**；
只有 `tool_call` 有真·多解，**而它恰恰被现规则 `RULE_TARGET_TYPES` 钉死为目标恒 `good_of`**。
⇒ 净结论：**你 Q1 那条"改采纳规则"的路，只在 1/4 类上有活通道，而那一条被封着**；另三类要么不可能、要么有害。
⇒ 那么「把 300 次调用花在【模型答错的题】上让老师作答」这条路，**对 3/4 类也死了**（因为那些类是单解，老师答对也只是复述唯一解，答不出新内容）。

【C. 本机约束（决定 Q3 的 B 臂能不能做）】
- ⛔ **本机没有任何通用指令数据集**（`evals/replays/` 是【行情回放】的 known_good/known_bad，不是指令数据）。
- ⛔ **HuggingFace 连不上（超时）**；✅ `raw.githubusercontent.com` 可达（HTTP 200）。
- 即：要"通用指令回放"，只能走 github raw 拉一份公开集，或另想办法。

【D. 正在跑（GPU 串行，一夜）】多 seed 补测：4 个新 seed × (训练→尺子评测)，约 2 小时。GPU 单卡 8G，**任何第二件事必须排在它后面**。

════ 请逐条裁（⛔ 别顺着我；若我上面 B 表读错，直接说） ════

【Q1】⭐ 用户原话是「160 老师不够我加到 300+」。按 B，对**已有题**再打老师**三类是零收益、一类被封**。
      ⇒ ⭐ 我提议把 300+ 次调用**改成"让老师按指定新骨架【生成新实例(含 criteria)】"**（不是给旧题作答），
      再用 §A 的模板工具**验证不与尺子/既有语料撞模板**，进 `train_fit`。
      **这个转向对吗？** 若对：请给**可执行形状**（每条新实例要哪些字段？criteria 谁来算/怎么校？生成多少条？）
      以及 ⚠ **风险**（我担心的是：① 生成的新模板若与尺子同风格 = 变相泄漏 ② 老师自造的 criteria 可能与 `_score_*` 期望不一致 ⇒ 造出"永远是错题"）。
      若不对：**300 次调用到底有没有正当用途？** 若没有，请直接说"不要花"（我不怕听到"不做"）。
【Q2】⭐⭐ 若无本地通用指令数据、HF 不可达：**§8.2 的 B 臂（回放）还能做吗？** 三选一并给判据：
      (a) 用 github raw 拉一份**许可宽松**的公开指令集（请给**具体的 repo/文件路径** + 许可 + 为什么它适合当"通用能力 holdout"）；
      (b) **换掉 B 臂**：把"回放"改成"**减 epoch**"（loss 已 0.0005=背下；epochs 2 vs 3 直接测**过拟合/记忆**这一支）；
      (c) **不要 B 臂**，只做 `C0 vs A(重配比)` 两臂。
      ⚠ 注意：文献（arXiv:2308.08747）支撑的是"通用指令微调缓解后续遗忘" ⇒ 换 epoch 测的是**过拟合**，**不是同一个根因**。这个替换**成立吗**？
【Q3】⭐ 今夜 GPU 串行、时间有限。**排序**：多seed补测(在跑) → §8.2 三/两臂 → 蒸馏(生成式语料v2)。
      这个顺序对吗？**如果这一夜只能多做到一件**，选哪件？（给判据，⛔ 别说"都做"）
【Q4】⚠ **什么观察会证明"按你 Q1/Q2 裁的"是错的**？给**可观测信号**，⛔ 别说"出问题就回滚"。

════ 共同约束 ════
· ⛔ 不接受「要天天盯」·⛔ 不接受「靠人自觉」·⛔ 不许静默降级 ·⛔ 不许造数。
· 可引用反制：「存在≠有意：代码库是沉积层」·「隐患被一个默认值挡着：它看起来像不存在」·
  「判据的粒度不得粗于事实的粒度」·「优化类任务没有『完成』，只有『停止』」·「可见的阈值会被优化掉」·
  「在变化前后读数相同的证据，判不了这次变化」·「代理量当锚点会双向错」·「半个修复比没有修复更误导」。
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
        "# DeepSeek 咨询（2026-10-10 · 第 27 轮）：量完之后重裁今夜形状\n\n"
        "> ⚠ 触发：第 26 轮 Q1 的处方建在一条我当时没量的前提上；量完后对 3/4 类不成立。\n"
        "> ⚠ 结论**未落地** —— 本页只是提问与答复，动作另记。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
