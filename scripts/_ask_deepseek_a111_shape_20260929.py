# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十七轮）：`A111` 的**落地形状** —— 成交侧补 `context` 到底该填什么。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ **我喂它的全是本次读码/读库得到的**（⛔ 非推断）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-a111-shape-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】单人-单机 A 股量化系统（**未上线，paper trading**，**当前下单入口被闸死=只产信号**）；
一个 Agent 维护；人给了常设授权：「遇待裁决/设计类问题 → 分析 → 顾问 → 深度思考 → **决策后执行**」✓

════ 一、缺陷（一手读码 + 只读实测，⛔ 非推断）════
一个「成交后写记忆」的函数，写进一张记忆表的一行，字段有 `category/content/outcome/`
`importance/date/dedup_key` —— ⭐ **没有 `context`**。两个写者（同步成交 / 异步订单成交）
**都**如此 ⇒ 实测：该类别共 **81 行**，其中 ⭐ **62 行 `context` = `None`**（= 卖方成交侧）
· **19 行 `context` 是完整 dict**（= 另一个「信号侧」写者写的）✓

════ 二、下游消费者（同一份源码里逐字）════
一个「T+N 回填」函数逐字做四件事：
  ① `ctx = json.loads(raw) if isinstance(raw,str) else (raw or {})`
  ② `if not isinstance(ctx, dict): continue`  ← ⚠ **`None` 在这里就被丢掉**
  ③ 取四个键：`symbol` · `direction` · `check_date` · `signal_date`，
     **任一为空 ⇒ 也 `continue`**
  ④ `if check_date > today: continue`（尚未到期）· 然后用
     `_compute_tn_change(sc, symbol, signal_date, check_date, ctx, horizon)`
     算「从 `signal_date` 到 `check_date + horizon + 7` 个自然日」的收益，
     写成 `outcome = profitable/loss` 并回写 `ctx`
⇒ ⭐ **所以那 62 行【永远进不了回填】**，学习环看不见它们 ✓

════ 三、我这一步实测出来的关键（⚠ 它改变了原候选的形状）════
⭐ 那个成交侧写者的**函数签名里只有** `symbol` / `direction` / 价格 / 数量 / 账户 / 订单号 /
策略名 —— ⛔ **它手上【没有】`signal_date`，也【没有】`check_date`**（那两个是「信号侧」才有的）✓
⇒ ⭐⭐ **所以原候选①「给两个写者补 `context=`」如果只补 `symbol`+`direction`，**
   **那 62 行只会从「第②道守卫」挪到「第③道守卫」—— 仍然被 `continue` ⇒ 【零收益】**
   （⚠ 这是我自己的老坑：加了个东西，实测那个数还是 0，而它看起来像「改好了」）✓

════ 四、人已经就【要不要供数】表过态（逐字）════
「**交易应该给学习，不用想都知道**」⇒ ⭐ 所以问题⛔ 不再是「要不要」，⭐ **是「怎么填」** ✓

════ 问题 ════
【Q1】⭐⭐ **一笔【成交】的 `signal_date` 与 `check_date` 各该填什么？** 请给**一个**方案 + 判据：
  (a) 两者都填**成交日**（= 把「入场时刻」当作 T+N 的锚）
  (b) `signal_date` 从订单里存的 `signal_id` **回查信号表**取真信号日；`check_date` = 成交日
  (c) 别的形状
  ⚠ **判据：哪一个既能让回填【算得对】，又不会把「成交侧」和「信号侧」两种记录
     混成同一个总体**（⚠ 它们现在 `outcome` 语义不同：成交侧写 `executed`，信号侧写 `pending`）✓
【Q2】⭐⭐ **这样补齐之后，会不会【双计】？** —— 同一笔交易可能**同时**有一条信号侧记录
  （已有完整 `context`）和一条成交侧记录（补完也有）⇒ 下游按 `symbol+direction` 聚合时
  **同一次交易被算两次**。⭐ 请给一个**判据**（能自动判的那种），并说明在**只读**前提下
  能不能先量出「双计」的规模。
【Q3】⚠ **有没有第三种更小的形状**：⛔ 不改写者，⭐ 只让**回填侧**在缺 `signal_date` 时
  **退回该行自己的 `date` 列**（= 写入日）—— ⚠ 那样**历史那 62 行也能一次救回来**。
  ⭐ 请比较它与 Q1 的方案：**哪个更不易引入「造假数据」**？（⚠ 我担心「用写入日冒充信号日」
  会让 T+N 的窗口整体偏移一天，而**偏移不会报错**）✓
【Q4】⚠ **为假条件**：什么观察会证明「按你选的方案做」是错的？

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级 · ⛔ 不许造数。
· ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
  「**找到真缺陷 ≠ 修它有收益**（改前先量：改完那个数变成几）」·
  「**加完计数器要确认那个数不是 0**——是 0 就先问『是没走，还是我加错地方了』」·
  「**授权的是【流程裁决】，⛔ 不是【风险偏好变更】**」。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key"); return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=1500) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第二十七轮）：**`A111` 的落地形状**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户常设授权逐字：「**遇到待裁决、设计等问题……决策最优后执行。（我授权）**」\n"
        "> ⚠ **我喂它的全是本次读码/读库得到的**（⛔ 非推断）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
