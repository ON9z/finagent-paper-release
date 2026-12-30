# -*- coding: utf-8 -*-
"""问 DeepSeek（第二十三轮）：**Step 1 的落地形状** —— 三件事，全是【设计】。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ **我喂它的全是本轮当场查过的**（⭐ 含"零命中"那两处，⛔ 不是推断）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-step1-shape-20260929.md"

Q = """⭐ 直接给结论与可执行形状，⛔ 不要长篇推理。

【场景】单人-单机 A 股量化系统；一个 Agent 主循环；**未上线，paper trading**。

════ 一、你已经裁过的（⭐ 供你确认我没跑偏）════
⭐ **Step 1 先做** · 形状 = 核查 LLM 输出 ⇒ **若红 ⇒ 拒绝 + 落日志 + 必须进【自动判定】** ✓
⭐ **拒绝粒度 = 整批可以，但必须与「正常无候选」可区分** ⇒ 你给的形状：
   ⭐ **返回 `empty_reason="fact_check_all_rejected"` 并进入 `NO_TRADE_FACT_CHECK_BLOCK`** ✓
⭐ **日期不传**，但结果里必须显式记 `freshness="not_requested"` ✓

════ 二、我本轮【当场查出来】的三件事（⚠ 全是 grep/读码，⛔ 非推断）════
【A】⭐⭐ **一个我没预料到的前提：那段代码【现在根本不会跑】**
  · 调用点的条件是 `if AI_SELECT_ENABLED and regime in (两个强趋势态) and 工具启用`，
    ⚠ **而那个开关默认是 `False`**（⚠ 刻意放代码里，注释说"要改就改代码"）✓
  ⇒ ⚠ **后果：你那条假条件**（「端到端喂假代码，它仍进入策略师投票 / paper 订单」）
    ⚠ **在开关关闭时【自动满足】—— 那是【空满足】** ✓
  ⇒ ⚠ **所以端到端测试必须【绕过开关】**（🌰 直接调那个函数，或 monkeypatch 开关）✓
  ⭐ **请确认这个处理对**，并指出我有没有漏掉别的"恒真"路径。
【B】⚠ **`NO_TRADE_FACT_CHECK_BLOCK` 全仓【零命中】**（⚠ 我 grep 了 agent 与 simulation 两层）
  ⇒ ⭐ **它是你要我【新建】的**，⛔ 不是现成的 ✓
  ⚠ 而 ⚠ **我有一条自我约束**：⭐ **"机制优化"已经被我【冻结】了**（⭐ 判据：
    "无解冻事件 ⇒ 该类变更数 = 0"；⭐ 三类解冻 = **人明确指令 / 可复现的任务阻塞 /
    安全或数据一致性事故**）⚠ ⇒ ⭐ **请判：为 Step 1 新建这个"阻断态"，
    算不算【可复现的任务阻塞】下的正当解冻？** ⚠ 若不算 ⇒ ⭐ **给我一个不新建机制的等价形状** ✓
【C】⚠ **`empty_reason` 这类 key 在本仓【没有先例】**；但有 **`safe_mode_reason` /
  `safe_mode_skipped`** 两个同类（⚠ 都是"为什么没做那件事"）⇒ ⭐ **我打算沿用那个命名与位置** ✓

════ 三、我要你裁的两件事 ════
【点 1 ⭐⭐ **拒绝怎么传出去**】那个函数现在的签名是 `-> list[dict]`（返回候选列表）。
  ⚠ 而"为什么是空的"必须传出去（⭐ 不然就是你点名的那个静默失败）。三个手段：
  · (a) ⭐ **抛一个具名异常**（🌰 `FactCheckRejected`），调用点**在通用 `except` 之前**捕它 ⇒
    ⚠ 优点：**不可能被忽略**（⭐ 不捕就崩）；⚠ 缺点：⚠ **它把一个"正常结果"造成了"异常控制流"**
  · (b) ⚠ **改签名**返回 `(list, reason)` ⇒ ⚠ 优点：显式；⚠ 缺点：**破坏调用方**
  · (c) ⚠ **让它把原因写进 `context`**（⚠ 一个共享 dict）⇒ ⚠ 优点：不动签名；
    ⚠ 缺点：⭐ **"写在旁边"是最容易被忽略的一种** ✓
  ⚠ **我倾向 (a)**（⭐ 判据：**"必须被看见"的东西不该走一条【可以静默不读】的路**）✓ ⭐ 请裁决。
【点 2 ⭐ **`NO_TRADE_FACT_CHECK_BLOCK` 的形状**】⚠ 若你判它正当：
  ⚠ 它是"这一次不交易"的门，⚠ 还是一个**常驻开关**？⚠ 是**当天有效**还是**到人工复位**？
  ⚠ **我倾向"当天有效 + 落一条可见的状态"**（⭐ 判据：⚠ 一个需要人工复位的东西，
    如果没人复位，就变成永久静默停摆 —— ⚠ 那与我们要防的静默失败是同一个形状）✓

════ 问题 ════
【Q1】⭐⭐ **点 1 选哪个？给判据。**
【Q2】⭐ **点 2 的形状**；⚠ 并回答【B】里那个"算不算解冻"的问题。
【Q3】⚠ **上面【A】我漏掉什么"恒真"路径？**（⭐ 我怀疑：**那个 `regime` 条件本身**
  —— ⚠ 若它只在两个强趋势态下才跑，那"喂假代码"的测试**平时也是恒真的**）✓
【Q4】⚠ **为假条件**：什么观察会证明"现在实现 Step 1"是错的？

════ 共同约束 ════
· ⛔ 不接受"要天天盯"· ⛔ 不接受"靠人自觉"· ⛔ 不许静默降级。
· ⚠ 我已付代价：「**一条存在但不在任何自动通路上的断言 = 不存在**」·
  「**判据的粒度不得粗于事实的粒度**」·「**误拦有痛感、漏放无痛感 ⇒ 闸会系统性只治误拦**」·
  ⭐ 「**完成不可判定，停止可判定**」。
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
        "# DeepSeek 咨询（2026-09-29 · 第二十三轮）：**Step 1 的落地形状**（三件事，全是设计）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ **我喂它的全是本轮当场查过的**（含两处「零命中」，⛔ 非推断）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
