# -*- coding: utf-8 -*-
"""问 DeepSeek（MC-1 落地形状 · 同一件事的后续）：你 10-08 已裁 MC-1「该做」并给了架构。
现在我把【落点源码】读完，发现你的枚举与既有守卫有三处冲突。请你裁形状。

⛔ 本脚本只读 .env 的 key，只打印它的**长度**，⛔ 永不打印值。
"""
from __future__ import annotations

import json
import pathlib
import urllib.request

Q = r"""问 DeepSeek（MC-1 落地形状 · 同一件事的后续）。你 10-08 裁过 MC-1：
「登记表加机读枚举 `direction_class`；消费者是回测编排器，读 `reversed_significant` 自动生成带
`parent_id` 的反向预注册候选，组合/风险层只消费已过验证的反向标签。」
我照你说的去读落点源码，读完发现**三处冲突**，⛔ 都不是我想偷懒，是源码里的既有守卫与你的枚举打架。
请你裁形状（⛔ 请各选一个，不要视情况）。

═══ 我读到的落点（全部一手，行号在括号里）═══
· 用户冻结面①逐字 = 「`factor_library.FACTORS[*]` 加 `direction_class` 枚举 + 一个非测试消费者（回测编排器）」。
· `FACTORS[name]`（factor_library.py:818 起）每条是**纯定义**：
  {description, available_since, params, compute, unit, inputs} —— ⛔ 没有任何经验判决字段。
· `FACTOR_DIRECTION`（:1364，48 条 high/low）是**a-priori** 方向登记，⛔ 不是经验判决。
  本仓自己的规矩 `docs/factor-direction-flip-probe-20261008.md` §4 逐字：「⛔ **方向是 a-priori 的** …
  见测试结果再翻 = post-hoc」。
· `factor_registry.py` 已有**六状态**（live/observing/wired/dead/untested/filter）+ `VERDICT_TO_STATE`
  （PASS/NARROW/FAIL → observing/observing/dead, :411）+ `record_verdict()`（:429）。
  ⚠ 但 `record_verdict` 在 `src/` 里**零非测试调用者**（只有自身 CLI + tests/test_factor_registry_verdict.py）。
· `factor_researcher.run()`（:606）= **回测编排器**：propose → 筛 → 回测 → `INSERT INTO factor_hypotheses`。
  ⚠ 它**从不**调 `record_verdict`，也**从不**把方向写进任何登记表。
· `factor_backtester._verdict`（:1116）的 11 道闸**全是单边**：
  闸① 逐字 = `te_ex > 0 and abs(te_t) >= 2`（:1139）。
  ⇒ ⭐ **一个显著为负的因子，今天在判决层【与「无 alpha」不可区分】** —— 它只会被报成普通 FAIL，
     而**方向根本没有被产出**。
· `preregistry._REQUIRED`（:54）= (dimension, construct, factor, windows, direction,
  construct_semantics, construct_impl_check, tier, construct_data_check) —— ⛔ **没有 `parent_id`**；
  且它是 **append-only + 链式哈希**（`docs/v3-preregistry.jsonl` + `.chainhash`）。
· 已有的同型守卫（⛔ 这条最关键）：`factor_researcher._row_bc_class`（:866）把行分成
  **measured / zero_object / math_impossible / legacy_unlabeled**，docstring 逐字：
  「⚠ 这是「零对象 vs 测了没翻」不混淆的**唯一**关口 …… **绝不能**因「没有 zero 标记」就倒推成「已测」
   —— 那正是本模块要防的**假阳性（把未测量报成已测量）**」。

═══ 三处冲突（⛔ 全部有源码出处）═══
C1. **你的枚举没有「未测」这一态。**
    你的 5 值 = {as_registered, reversed_significant, near_zero, narrow_true, dead}。
    ⚠ 一个**从未回测过**的因子（本仓大量存在）该落哪个？落 `near_zero` 吗？
    ⇒ 那正是 `_row_bc_class` 逐字要防的「**把未测量报成已测量**」。
    ⚠ 实测：`factor_registry.seed()` 的规则是「有 DEAD_EVIDENCE 落 dead，无证据的留 **untested**」
    ⇒ **本仓自己的枚举里有 `untested`**，而你的没有。
C2. **`dead` 与 `reversed_significant` 会同时成立，而枚举是单值。**
    实测 `DEAD_EVIDENCE["bm_ttm"]` 逐字：「竞赛池: FAIL×3, 逐 horizon **净 t 全为负**(h5 −2.219 …)
    ⇒ **反向**」⇒ 它**既是 dead（value 已证伪）又是反向**。
    ⇒ 单值枚举存不下「两个都真」。该取哪个？还是它本来就该是**集合/位图**？
C3. **形状：手写字面量 vs 派生。**
    你的架构说「登记表加机读枚举」+ 用户冻结面说落在 `FACTORS[*]`。
    ⚠ 但 `direction_class` 是**测量结果**，⛔ 不是设计决定（对比 `FACTOR_DIRECTION` 是 a-priori = 设计决定，
       手写正当）。本仓自己的两条教训：①「**人手维护的数必然腐烂**⇒写命令别写数字」
       ②「一个「刚做完」的测量是**时点量**不是**状态量**……把时点量写成状态 ⇒ 它一分钟内就变假」。
    ⇒ 手写 48 条的 `direction_class` 字面量 = 把**会变的测量**固化进**定义文件**。

═══ 请你裁（各选一个）═══
Q1. 枚举要不要加 `untested`（或别的名字）当第 6 值？(a) 加；(b) 不加，用别的办法表达未测（请点名）；(c) 别的。
Q2. `dead` 与 `reversed_significant` 同时成立时：(a) 单值 + 明写优先级（请点名谁优先）；
    (b) 改成集合/位图（请点名形状）；(c) 别的（请点名）。
Q3. 形状：(a) `FACTORS[*]` 手写字面量（照用户冻结面字面）；(b) `FACTORS[*]` 带字段但**由生产者填**，
    ⛔ 不手写；(c) 派生访问器（仿 `factor_direction(name)`）从权威源读；(d) 别的（请点名）。
    ⚠ 若选 (a) 或 (b)，请点名**权威源**是谁 —— 是 `factor_hypotheses` 表（实测）、
    `factor_registry.DEAD_EVIDENCE`（散文）、还是别处？
Q4. 消费者落点：(a) `factor_researcher.run()` 内，读到 `reversed_significant` 就 append 一条反向候选到
    `preregistry`（⚠ 需给 `_REQUIRED` 加 `parent_id`，而它是**链式哈希 append-only**）；
    (b) 别的落点（请点名）。⚠ 以及：给链式哈希表加字段，安不安全（哈希是对整个 entry 算的）？
Q5. 依赖关系：`_verdict` 闸① 逐字是单边 `te_ex > 0` ⇒ **方向没有被产出**。
    而 MC-2 逐字要改的正是「判决闸由单边改为**双侧 BH + 按符号宣布方向**」。
    ⇒ **(a) MC-1 依赖 MC-2 先落地**（否则 `reversed_significant` 没有权威来源，只能从 `res["test"]["excess_t"]`
      的符号自行推导 = 又一个自编尺子）；(b) 不依赖，可各自独立落地（请点名 MC-1 从哪取符号）；
    (c) 别的（请点名）。请你明确表态。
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
    if len(c) < 400 or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘")
        print(c[:400])
        return 3
    out = pathlib.Path(__file__).resolve().parent.parent / "docs" / "audit-20261008" / "deepseek-mc1-shape-20261008.md"
    out.write_text(
        "# DeepSeek 顾问 · MC-1 落地形状（2026-10-08）\n\n"
        "> 提问脚本 `scripts/_ask_deepseek_mc1_shape_20261008.py`（⛔ 未含任何凭据）。\n"
        "> 带去的是读完落点源码后的三处冲突：C1 枚举缺「未测」态（与 `_row_bc_class` 的假阳性守卫冲突）；\n"
        "> C2 `dead` 与 `reversed_significant` 同时成立而枚举是单值；\n"
        "> C3 `direction_class` 是测量不是设计 ⇒ 不该手写进定义文件。\n"
        "> 另：`_verdict` 11 闸全单边 ⇒ 判决层不产出方向 ⇒ 疑与 MC-2 有依赖。\n\n"
        "## 问\n\n" + Q + "\n\n## 答（逐字，⛔ 未改一字）\n\n" + c + "\n",
        encoding="utf-8")
    print("✅ 落盘 %s" % out.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
