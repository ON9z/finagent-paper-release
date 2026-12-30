# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十六轮）：**`T9` 该怎么裁** —— 「豁免是死的」到底该修还是不该修。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ **我喂它的全是本次读码/读账本得到的**（⛔ 非推断）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-t9-verdict-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】单人-单机 A 股量化系统（**未上线，paper trading**）；一个 Agent 维护；人给了常设授权：
「遇待裁决/设计类问题 → 分析 → 顾问 → 深度思考 → **决策后执行**」✓

════ 一、这条待裁项（⚠ 它自己已经把事实核得很清）════
⭐⭐ **claim（逐字）**：「某一类标的的 T+1 豁免**是死的**：**上层放行了，而下层又无条件用
`available_qty` 卡** ⇒ 当日回转不可行**且卖出【静默丢弃】**」✓
⭐⭐ **它末格逐字记了五件事**：
  ① ⭐ **claim 成立**（⭐ 上层 `if not is_t0_etf:` 会**跳过** T+1 检查；下层逐字
     `if not pos or float(pos["available_qty"]) < quantity:` ⇒ **返回 `success: False`**）
  ② ⭐⭐ **而它顺带量出一件 desc 没写的**：那个失败分支的 **`reason` 串逐字
     「`Insufficient shares: have …, need …`」** ⇒ ⭐ **它把这次拒【归因成「股份不足」】**，
     ⛔ 而不是「T+1 豁免没被贯彻」⇒ ⭐ **所以「静默」静默的不是丢弃本身（它返回了 False），
     而是【归因】** ✓
  ③ ⚠ **它⛔ 不改代码**：逐字「这是【交易路径】⇒ 按本仓铁律**归用户点名**」✓
  ④ ⭐ **两个可复跑的数**：一处 `grep` 命中 2 行、另一处命中 1 行 ⇒ **任一个不成立 ⇒ 该笔记失效** ✓
  ⑤ ⚠ 它记了一条**引用漂移**（行号 634 → 639，漂 5 行）✓

════ 二、⚠ 而我读码时发现一个【可能改变结论的前提】════
⭐⭐ **本项目的别处明文写着**：「⭐ **不做 T+0 日内交易（A 股 T+1 制度限制）。不追涨停板，不打板。**」
  （⚠ 那是写进**学习层的一条约束**里、会进提示词的）✓
⇒ ⚠ **所以那个「豁免」本身，可能【本来就不该生效】** ——
  ⭐ 即：**下层把它卡掉，可能是【对的】**，⚠ **而「是死的」这个描述把它说成了缺陷** ✓
⚠ **而另一处注释又逐字区分**：「T+1 豁免**仅限真正的 T+0 ETF**（货币/债券 511 / 跨境 513 / 商品 518）；
  股票型 ETF（510/512/588/159）**仍是 T+1**」⇒ ⚠ **说明【有人有意】区分了这两类** ✓
⇒ ⭐⭐ **所以才矛盾**：⭐ **一处有意豁免、另一处明文不做 T+0** ⇒ ⚠ **我不知道哪一条是【当前意图】** ✓

════ 问题 ════
【Q1】⭐⭐⭐ **这条该怎么裁？** ⚠ 三个候选，**选一个 + 给判据**（⛔ 不接受「都做」）：
  (a) ⚠ **修下层**（让 `available_qty` 那处也认 T+0 ETF）⇒ ⭐ **放开当日回转** ——
      ⚠ 但那与「**不做 T+0**」的明文冲突 ⇒ ⭐ **要先改那条约束**？
  (b) ⭐ **不修逻辑，只修【归因】**（把 `Insufficient shares` 改成说明真因）⇒
      ⭐ 那才是「不静默」；⚠ 而**行为一个字不变** ✓
  (c) ⚠ **别的形状**
  ⚠ **判据：哪一条在【不改行为】与【不静默】之间取到最优？**
【Q2】⭐⭐ **「上层有意豁免、下层无条件卡」这个形状本身** ——
  ⚠ 它算「**一个 bug**」还是「**两处口径没有单一事实源**」？⭐ 请给**判据**，
  ⚠ 并说明**在只读（⛔ 不改代码）的前提下**能不能把它**降到「可自动判」**？
【Q3】⚠ **那两个可复跑的 `grep` 命中数**（2 行 / 1 行）—— ⭐ 拿它们当「笔记失效判据」够不够？
  ⚠ 请给一个**更强的判据**（⭐ 能抓住「有人改了其中一处」）
【Q4】⚠ **为假条件**：什么观察会证明「按你选的那条裁」是错的？

════ 共同约束 ════
· ⛔ 不接受「要天天盯」· ⛔ 不接受「靠人自觉」· ⛔ 不许静默降级。
· ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
  「**判据的粒度不得粗于事实的粒度**」·「**找到真缺陷 ≠ 修它有收益**」·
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
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]; m = ch["message"]
    c = (m.get("content") or "").strip(); rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘"); return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-29 · 第二十六轮）：**`T9` 该怎么裁**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户常设授权逐字：「**遇到待裁决、设计等问题……决策最优后执行。（我授权）**」\n"
        "> ⚠ **我喂它的全是本次读码/读账本得到的**（⛔ 非推断）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
