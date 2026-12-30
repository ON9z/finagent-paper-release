# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十二轮）：MC-4 语料 —— **骨架字面量撞 203 怎么办** + **枚举 arg 算不算槽位**。

⛔ 触发（记忆规矩「问 DeepSeek 是动作触发」）：这**不是**「有疑问才问」，是我**自己定了一个实现形状**
   （怎么写 512 条训练实例）**且要写进代码**；上一轮裁过「实例级 held-out 够」，
   ⚠ 但我把骨架写出来**实测**发现 **12/21 条首行与 203 逐字相同** ⇒ 这是我**上一轮没提供的新事实**
   ⇒ 上一轮的裁决在这个事实上**可能不成立**（`heldout_template: unverified` 会不会变成**撒谎**）。
⛔ 只读 .env 的 key，只打印**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（第二十二轮）：MC-4 语料 —— **骨架字面量撞 203** + **枚举 arg 算不算槽位**。⛔ 别和稀泥。

═══ 0. 事实，**逐条标性质** ═══

【本轮当场实测，命令与输出都在手上，可复跑】
K1. 我把上一轮 H1 的形状**真写成了代码**（`evals/_gen_mc4_corpus_v1.py`），手写骨架 **21 条**。
    跑 `exact_skeleton_collision`（= 我用的代理：题面**首行**）⇒ ⛔ **12/21 条逐字等于 203 的骨架字面量**：
      · extract **5** 条（`抽取 证券代码、涨跌幅。` / `抽取 证券代码、换手率。` / `抽取 板块、涨跌幅。` /
        `抽取 代码、北向净买入(亿元)。` / `抽取 标的代码、机构净买入(万元)。`）
      · classify 4 条（**全部**：`把这条消息归类为「利好 / 利空 / 中性」之一：` 等）
      · format 3 条（`输出交易信号对象：symbol(字符串) direction(字符串) confidence(数字) reason(字符串)。` 等）
      · tool_call **0 条**（53/53 首行互异 ⇒ 我的措辞确实是新的）
    ⚠⚠ **这条事实与上一轮 H1 冲突**：我按 H1 建议要落 `{"heldout_instance": true, "heldout_template": "unverified"}`，
      可这 12 条**我是【知道的】—— 逐字相同**；写 `unverified` 就**不是「未核」，是【假称不知道】**。
K2. 203 题面的行结构（实测，⛔ 我原先猜「都两行」，**猜错了**）：
      `tool_call` **53/53 全是 1 行** · `extract` 50/50 两行 · `format` 50/50 两行 ·
      `classify` **两行 35 / 三行 15**（三行 = 带「规则：」那一类）。
    ⇒ extract/format/classify 的第二行是**载荷**（`"600519 今日收涨 10.00%。"`），
      第一行是**契约行**（字段名表 / 标签表 / schema 表）。tool_call 没有契约行，整行就是题面。
K3. 203 契约行的**多样性**（这就是「新骨架」还剩多少空间）：
      `extract` **47 个互异**契约行 / 50 行 · `format` **50 / 50** · `classify` ⚠ **只有 6 个** / 50 行 · `tool_call` 53 / 53。
K4. **唯变量是枚举 arg 的 203 题**（= 没有内容槽位可换）：实测只有
      `tc17/tc18/tc19` → `get_recent_news(category ∈ {policy, company, macro})`，**三个枚举值在 203 里已用尽**。
      （⚠ 另有 `get_latest_policies` 的 channel ∈ {report, announcement, investor} 同类，`tc32/33/34` 就是它。）
K5. `203_slots_shadow.jsonl` 我**已按上一轮 H1 生成了**，内容是**派生代理**：
      每条 = 该题 `criteria`（+`expect_values`）里出现的**实取值集合**（⛔ 不是人工标注的 slots）。
K6. 我造实例的槽位值池是**派生后过滤**的：候选值先与 K5 的实取值集合求差 ⇒ 内容类槽位
      （代码 / 关键词 / 数值 / 文本）**实测与 203 不相交**（生成器当场断言，不过就抛）。
K7. 已跑通：32 条探针（8/类）造出、`y_hard` 对 `evals/run.py` 的 `_score_*` **32/32 全绿**、
      `input_fp`/`full_fp` 与评测面（203 ∪ P3 = 263 题）**不相交** ✓。

【转述】上一轮 H1 的原话（我抄的）：「可执行检查只有两类：`exact_skeleton_collision`（能查，但只能查精确碰撞）、
  `slot_value_disjoint`（前提是 shadow 存在且可信）」；且「不能写 `skeleton_disjoint: true`」。
  ⚠ 你 H1 举的示例实例是 `{"tool": "get_recent_news", "channel": "report"}` —— **那个值在 203 里已经被用过**。

═══ 1. 请你只答这两问 ═══

J1. **K1 那 12 条逐字相同的骨架，我该怎么办？** 我看到的只有三条路，请**点名**哪条对（⛔ 不许「都可以」）：
    (a) **重写成新骨架**：extract 换**新的字段对**、format 换**新 schema**、classify 换**新标签集**
        （K3 实测 classify 只有 6 个契约行 ⇒ 空间大）、tool_call 已经是新的 ⇒ 让**字面碰撞归零**，
        于是 `heldout_template: "unverified"` 重新变成**诚实的**。
    (b) **照用** 203 的契约行，新载荷 ⇒ 落盘必须把 `heldout_template` 记成
        **`"reused_known"`**（⛔ 不是 `unverified`），并逐条记「这条复用了哪个 203 契约行」。
    (c) 别的形状（请给）。
    ⚠ 我要你顺带裁一件更重的事：**(b) 会不会把 MC-4 的判决弄脏？** 评测面 C0=202 与训练面**同契约行**时，
      「涨分」到底是「学会了映射」还是「见过同一行」？⭐ 请给**可执行**的说法：
      「模板复用」在**什么条件下**不污染能力门（P3 那 60 题是**另一套模板**，这点我知道，但 C0 那 202 题不是）。

J2. **`slot_value_disjoint` 的域**：**枚举 arg（`channel`/`category`）算不算「槽位值」？**
    ⚠ 两个事实把它逼到必须裁：① K4 —— 这些工具的枚举值**203 已经用尽**，
      若算 ⇒ **任何以枚举为唯一变量的骨架都造不出「新实例」**；
      ② 你 H1 自己举的示例 `channel: "report"` 就是 203 用过的值 ⇒ **你的示例自己过不了这条检查**。
    请裁：枚举 arg（A）**出域**（域 = 载荷槽位；被排除的键**逐条打印**并在 manifest 写明这是**我的口径**）
            ，还是（B）**在域内**（那我就**必须删掉** K4 那类骨架 ⇒ 请说明删掉会不会伤 §6.7「工具辨析」的配比）？
    ⚠ 若选 (A)，请给我一句**机械可判**的形式（⛔ 不要「凭感觉算不算枚举」）：
      我打算写的是「该 arg 的允许值集由**工具 registry 的 schema**给出且封闭 ⇒ 出域」——这个判据**会不会恒真**？
"""


def _key() -> str:
    env = pathlib.Path(__file__).resolve().parent.parent / ".env"
    for ln in env.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if ln.startswith("DEEPSEEK_API_KEY"):
            k = ln.split("=", 1)[1].strip().strip('"').strip("'")
            print("key len =", len(k))          # ⛔ 只打长度
            return k
    return ""


def main() -> int:
    key = _key()
    if not key:
        print("no key")
        return 2
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "temperature": 0}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    ch = body["choices"][0]["message"]
    c = ch.get("content") or ""
    fin = body["choices"][0].get("finish_reason")
    print("content=%d finish=%s" % (len(c), fin))
    if len(c) < 300 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008"
           / "deepseek-mc4-round22-skeleton-collision-20261008.md")
    out.write_text(
        "# DeepSeek 顾问 · 第二十二轮（骨架字面量碰撞 + 枚举 arg 是否入域）（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc4_round22_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 触发：上一轮 H1 裁决**落地后实测出与它冲突的新事实**（骨架 12/21 逐字撞 203，K1）。\n"
        "> ⚠ 事实逐条标性质（本轮当场实测 / 转述），⛔ 不混。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
