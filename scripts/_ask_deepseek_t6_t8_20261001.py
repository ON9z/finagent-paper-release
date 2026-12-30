# -*- coding: utf-8 -*-
"""问 DeepSeek：`T-6`（忙等无上界）与 `T-8`（24h 尘封）各自的最优形状。

## ⚠ 纪律（本仓）
- ⛔ **不打印凭据值**（只从 `.env` 读进内存）
- ⛔ 空回复 / `finish_reason == "length"` ⇒ **拒绝写文件**（不许把截断当答案）
- ⭐ 喂进去的**事实必须自己先核过**（[[work-style-facts-fed-to-outsider-need-selfcheck]]）
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-t6-t8-20261001.md"


def _key() -> str:
    txt = ENV.read_text(encoding="utf-8", errors="replace")
    m = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", txt, re.M))
    k = (m.get("DEEPSEEK_API_KEY") or "").strip().strip('"').strip("'")
    if not k:
        raise SystemExit("⛔ 读不到 DEEPSEEK_API_KEY（⛔ 本脚本不打印它的值）")
    print("key loaded: %d chars, prefix=%s***" % (len(k), k[:3]))
    return k


PROMPT = """你是本项目（A股量化/纸面交易系统）的外部技术顾问。请对**两个独立的决策**给出最优形状。

# 背景约束（项目硬规矩，不可违反）

- 这是**纸面交易**系统（两账户：猎豹 main_paper 5万 / 鳄鱼 portfolio_2 50万），有守护进程与调度器。
- 一条硬规矩：**凡改变「对外可观测交易状态」的改动一律上报人类**；判据是「同一输入同一时序下，
  应用此 diff 后是否改变任一对外可观测交易状态（下单调用/订单/成交/持仓/现金/账本行/账户归属/
  拒单原因/停止或代际标志生效点/告警是否触发且该告警会门控或触发动作）」。
- 一条已记录的**实伤**：曾经「超时后**强制复位**运行标志」⇒ 误清了仍在运行的 post_market 标志
  ⇒ health_monitor **提前重启 daemon** + qfq_daily **提前起子进程撞库**（database-is-locked）。
  ⇒ **所以「加有上界的强制复位」这个直觉修法被明确禁止**。
- 项目偏好：修法要**可复跑地验证**、要能**双向喂靶**（既在坏样本上变红，也在真故障上仍要红）。

---

# 决策 1（T-6）：两个「等标志」的忙等**无上界**

## 事实（我一手核过）

`src/web_server.py` 的调度线程里有两处忙等，都用 30s 轮询：

1. `while _post_market_running:` —— 等「盘后流程」结束。
2. `while _post_market_running_live() or _factor_pnl_running:` —— 等「盘后」**或**「因子P&L重算」结束。

现状：**两者都无上界**，只**每 1800s 打印一次**「仍在等…已等 N min」。

⭐ 关键：**这两个标志是用来让调度线程「等价地串行化」的** —— 等完之后紧接着做两件**写库**的事：
- 等① 之后：起子进程跑 `factor_pnl_tracker rebuild`（`subprocess.run(..., timeout=3600)`）。
- 等② 之后：跑 `backfill_qfq_daily`（baostock 追加**前复权日线**，写 `stock_daily_qfq` 表；
  下游因子与回测依赖它），失败还有 tushare 兜底。

两个标志的置位/复位都由各自事件自己的 `finally` 完成（正常路径一定会复位）；标志是**进程内的模块级
变量** ⇒ **进程一重启就清**。⇒ 只有「进程还活着、但某个事件的 `finally` 没跑到」（例如
`BaseException`、`finally` 自身异常、或线程被硬杀）才会真的卡 True。

## 三个候选

- **A** 无上界，继续等（= 现状，只是每 30min 出声）
- **B** 到一个上界后**跳过本轮**（跳过 = 那两件写库的事今天不做了，下一周期再来）
- **C** 到一个上界后**告警升级**（推飞书）并继续等

## 我要问你的（请逐条回答，并给出你的排序与理由）

1. **选 A / B / C 哪一个？** 上界（若选 B/C）取多少？依据是什么？
2. 「无限等」的代价与「跳过」的代价，在你的判断里哪个更重？请**分别**说清：
   - 无限等：调度线程被占住 ⇒ 后续事件全部延后（这个调度器是**串行**的）。
   - 跳过：当天**不补前复权日线** ⇒ 下游因子/回测拿到的是旧数据（但次日会补，且该子程序号称幂等可续）。
3. **有没有第四种形状**是我没想到的？例如：不跳过、而是把等待**移出调度线程**（异步化）；
   或者给那两件写库的事**独立进程/独立调度**，让它们不再需要这个等待；或者把「等」换成
   「**先记账、后补做**」（记录未完成、下轮优先补）。⭐ 如果有，请说明它的**代价**与**为什么比 A/B/C 好**。
4. **必须说清「不许做什么」**：我已知「强制复位标志」被禁止。请指出**其它看似合理但其实危险**的修法。

---

# 决策 2（T-8）：一个检测器有 **24 小时尘封**，于是某形状**永远不报**

## 事实（我一手核过）

`src/agent/scheduler.py::_stuck_events` 判「某个调度事件的 status 卡在 `running` 超过它自己的预算」。
它的末尾有：

```python
age = now - started
if age > timedelta(hours=24):
    continue               # 尘封状态（非活跃运行）⇒ 不报，防永久误报
if age >= timedelta(minutes=budget):
    out.append(k)
```

⭐ **那句注释自己写了它的理由**（逐字）：「原过滤的本意应是防『**陈旧状态**』
（**进程早亡但 state 里仍留 `running`**）。保留这个保护，但改用**时间上界**而非『必须今天』」。

另一个检测器 `is_loop_stuck()` 判的是「**整个循环不推进**」（线程活着但循环卡住），阈值 180s。
⭐ 两者**覆盖面不相交**（代码注释逐字「两者覆盖面不相交」）。

⇒ 于是「**单个**事件卡 `running` 且 **> 24h**、而循环整体仍在推进」这个形状：
`is_loop_stuck` = False（循环在跑）· `_stuck_events` = 不报（尘封）⇒ **两边都不报**。

⭐ 这个告警的**消费者**：它进 `/api/health` 的**扣分**（`stuck_today`）。
而 `/api/health` 的分数经我一手核实是**只展示、不门控任何动作**（读者只有人类面向的 CLI 与 skills）。

## 四个候选

- **A** 保持尘封（= 现状）：该形状**永不报**
- **B** 尘封后**降级为低频提醒**（例如每天一次，可见、不扣分）
- **C** 在 `/api/health` 上**标灰**（可见、不扣分）
- **D** ⭐ **用「进程是否还活着」来区分**：活着 ⇒ 即使 > 24h 也**继续报**；死了 ⇒ 尘封。
  （理由是那句注释：尘封要防的是**进程早亡留下的陈旧 `running`**，而不是「进程活着但事件真卡死」）

## 我要问你的（请逐条回答）

1. **选 A / B / C / D 哪一个？** 若选 D，请说明「进程是否还活着」在这个项目里**怎么判定才可靠**
   （⚠ 注意：本仓已有过的实伤是「`is_alive()` 为 True 但线程已冻结」，所以「线程活着」不等于「在推进」）。
2. 如果选 D，「进程活着 + 事件卡 > 24h」**意味着什么**？它是**真故障**还是**另一种陈旧**
   （例如事件被人工停用、或该事件本来就不该在这个时段跑）？⚠ 换句话说：**D 会不会把 A 想避免的
   那种「永久误报」重新引进来**？
3. ⭐ **反向要求**：无论选哪个，请给出**必须同时成立的【反向】判据** —— 即「什么样的样本必须仍然报警」。
   （本项目的教训：只守一个方向的守卫，会对另一个方向失明。）
4. 这个改动的**爆炸半径**有多大？它会不会影响 `T-6` 那个决策（两者都涉及「怎么判断一件事还在不在跑」）？

---

# 输出要求

- 用中文。**逐条回答**，不要泛泛而谈。
- ⭐ **明确给出最终选哪一个**（A/B/C/D 或你提出的新形状），并给**一到两条能当场跑的可复跑判据**。
- ⚠ 如果你认为某个前提有问题（我给的事实里有错、或问法本身有问题），**请直接说**，⛔ 不要顺着我。
"""


def main() -> int:
    key = _key()
    body = json.dumps({
        "model": "deepseek-v4-flash",
        "messages": [{"role": "user", "content": PROMPT}],
        "max_tokens": 32000,
        "temperature": 0.3,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = (d.get("choices") or [{}])[0]
    txt = ((ch.get("message") or {}).get("content") or "").strip()
    fr = ch.get("finish_reason")
    print("finish_reason=%s  answer_chars=%d" % (fr, len(txt)))
    if not txt:
        raise SystemExit("⛔ 空回复 ⇒ 拒绝写文件")
    if fr == "length":
        raise SystemExit("⛔ 被截断（finish_reason=length）⇒ 拒绝写文件")
    OUT.write_bytes(("# DeepSeek 顾问：`T-6`（忙等无上界）与 `T-8`（24h 尘封）\n\n"
                     "> ⚠ 本文件由 `scripts/_ask_deepseek_t6_t8_20261001.py` 生成；"
                     "⚠ **不是**结论，⭐ 结论由我结合深度思考后落 `PENDING_TRADING.md` 的 `T-6`/`T-8`。\n\n"
                     + txt + "\n").encode("utf-8"))
    print("written ->", OUT.relative_to(ROOT), "(%d bytes)" % OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
