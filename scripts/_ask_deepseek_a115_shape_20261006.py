# -*- coding: utf-8 -*-
"""问 DeepSeek：账本 `A115`（「[无超时] 的网络调用」）的**实现形状**该怎么选。

⚠ 纪律（照抄 `_ask_deepseek_131_shape_20261005.py`）：
  ⛔ 不打印凭据（只打长度）；空/截断 ⇒ **拒绝落盘**；提问已**抽象化**。
⚠ 触发：本仓明规「凡我自己定的实现形状/口径边界，动手前先问；判『不需要问』也要写下理由」。
⚠ 本笔的由来：`docs/anchor/MECH-FROZEN.md` 逐字把 `A115 网络超时` 列为解冻期的修复目标之一。

## 先量后问（⚠ 已实测，喂给顾问的事实逐条自核过）

账本 `A115` 的**行标题**是「[无超时] 的网络调用」。**实测：这个前提是错的。**
  · 三条腿**各自都有超时**：sina `urlopen(req, timeout=15)` / tencent `urlopen(req, timeout=10)`
    / mootdx `Quotes.factory(market="std", bestip=False, timeout=8)`。
  · ⚠ 而**真正的缺陷类**另有其人，且**本仓自己早就写下来了**（两处逐字）：
    - `src/data/sources/prefetch.py:10-11`：「**Windows SSL read 卡死时 `urlopen(timeout=)` 不生效**
      （曾卡 21 分钟）⇒ 单次也可能冻，不只是累加」
    - `TradingDaemon._bounded_fetch` 的 docstring：「⚠ **必须是"调用方侧的截止"**：`urlopen(timeout=15)`
      在 Windows SSL read 卡死时**不生效**……只有另起线程才真能封顶」
  · A115 那份格自己的 判据③ 写「`mootdx_client.py:59` 的 `client.quotes(...)` **不应**出现 `timeout=`」
    ⇒ ⚠ 这是一把**答另一个问题的代理尺**（超时是在 `:34` 建客户端时给的 `timeout=8`）。

⚠⚠ 结论：A115 **不是「加一个 timeout 参数」**，而是「**给调用方加一条真的能封顶的截止**」。
   而本仓**已经有一个**这样的复用件 —— 问题是它**够不着**这个调用点。
"""

import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-20261005" / "deepseek-a115-shape-20261006.md"

Q = """你是资深 Python 后端工程师，请给我一个**实现形状**的裁决与理由。请先复述你从我给的事实里读到的约束，再回答。

## 背景（一个 A 股量化系统，长期在 Windows 上跑，单进程 web 服务）

有一处**取实时行情**的调用，形如：

    quotes = client.get_stock_quotes(symbols)     # 内部是「源链」：按序试 sina -> tencent -> mootdx
    # 整个块被 try/except Exception: pass 包着

## 已实测的事实（都在同一台 Windows 机器上核实过）

1. 源链里**每一条腿都有自己的超时**：15 秒 / 10 秒 / 8 秒（分别是 urllib 的 `timeout=` 与第三方
   客户端的构造参数）。也就是说「没有超时」这个说法**不成立**。

2. ⚠ **但这些超时在 Windows 上会失效**：当 SSL read 卡死时，`urlopen(timeout=N)` **不生效**
   —— 本项目实测过一次**卡死 21 分钟**。所以「单次调用」也可能无限期挂住，不是「多腿累加」的问题。

3. 该调用点有两个消费者：
   ① 一个 HTTP 请求处理函数（同一进程的 web 服务）；
   ② 一个**进程内调度器**的每日事件（也是同一进程里的一个线程）。
   ⇒ 挂住的后果不是「这个请求慢」，而是**那个线程被永久占住**（调度器线程被占住 ⇒ 后续的每日事件不再触发）。

4. 这个仓库里**已经有一个**处理该形状的复用件：一个 daemon 方法，签名近似
   `_bounded_fetch(fn, label, deadline=None)`。它做了三件事：
     a. 在 **daemon 线程**里跑 `fn()`，`join(deadline)`；超时/异常/触顶都返回 `None`；
        （注释里写明：**不能用 `ThreadPoolExecutor`**，因为它的 worker 默认非 daemon，
         解释器退出时 atexit 会 join 它们 ⇒ 卡死的 worker 会拖住退出。）
     b. 维护一个**在册表** `_quote_threads`，并把上限设为 **6**；
     c. ⭐ **每次调用先回收已结束的线程、再准入**（注释原文：「否则『超时就放弃』就是
        **只准入不回收**，源持续不可用时线程无界累积」）。
   ⚠ **但它是一个 `TradingDaemon` 类的方法** —— 而目标调用点在**另一个模块的另一个类**里，
   拿不到 `self`。它的调用点全部在自己那个类内（十几处）。

5. 那个「源链」函数（`first_success`）是**所有**行情腿的汇合点，全仓一共只有 **4 个调用点**。

## 我要你裁的问题

**这条截止该放在哪一层？** 请在这几个形状里选，并说明**为什么其他形状更差**：

  (A) 把那个复用件**从类里抽出来**成模块级函数（放在某个公共 utils 里），
      原类改成**委托**调用它，新调用点也用它 ⇒ 全仓一处实现、多消费。
  (B) 把截止**下沉进那个汇合点函数**（`first_success`，4 个调用点）⇒
      **所有**源链自动获得「每条腿有上限」的性质，新调用点零成本。
  (C) 就在目标调用点**就地**写一段线程 + join（本仓风格允许复制小段）。
  (D) 别的形状（请给出）。

请特别回答这几个子问题：
  i.   (A) 与 (B) 的**爆炸半径**不同：假如 (B) 让每条腿各自有上限，会不会与「整条链的总预算」
       冲突（例如三条腿各 5 秒 ⇒ 单次仍可能 15 秒）？总预算该在哪一层保证？
  ii.  线程**在册表与上限**（事实 4b/4c）如果抽成公共件，它应该是**进程级全局**还是
       **每个实例一个**？两种各自的坏法是什么？
  iii. (B) 会让 `first_success` 从「纯函数」变成「会起线程 / 会持有状态」——
       这个性质变化值不值？有没有更便宜的写法能拿到同样的封顶？
  iv.  ⭐ 最后请**独立判断这值不值得做**：如果一个调用点一年只被触达几次，
       而修它要动一个被十几处调用的复用件 —— 你会怎么权衡？（请给判据，不要给感觉。）
  v.  请给一个「**做完长什么样**」的可复跑判据（能跑出红/绿的那种），以及一个
       「**不做**」时应该写进台账的那一句。

⛔ 不要给我泛泛的最佳实践清单；我要的是**在这个约束集下的一个选择 + 反例**。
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
        "# DeepSeek 咨询（2026-10-06）：账本 `A115`（网络调用封顶）的**实现形状**\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含凭据、⛔ 不含真实路径/标识符）。\n"
        "> ⚠ 触发：本仓明规「我自己定的实现形状，动手前先问」。\n"
        "> ⚠ 由来：`docs/anchor/MECH-FROZEN.md` 逐字把 `A115 网络超时` 列为解冻期修复目标。\n"
        "> ⚠ 喂给它的事实**逐条自核过**（见脚注「先量后问」）。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name); print(); print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
