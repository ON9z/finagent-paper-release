# -*- coding: utf-8 -*-
"""问 DeepSeek（第十八轮）：把 `p3_fewshot_v1` 的**冻结值**算到最优。

背景：用户 2026-10-08「p3_fewshot_v1.json 补写的冻结值**最优**后再给我复制」。
⇒ 这不是「照抄上一轮的补写」，而是要**把最优算出来**。按动作触发的规矩先问。

⚠ 本轮我先把「我喂出去的事实」逐条标了性质（本轮当场实测 / 转述），⛔ 不混。

⛔ 只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第十八轮）：把 **`p3_fewshot_v1` 的冻结值**算到【最优】—— 判我下列候选，⛔ 别和稀泥。

═══ 0. 我喂给你的事实，**逐条标了性质**（⛔ 实测与转述不许混）═══

【本轮当场实测】(命令与输出都在我手上，可复跑)
F1. 本机 = ollama 0.34.2 · `qwen2.5-3b-instruct:latest`(2.1GB, q4) · RTX 4060 Laptop 8GB。
F2. ⭐ **`temperature=0` 在本机【确定】还是【非确定】** —— 我直接量了：
    6 条**短**提示（每条 <60 token，⛔ **无 few-shot 前缀**）× **5 次**复跑 × 两种写法
    （`seed=0` 与 **不传 seed**）⇒ **两组各 0/6 条题翻过，逐字相同**。
    ⚠⚠ **局限（我不外推）**：真正的 P3 基线 prompt 是 **~10 条 shot + schema**，远长于这次探针
    ⇒ 「长前缀下是否仍确定」**本探针未覆盖**。
F3. 我单独量过：`num_predict=48` 下这批短题**没有一条**因长度截断。

【转述】(来自设计件/顾问，⛔ 我本轮未复现)
F4. 设计件 `docs/mc4-criterion-reanchor-and-separation-design-20261008.md` §3.6 逐字：
    「顾问第十三轮 Q3-E 逐字：R=3 不够，『tc41 在逐字原样复跑里翻过，R=3 的多数票对接近 0.5 的题没有稳定力』。
     ⇒ 每臂 **R = 5 次**，**逐题多数票**。」
    ⚠ 依据是一句**关于复跑会翻**的说法，而 F2 在本机**没有复现**（仅在短前缀范围）。
F5. 设计件 `:320` 逐字：「`193` 与 MANIFEST 的 `192` 差 1：`temperature=0` **非确定**（本文件 §3.6 的 R=5 地板已实测）」
    —— ⚠ 这是**转述**，且它引的 §3.6 里我**找不到那次的原始输出**。
F6. 上一轮顾问（第十六轮）给的补写 JSON 逐字：
    `shots_per_type: 5` · `do_sample:false, temperature:0, top_p:1, seed:0, max_new_tokens:256, **repeats:1**`
    · `shot_source: frozen_shot_bank`（若暂用 203，冻结 ID 且**这些 ID 不得进训练**）
    · 「学生如果也进 P3，**必须用同一 prompt**」。
F7. 门⑤ 的对照量 = 在 **N≥60 的 P3 集**上、相对**冻结 few-shot 基线**的 **`net >= 6`**；
    它的用途逐字是「判『**是能力涨还是只涨分数**』的唯一门」。
F8. 本地基线在 **203 那把尺**上 = `164/203`（tool_call 34/53 · extract 43/50 · classify 39/50 · format 48/50）；
    老师 deepseek-flash = `193/202`。⚠ 这两个都是**别人尺上的数**，与 P3 不同宇宙。

═══ 1. 我自己看到的**不对称风险**（请判对不对；⚠ 方向很重要）═══
偏的方向 = 「**让门更容易过**」（= 更容易宣布『训练涨了能力』），因为对照（基线）偏弱时 `net>=6` 就更容易达到。

C1. **`repeats:1`（F6）与 `R=5 逐题多数票`（F4）直接冲突。**
    若**臂**做 5 次多数票（多数票会**降噪**）、而**基线**只跑 1 次 ⇒ 基线**系统性偏弱** ⇒ 门偏松。
    ⭐ 我的候选：**基线也必须 `repeats=5` + 逐题多数票**（⛔ 不能只动一边）
    ➜ 但如果 F2 在长前缀下也成立（temp=0 确定），R=5 对双方都是**空操作** ⇒ 那时**关键是对称性**，取 1 或 5 都行。
    ⚠ 请你判：**该怎么冻**？并请在「temp=0 确定」与「temp=0 不确定」**两个世界**下分别说对错。

C2. **`max_new_tokens:256`（F6）我未验截断。**
    若基线答案被截断 ⇒ 基线偏弱 ⇒ **同方向偏**（门松）。
    ⭐ 我的候选：`512` + 一条**硬断言**「**`finish_reason=='length'` 的条数必须 = 0**，否则抬高重跑」。
    ⚠ 请判最优值与验法。⚠ 并注意：这条断言若写成「**平均长度 < 上限**」就**恒真**，请给**会变红**的形状。

C3. **`shots_per_type:5` 也是补写**（第十六轮原话：「你贴的原文没有给 shot 数…因此任何具体值都是补写」）。
    ⭐「最优」我倾向**不是拍一个数**，而是：在一个**与 P3 不相交**的集上**扫** shot 数 ⇒ 取最优 ⇒ **冻结** ⇒ 再在 P3 上**只跑一次**。
    ⚠ 但候选扫描集如果是 **203**，而 shots 又取自 203，则「在 203 上扫 shot 数」**有循环成分**（shots 本身在评测集里）。
    ⚠ 请裁：扫哪个集（203 / 专门 dev 集 / 别的）· 扫哪些值 · **值不值得**（还是拍 5 更诚实——因为扫过的数无法再称「冻结前的补写」）。

C4. **请你穷举其余会让对照不对称的自由度**（每个都要给**机械判据**，即「什么输入下它会变红」）。
    我已想到但没定的：shot 的**顺序** · **标签均衡**（每类几条）· shot 是否**随机抽**（若是，抽的种子要不要冻）·
    prompt 里 schema 的**呈现形式**（F6 自己说「原文你没贴，我不知道」⇒ 是补写）· **截断/超长输入怎么处理** ·
    学生臂与基线**是否逐字同 prompt 同解码** · **打分器**是否同一个 `good_of` · 基线与臂是否**同一批机器/同一 batch 设置**
    （⚠ 本机 batch 变化是否会让贪心解码漂移，见 F5 的存疑）· 还有哪些我没想到的？

═══ 2. 我要的产出 ═══
Q1. C1 判：`repeats` / 聚合方式**怎么冻**（两个世界分别说）。
Q2. C2 判：`max_new_tokens` **最优值** + **会变红的**验法。
Q3. C3 判：shot 数的「最优」= **拍值**还是**扫后冻**？扫哪个集？值不值得？
Q4. C4：**穷举**其余不对称自由度 + **每条的机械判据**（会变红的那种）。⛔ 不要给「注意一下」这种不可执行的建议。
Q5. ⭐ 最后给我一份**可复跑的最终 JSON 字段表**：字段名 + **值** + 每个值**一句话理由** + 每个值配一条**变红条件**。
    ⛔ 别和稀泥：**若你认为我上面某个候选是错的，直接说错在哪。**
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
           / "deepseek-mc4-round18-fewshot-freeze-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第十八轮（把 p3_fewshot_v1 的冻结值算到最优）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round18_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：用户 2026-10-08「p3_fewshot_v1.json 补写的冻结值**最优**后再给我复制」。\n"
        "> ⚠ 本轮喂出去的事实**逐条标了性质**（本轮当场实测 / 转述），⛔ 不混。\n"
        "> ⚠ 关键新事实：我**当场量了**本机 `temperature=0` 的确定性（短前缀 0/6 翻），\n"
        "> 而设计件赖以立 `R=5` 的那句「会翻」是**转述**，我本轮**没复现**。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
