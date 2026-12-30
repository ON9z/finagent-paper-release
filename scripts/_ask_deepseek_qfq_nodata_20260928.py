# -*- coding: utf-8 -*-
"""问 DeepSeek：`_fill` 把「干净的空」误当「失败」而每只白睡 30s —— 落地形状怎么定。

⚠ 提问已抽象化（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。
⚠ 按用户永久新规「问 DeepSeek 要给全」：技术事实**全部给**。
⚠ max_tokens 给足；⛔ 空响应/截断不落盘（本仓 #163）。
"""
from __future__ import annotations

import json
import pathlib
import re
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "audit-staleness-20260925" / "deepseek-qfq-nodata-20260928.md"

Q = """⭐ 直接给最终答案：只给结论与可执行判据，⛔ 不要长篇推理过程（推理会吃掉预算导致你答不出来）。

【背景】单人 A 股量化系统（本机 Windows + SQLite）。一个批量回补任务，按 code 顺序遍历一个
7411 只的宇宙，逐只从财经数据源（baostock，裸 socket 协议）拉前复权日线并写库。

════ 事实一：症状（全部实测，有输出）════
· 任务**连续 17+ 分钟零新增行**（三次采样，行数停在 2238 不变）；线程栈停在【重试退避的 sleep】那一行
  （`time.sleep(5 * (attempt + 1))`，每块最多重试 3 次 ⇒ 5+10+15 = **30 秒**）
· 在**我自己控制的进程**里重现了：取宇宙里连续 200 只逐只单次调用 ⇒ **空 149/200 = 74%**
· 单独重现一只（`160613`）：**耗时 32.4 秒、+0 行**，被记进 `failed`
· ⭐ 同一段日志里就有 `login success!` ⇒ **会话是健康的**
· ⭐ 熔断器的状态变量**全程没被打开**（`open_until=0.0`、`failures=0`、`circuit_open=False`）
· 失败的 code **全是** `160xxx`（深市 LOF / 分级基金）—— 数据源**不服务**这类品种
· ⭐ 数据源本身健康：新进程 login 0.8s、两次查询各 0.1s、err=0

════ 事实二：代码里两个空结果是【不可分】的 ════
客户端里有一个底层查询函数，它对**两种完全不同的情况返回【一模一样】的空 DataFrame**：
  (a) **失败**（响应 error_code!=0 / 响应错位 / 读超时）⇒ 提前 return 空 df，并记一次「失败计数」
  (b) **成功但 0 行**（这个品种本来就没数据）⇒ 走到函数末尾，**记一次「成功计数」**，然后 return 空 df
两处都逐字 `return pd.DataFrame(columns=<固定列名>)` ⇒ ⭐ 调用方**无法区分**。
（⚠ 顺带：响应错位那一种，客户端**自己**已经「重置会话 + 记失败」了。）

════ 事实三：改动面（我枚举过）════
该查询函数（前复权口径）**生产代码里只有一个调用方** —— 就是这个回补任务的那一行。
（另一个引用是测试文件里的 import，不调它。）
⇒ ⭐ 改它的返回契约，**影响面极小**。

════ 事实四：我量到的成本 ════
· 那一段 200 只里 **74% 返空**；其中 `160xxx` 前缀在宇宙里 **85 只**，`161xxx` **81 只**
· 每只白睡 **30 秒** ⇒ 一段码块 ≈ **1.4 小时/轮**，而且**每一轮重跑都要再烧一次**（无记忆）

════ 事实五：我试过的方向（请判对错）════
(j1) 我已在客户端补了一处「失败时重置会话」（那是我上一个假设的修复；⚠ 事后证明它**不是**本症状的
     充分原因 —— 本症状与会话状态无关）。**这一处我打算保留**。请判：保留对不对？
(j2) 候选形状 A：**失败时抛异常**、无数据时返空 df（语义最干净，但改了返回契约的类型）
(j3) 候选形状 B：用 pandas DataFrame 的 **`.attrs`** 带一个状态标记（如 `attrs['status']='no_data'`）——
     我已实测：`.attrs` 能穿过 `pd.DataFrame(columns=...)` 构造，**不进列、不影响 `len()`、不影响 `to_dict()`**
     ⇒ 向后兼容、⛔ 不改返回类型
(j4) 候选形状 C：不在客户端改，只在**调用方的重试循环**里加一条「**首轮为空就不再重试**」
(j5) 候选形状 D：**根本不进循环** —— 事先把「数据源不服务的品种」从宇宙里剔掉
(j6) 候选形状 E：**负缓存** —— 某个 code 返空过一次就记住，后续轮次直接跳过

【问题 1】(j1)~(j6) 哪几条对、哪几条错？**最优解是哪个（或哪几个的组合）**？给**可执行形态**。
【问题 2】⭐ 我漏了什么（请主动列，⛔ 别只答我问的）。
【问题 3】⭐ 「**干净的空**」这件事**该不该被计数、怎么计数才不会被误读**？
  现在的代码把「无数据」也记进 `failed`（日志写「失败 N 只(重跑本脚本会自动重试)」）——
  ⚠ 我担心下一轮的人读到「失败 166 只」会去修一个**不存在**的故障。
【问题 4】⭐ **做完判据**：怎么用一条可复跑的命令/断言，证明这个改动真的生效了？
  ⚠ 我手上有：① 该 code 单只重跑的耗时（现在 32.4 秒）② 跑一段连续 200 只的总耗时
  ③ 每只的「+N rows / 跳过 / 失败」计数。请给**判据的形状**，并指出**哪个数最不会被自欺**。
【问题 5】⚠ **为假条件**：什么观察会证明你给的方案是错的？

════ 共同约束 ════
· 单人系统，注意力是唯一稀缺资源 ⇒ 方案要**便宜可维护**，⛔ 不接受「要天天盯」。
· 本仓元规则：**先量再改**·「跑了」≠「数据变了」·「报成功」≠「成功」·**不许静默降级**。
· ⚠ 本仓已付代价的教训（逐字）：**「接了线 ≠ 生效」**——我上个月有一条修复，
  代码形状对、喂靶过、测试全绿，但它**不是那个症状的原因**（症状与它无关）⇒ ⭐ **已提交的修复 ≠ 已解决的缺陷**。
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
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    ch = d["choices"][0]
    m = ch["message"]
    c = (m.get("content") or "").strip()
    rc = (m.get("reasoning_content") or "").strip()
    fin = ch.get("finish_reason")
    print("content=%d reasoning=%d finish=%s" % (len(c), len(rc), fin))
    if not c or fin == "length":
        print("⛔ 空响应 / 被截断 ⇒ 不落盘（本仓 #163）")
        print(rc[-800:] if rc else "")
        return 2

    lines = "\n".join("> " + l for l in Q.strip().splitlines())
    OUT.write_text(
        "# DeepSeek 咨询（2026-09-28 夜）：回补任务把「干净的空」误当「失败」每只白睡 30s —— 落地形状\n\n"
        "> ⚠ 提问已**抽象化**（⛔ 不含项目内部路径、⛔ 不含凭据、⛔ 不含用户数据）。\n"
        "> ⚠ 用户 2026-09-28 逐字授权：「**有什么裁决、设计等问题，把详细内容问 deep seek，\n"
        ">  结合你的深度思考得到最优解，并执行（我授权）**」。\n"
        "> ⚠ 按用户永久新规「**问 DeepSeek 要给全**」：技术事实**全部给**。\n\n"
        "## 我的提问（全文）\n\n" + lines + "\n\n"
        "### 结论（`content`）\n\n" + c + "\n\n"
        "### 推理链（`reasoning_content`）\n\n" + (rc or "（空）") + "\n", encoding="utf-8")
    print("✅ 落盘 %s" % OUT.name)
    print()
    print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
