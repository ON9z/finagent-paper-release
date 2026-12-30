# -*- coding: utf-8 -*-
"""问 DeepSeek：tick 线程上一处【裸】网络调用该不该包「调用方侧截止」——而下游有回退价。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据、⛔ 不含真实标的）。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-tick-egress-20260930.md"

Q = """⭐ 直接给结论与可执行判据，⛔ 不要长篇推理。我要一个**取舍判决**。

【场景】单人-单机、长期自动运行的 A 股**纸面**交易守护进程（非实盘）。
一个「主循环」每 15 分钟跑一次，它内部更新一个心跳时间戳；
一个外部看门狗若发现心跳停滞 > 300 秒，就**杀掉并重启**该进程。

这个守护进程里，同一类缺陷已经出现过 **5 次**，定义是：
**「主循环线程上的同步【无界】网络调用」** —— 一旦那个网络调用卡住（网络库在某种 SSL 读取卡死
的情况下，即使设了 timeout 也不生效），主循环就停 ⇒ 心跳停 ⇒ 300 秒后被看门狗杀掉。
前 5 处都用同一个修法：把一个现成的复用件 `_bounded_fetch(fn, label)` 包在外面 ——
它的语义是「另起一个 daemon 线程跑 `fn`，最多等 N 秒；**超时/异常/触顶都返回 `None`**」，
并且有在册线程上限（防"只准入不回收"导致线程无界累积）。

【现在发现的第 6 处，形态与前 5 处略有不同】
这一段是「**尾盘强制平仓**」路径：把某个账户的全部股票持仓卖掉。它先一次性取所有持仓的行情：

```python
symbols = [p.symbol for p in positions]
sc = Client(cache_enabled=False, rate_limit_per_minute=300)   # 关缓存 ⇒ 每次都真的出网
quotes = sc.get_stock_quotes(symbols)                          # ← 裸调，无界
price_map = {}
if quotes is not None and len(quotes) > 0:
    for r in quotes.itertuples():
        price_map[str(r.code)] = float(r.price)

for pos in positions:
    price = price_map.get(pos.symbol, pos.current_price or pos.avg_cost or 0)   # ← 有回退
    if price <= 0:
        continue
    ... 下单卖出（用 price 作限价）...
```

⭐ **关键事实（我一手读的，请据此判）**：
1. **下游【本来就】对「拿不到行情」有明确回退** —— 它取 `price_map` 里没有的话，回退到
   「最新记录价 → 否则成本价 → 否则 0」，而 0 就跳过该标的。⇒ ⭐ **「拿不到」这个状态
   【今天就可达】**（任何异常/空响应都会产生它），⛔ **不是我这次修法新引入的状态**。
2. 该行情接口的**自带注释**写着它「无硬超时，慢的时候曾卡过 21 分钟」。
3. 不修的话，最坏情况是：**卡住 ⇒ 主循环停 ⇒ 心跳停 ⇒ 进程被杀 ⇒ 这一轮强平完全没发生**
   （而且是「静默地没发生」）。

【请判】
Q1. 这一处该不该**照前 5 处的同一修法包一层**？请给**一条可复跑的判据**。
Q2. ⚠ 我最担心的点：包了之后，卡住时 `quotes` 会是 `None` ⇒ 强平会用**回退价**（最新记录价/成本价）
    去下单 —— 这可能是一个**不准的成交价**。⭐ 那么「**用可能不准的回退价强平**」与
    「**这一轮强平根本不发生 + 进程被杀**」这两者，在**纸面交易**这个前提下，哪个更坏？
    请给一个**能写进代码注释的一句话理由**。
Q3. 我漏了什么？特别是：**有没有第三种做法**同时避开这两者？
    （⚠ 我能想到的：把「回退价」与「实时价」在日志里分开标记，让事后能分辨 —— 但那是加可观测性，
      不是改行为。请判它值不值。）
Q4. ⚠ 同一批里还有一处：某「市场状态判定」函数里也有一处裸调取指数行情，
    但那个 Client 是**开了缓存**的（命中缓存时不出网），且它的结果只影响一个「市场regime标签」，
    不影响下单价格。⭐ 同样是「已修 5 处」的同一类 —— **它要不要同样修？** 给一句话判据。

【约束】单人维护，注意力是唯一稀缺资源；⛔ 不接受「要天天盯」；⛔ 不许静默降级。
"""


def main() -> int:
    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                          (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    key = (env.get("DEEPSEEK_API_KEY", "") or "").strip()
    if not key:
        print("no key")
        return 1
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps({"model": "deepseek-v4-flash",
                         "messages": [{"role": "user", "content": Q}],
                         "max_tokens": 32000}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 截断 ⇒ 不落盘（本仓 #163）")
        print(rc[-600:] if rc else "")
        return 2
    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-30）：tick 上第 6 处裸网络调用该不该包（下游有回退价）\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含真实标的）。\n"
        "> ⚠ 顺序按用户授权：**先我分析 → 再问 DeepSeek → 最后我的深度思考**。\n\n"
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
