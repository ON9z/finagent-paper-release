# -*- coding: utf-8 -*-
"""问 DeepSeek（第十三轮）：**用户裁了「剔 11 留 5」—— 我当场算出它有一个机械后果，
而它有三种互不相同的落地方式；另请你攻击我的「训练增益 vs 再量化损失」分离设计。**

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十三轮）：**用户裁了「剔 11 留 5」，我当场算出它的机械后果，
而它有三种互不相同的落地方式；另请你攻击我的「训练增益 vs 再量化损失」分离设计。**

═══ 0. 用户裁决（逐字，2026-10-08，⚠ 这是【人】说的，不是你我说）═══
「MC-4 的目标域剔掉尺子自造的渲染类（出口从句回声 6 条 + * 标记抄写 5 条），
  只保留 5 条真契约缺口；并把「训练增益 vs 再量化损失」的分离办法先定下来。
  训练、蒸馏、等等提高模型，进而来提高 AI agent（FinAgent）一定要做的！」
⇒ 我**接受这个方向**（11 条的归因是你我第十二轮共同确认的，见下）。⚠ 但我不能照字面直接改数。

═══ 1. 那条归因（你第十二轮答的，已落盘，我不重开）═══
契约面 17 条里，**11 条的失败直接由【评测独有】的题面渲染件产生**：
  A 出口从句回声 6 条（tc02 tc03 tc09 tc26 tc28 tc49）—— 逐字吐 `{"tool": null}`；
  B `*` 标记抄写 5 条（tc01 tc06 tc14 tc19 tc52）—— 把 `tools_hint()` 渲染的 `symbol*` 抄进 JSON 键名。
生产走原生 tool-calling（`payload["tools"]`），**看不到这两件**。
扣掉被污染题 tc32 后：**S0 = 16 条**（契约面 16 = 6+5+5 真契约缺口 fm05/fm19/tc15/tc34/tc41 …）。
⭐ 你第十二轮逐字答的：**A、B 两件渲染件不算「模型能力不足」**（⛔ 你没有附和我的倾向，是独立同判）。

═══ 2. ⭐⭐ 我当场算出的机械后果（⛔ 复算，不是转述；脚本 `logs/tmp/_mc4/_gate_recompute.py` 可复跑）═══
现行判据行（例外单 §2 逐字）：`net >= 16` 且 单侧 exact McNemar `p < 0.05`；`net = b - c`。
`|S0| = 16` 上你们的机械化结论是 `net >= 16` ⟺ `b = 16 且 c = 0`（= 100% 全修好）。
把 11 条剔出去 ⇒ `|S0| = 5` ⇒ `b <= 5` ⇒ `net = b - c <= 5`：

     |S0|    最小 b( c=0 )   单侧 p      判据的实质
       5        5            0.0312      需修好 100%（5/5）
       6        5            0.0312      需修好  83%
      16        5            0.0312      需修好  31%
      60        5            0.0312      需修好   8%
     200        5            0.0312      需修好   2%

⇒ ⛔ `net >= 16` 在 `|S0| = 5` 上**结构不可达**（不是变难，是恒假）。
⇒ ⚠ 而你的第九轮 Q1 定的门 `net >= 16` **挪到任何 n 上，最小 b 都是 5**（= 同一道门，换了个分母）。
⇒ ⭐ 参照本仓自己用过的 N 门槛：你 10-06 冻结的「净提升 >= 16/200（N = 200）」；
   蒸馏件重开闸（`docs/decision-llm-distillation-20260919.md`）「冻结语义可判别集 N >= 60」。
   **剔 11 后 S0 = 5 —— 低于上述每一个 N 门槛。**

═══ 3. ⭐⭐ 另一个当场发现（我第十二轮那 4 臂对照里已有，但我上轮没把它读出来）═══
同一个探针的 arm3（两件渲染都摘掉）：

    A 组 6 条：arm0 0/6 → arm1 2/6 → arm2 4/6 → arm3 **6/6**
    B 组 5 条：arm0 0/5 → arm1 4/5 → arm2 3/5 → arm3 **4/5**
    ⇒ 11 条合计 **0/11 → 10/11**；对照 5 条四臂逐条不变。

⇒ ⭐ **只要修掉尺子自己的那两件渲染，本地模型【不训就能过 10/11】。**
⇒ ⚠ 于是「剔 11 留 5」有**两个性质完全不同的落地**，而它们都会被叫做「剔 11」：
   (i) **剔 = 改解释**：11 条从此不计入「真契约缺口」的**公告口径**，但判据仍跑在**全域** C0 = 202。
       ⇒ 判据行**一个字不用改**（`net >= 16` 在 `b <= 39` 上可达），只是**不再把它读成「S0 上的 16/16」**。
   (ii) **剔 = 改尺**：真的去修 `evals/run.py` 的渲染 ⇒ `harness_sha256` 变 ⇒ **基线 164/203 的同一性没了**，
        要重出基线、重预注册；而且你第五轮刚把 v1 定为现行主判、v2 归档。
        ⚠ 这会是**第三次**动这个 harness（前两次见 `evals/run.py:201-204` 与 `:256-263` 的注释自陈）。
   (iii) **剔 = 改判据**：把门重锚到 `|S0'| = 5`（`net >= 5`）⇒ ⛔ 上面第 2 节证明它仍要求 100%，
        而 n=5 让 p 门只剩一档余量（b=4 就 p=0.0625 > 0.05）⇒ **统计上无功效**。
⇒ ⚠ 三种落地**动作不同、后果不同、判据不同**，而我**不知道用户要哪一种**。这就是我要问的 Q1。

═══ 4. 我的「训练增益 vs 再量化损失」分离设计（请你**攻击它**，⛔ 不要附和）═══
背景：基线 164/203 是 **ollama 自带的 `qwen2.5-3b-instruct` Q4_K_M gguf**。
训练产物是 BF16 + LoRA。要进评测路径（`evals/run.py` 走 `LLMClient(provider="ollama")`），
必须 merge → GGUF → 量化回 Q4_K_M。
⇒ ⚠ 朴素做法 `S(训练后q4) - S(基线q4)` 里**混了三样**：训练、merge/convert 工具链、量化器本身。
⚠ 而且**量化器不是同一个**（ollama 的 Q4_K_M vs 我自己 llama-quantize 的 Q4_K_M，配方不同）。

我的方案（**请你逐条攻击**）：

  ⭐(A) **别拿 ollama 的 gguf 当基线，用【自己那条管线】重建基线**。
       做法：拉 base 的 **f16 safetensors**（hf-mirror）→ `convert_hf_to_gguf.py` → f16 gguf →
       `llama-quantize` → Q4_K_M ⇒ 记 `B_self_q4`。训练后同样走**同一条**管线 ⇒ `T_self_q4`。
       ⇒ 两个臂**共用同一个量化器、同一个转换器**。ollama 那个 164 降级为**交叉核对**，
       不是基线（若两者显著不同 ⇒ 那正是被消掉的量化器混淆）。

  ⭐(B) **空适配器同一性检验**（我把它当【管线的自证】）：
       `merge(base, 零初始化 LoRA)` 的 f16 权重 **应逐位等于 base**（B 初始化为 0 ⇒ W + BA = W）。
       ⇒ 若成立，就**证明** merge+convert 这条链对一个 no-op 是无损的；
         若不成立，差额**就是**工具链引入的噪声 —— 它正是那个混淆项，而被我**量出来了**。

  (C) **f16 双臂**：同时服务 `B_f16` / `T_f16`（ollama 能直接吃 f16 gguf）⇒
       `Δ训练@f16 = S(T_f16) - S(B_f16)`（**与量化无关**的训练增益）
       `Δ量化负担_T = S(T_f16) - S(T_q4)`、`Δ量化负担_B = S(B_f16) - S(B_q4)`
       ⇒ ⭐ `Δ量化负担_T - Δ量化负担_B` = **「训练有没有改变模型对量化的敏感度」**（交互项，非恒真）。

  (D) **配对 McNemar 链**（⛔ 不是全域一个检验）：
       训练增益：McNemar(T, B) 或 McNemar(T, Q)；管线：McNemar(Q, B)。
  (E) **重复性地板 R = 3 + 逐题多数票**：实测这把尺子 `temperature = 0` 仍非确定
       （16 题 × 6 轮：稳定失败 13 / 稳定通过 2 / 抖动 1；且 tc41 在两次**逐字原样**复跑里翻过）。

  ⚠⚠ **我自己已经看出一个坑，先自曝**：3 臂版 `S(T)-S(B) = [S(T)-S(Q)] + [S(Q)-S(B)]` 是
       **恒等式**（代数上必然成立）⇒ 它对「分离是否做对」**不提供任何信息**（准则 6：判据会不会恒真）。
       ⇒ 真正的信息量在 **(B) 的同一性检验** 与 **(C) 的 f16 交互项**上，⛔ 不在那条加法恒等式上。
       ⇒ 请你判：我这个自曝对不对？以及还有没有别的**恒真**藏在里面？

═══ 5. 环境约束（决定方案可行性，⛔ 不要给我做不到的方案）═══
  · 本机：RTX 4060 Laptop 8 GB；`train-qlora` venv（`--system-site-packages`）本地包恰好 8 个：
    `accelerate bitsandbytes datasets dill huggingface_hub multiprocess peft xxhash`
    ⇒ `torch/transformers/safetensors` 走系统；⛔ **`gguf` 与 llama.cpp 目录都不存在**（要新装）。
  · 网络实测：`huggingface.co` **000（墙）** · `hf-mirror.com` **200** · `modelscope` **302** ·
    `pypi.org` **200** · `arxiv.org` **200**。⇒ 拉模型必须走 hf-mirror。
  · ollama 0.34.2，已装 3 个 Q4_K_M gguf（`qwen2.5-3b-instruct` 等），`capabilities:["tools","completion"]`。
  · 一次 203 题评测 ≈ 63 秒（0.31 s/题）。⇒ R=3 × 4 臂 ≈ 13 分钟，**成本可忽略**。

═══ 6. 请你裁（⛔ 每问选一个，不要「视情况」）═══
Q1. 「剔 11 留 5」落成哪一种？(i) 只改**公告口径**、判据仍锚 C0=202（我的倾向）
    / (ii) 真去**改尺**（重置基线、第三次动 harness）/ (iii) **改判据**到 |S0'|=5
    / (iv) 别的。⛔ 请给**理由**，并明说：若选 (i)，`net >= 16` 的**域**该写成什么（C0？C？）。
Q2. ⭐ 既然**不训就能过 10/11**，**契约面还是不是训练的目标域**？
    ⇒ (a) 仍是（理由：那 5 条真缺口 + 训练让 11 条对**任意**渲染都稳）
    ⇒ (b) 不是 ⇒ 目标域应改为**语义面 22 条**（3B 真缺能力的在那里）
    ⇒ (c) 两面都要 ⇒ 那判据的域与门怎么定。
Q3. 我的分离设计里，哪几条**必须做**、哪几条**可以砍**？
    ⛔ 特别判：(A) 自建量化器重建基线 —— 值得吗？还是直接用 ollama 两个 gguf 就够？
    ⛔ (B) 空适配器同一性检验 —— 你会怎么做？逐位比对权重，还是只比对评测分？
Q4. ⭐ **恒真自曝**：我上面那条「加法恒等式不提供信息」的判断对不对？还有没有别的恒真？
Q5. 如果只能做**一件事**来让「训练增益」这个数**可信**，是哪一件？

⛔ 别写「视情况」。⛔ 不知道的写「不知道」并说差什么。⛔ 也请**独立**判断，不要附和我的倾向。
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
           / "deepseek-mc4-round13-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十三轮（「剔 11 留 5」的机械后果 + 分离设计受审）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round13_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 为什么要问：用户裁决「剔 11 留 5」，而我当场算出 `|S0| = 5` 使现行判据 `net >= 16`\n"
        "> **结构不可达**（复算脚本 `logs/tmp/_mc4/_gate_recompute.py`）；\n"
        "> 且同一探针显示**修掉尺子渲染后 11 条里 10 条不训自动通过** ⇒「剔 11」有三种落地。\n"
        "> 一手证据：`docs/audit-20261008/contract17-mechanism-probe-20261008.md` ·\n"
        "> `logs/tmp/_probe_attribution_2x2.out.txt`。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
