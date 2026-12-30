# -*- coding: utf-8 -*-
"""登记簿：**tick 路径上的网络调用候选不得增长**（默认拒绝）。

## 为什么有它（2026-09-23）

"tick 线程上的同步无界网络调用"这个形状在本仓已经出现**四次**（核心股采集 · 批量抓取 ·
`_get_current_price`(N13) · `chart_math` 取日线），**每次都是先出事再逐处修**。
普查工具 `scripts/unbounded_call_census.py --loops` 能列出来 —— **但它是手工跑的**
（「接了线但从未被看见」的同一族：工具存在 ≠ 有人会跑它）。

⇒ 本文件把当前候选集**钉住**：**新增一个就红**，逼人去看一眼是不是第五处 N13。
⇒ **判据是"集合不增长"**（默认拒绝），不是"已知的都是好的"。

## ⚠ 诚实边界（必读）

- 这里的候选**大多是假阳性**（普查按**裸函数名**做传递闭包 ⇒ `re.search`/SQLAlchemy `query`
  都会被吸进来）。**本文件不判真假，只判"有没有新的"**。
- **它的召回率未知**：闭包漏掉的（跨模块动态派发、第三方库内部循环）它看不见
  ⇒ **"没红"不等于"tick 路径干净"**。真正的类别守卫是**人读** `--loops` 的输出。
- 新增一条**假阳性**也会红 —— **这是有意的**（安全方向：红了有人看一眼，绿了没人看）。

## ⭐ 三个【谓词】（⚠ 2026-09-28 补 —— 这是下面那些判词会写错的结构原因）

⚠ `PINNED` 里每条后面的注释是**人读**写的。⭐ 而**它们混着回答了三个不同的问题**：

| # | ⭐ 谓词 | 它答的问题 | 出现在判词里的样子 |
|---|---|---|---|
| **P1** | **会不会触网** | 这一条的**真实调用链**上，到不到达「无截止的网络出口」？ | 「**真**」/「**假阳性**」 |
| **P2** | **触网是否被封顶** | 若触网，**有没有调用方侧的截止**？ | 「**有界**（`_bounded_fetch(15s)`）」 |
| **P3** | **体内还是链上** | 它**自己**没有，但它**调用的**有？ | 「**容器**（其内 X 有界）」 |

⇒ ⭐ **读一条判词时，先问它答的是哪一问** —— ⚠ **混着读会把三条不同的结论当成一条** ✓
⚠ **实例（这一条曾经就写错过）**：`_tick` 的判词写「**FP: 外层循环自身**」——
⭐ 它答的**不是 P1**（`_tick` 体内确实无网络），⭐ 而是 **P3**（它是**调用那些函数的那个循环**）
⇒ ⭐ **按 P3 读它是对的，按 P1 读它则与「FP」这个字面冲突** ✓

### ⛔ 顶部不变量（⚠ 写在这里，⛔ 不写成「某条曾经错过」的注释 —— 注释会腐烂）

> **这些判词【可能错】，而且【已经错过 1 次】。**
> ⚠ 已知实例：`validate_buy_intent` 原写「假阳性：体内无网络」，而它的**真实调用链上有网络出口**
> （⚠ 原判据只看**直接函数体**，而**传递闭包**才该问）⇒ 2026-09-28 订正为「**真**」。
> ⇒ ⭐ **推翻一条判词时，必须【同时更新它的证据】**（检查范围 / 调用路径 / 命令），
>  ⛔ **不许只改结论** —— 否则下一个读者无法判断这次推翻是否可靠。

## 判完之后做什么

逐条判 → 把结论写进 `docs/backlog-master-20260917.md`（真缺陷建 N 号；假阳性标 FP）
→ 更新下面的 `PINNED` 并写清每条为什么可以留在里面。
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CENSUS = ROOT / "scripts" / "unbounded_call_census.py"

# 哪些文件算"tick / 调度线程可达"。⚠ 加文件是**放宽** —— 加之前先想清楚它真在热路径上吗。
TICK_MODULES = (
    "trading_daemon.py", "web_server.py", "hunter_strategy.py", "intelligent_sell.py",
    "paper_broker.py", "frequency_engine.py", "constraints.py", "matching.py",
    "async_orders.py", "portfolio.py", "dual_portfolio.py",
)

# ── 登记簿（2026-09-23 判过一轮）────────────────────────────────────────────
# 格式：(文件后缀, 被调叶子)。判定与理由见总账 N13 / 「普查 tick 子集」两条。
PINNED = {
    ("frequency_engine.py", "query"),                       # FP(P1): 唯一 .query( 调用点 s.query(SimPortfolio).filter(...) —— SQLAlchemy 本地会话，无出口
    ("frequency_engine.py", "search"),                      # FP(P1): 唯一 .search( 调用点 re.search(r"Generated (\d+) signals", c) —— re 模块，无出口
    # ⚠ `("trading_daemon.py", "_apply_money_flow_filter")` **已于 2026-09-23 修好并移除** ——
    #   它原是本登记簿里最后一条「真、未修」条目（N10 漏掉的第四处：`_scan_signals` 里
    #   `for s in signals:` 逐个调 `mf.get_flow` ⇒ 未命中 urlopen+3 重试+阻塞 sleep）。
    #   改成 `get_cached` 后它**不再是**循环内的网络调用了 ⇒ `test_registry_has_no_stale_entries`
    #   会要求把它删掉 ✔（**这次它当场就抓到了我**）。
    #   ⇒ **若将来有人改回 `get_flow`，增长判据会重新报它** —— 这就是本登记簿的用法。
    ("trading_daemon.py", "_check_stop_loss_portfolio_sqlite"),  # 容器（其内 send 有界）
    ("trading_daemon.py", "_get_current_price"),            # **真**：N13，已修（_bounded_fetch）
    ("web_server.py", "_notify_async"),                     # 可留：已搬进一次性 daemon 线程（见下）
    # ⭐ 2026-10-01 新增（账本 `T-6`，用户点名「推飞书」）：
    #   `web_server._notify_async` —— 两处忙等的**升级告警**（到 2h 推一次飞书）。
    #   ⭐ **判：可留**，理由两条（⚠ 逐条写清，⛔ 不是"看着没事"）：
    #     ① ⭐ **它已经【不在阻塞路径上】** —— 本函数把推送放进**一次性 daemon 线程**
    #        （⭐ 正是 `_bounded_fetch` docstring 那条「**只有另起线程才真能封顶**」的形状：
    #        ⚠ `urlopen(timeout=10)` 在 Windows SSL read 卡死时**不生效**）⇒
    #        ⭐ **调度线程立即返回** ⇒ ⚠ 它卡住只会卡住那条一次性线程，⛔ 不影响 tick ✓
    #     ② ⭐ **它只触发一次**（`_wait_escalated` / `_esc2` 两个一次性 flag）⇒ ⛔ 不累积线程 ✓
    #   ⚠ 本闸**当场抓到过它两版**（先是内联的 `send`、再是 `_notify_async`）⇒ ⭐ **它工作正常** ✓
    # ⭐ 2026-09-25 新增（W8 改单的产物）：把 `should_sell` 的逐股取数提举到 for 循环外之后，
    #   这里多了一次「循环内」的 `get_relative_strength` 调用 —— 本登记簿**当场把它报出来**（它工作正常）。
    #   判定 = **有界，可以留**，两条理由缺一不可：
    #     ① **单次有界**：外层是 `self._bounded_fetch(lambda _s=_syms: ..., "rel-strength-batch")`
    #        （调用方侧截止 15s，见 `_QUOTE_DEADLINE_S`）；
    #     ② **次数有界**：受 `if _rel_map is None:` 守卫 ⇒ **每 tick 每组合至多 1 次**，不是逐仓位重复。
    #   ⚠ **本条的边界**：登记簿只按「被调叶子」判候选，**看不出有没有包 `_bounded_fetch`**
    #     ⇒ 若将来有人把①的包裹去掉，本行**不会**变红，只会静默放行。改这里时请一并核包裹还在。
    #   ✅✅ **2026-09-30 —— 那个边界【已被单独一道闸补上**】（⚠ 只 append，⛔ 原文保留）：
    #     ⭐ `tests/test_should_sell_bounded_fetch_wrapper_is_intact.py` **断言「三样」同时在** ——
    #     ① `_bounded_fetch` 包裹在（⭐ **ast 判调用嵌套**，⛔ 不用字符串搜）② 守卫在
    #     （`_rel_map is None` / `_temp_taken`）③ **兜底值在**（`or {}` / `or "RANGING"`），
    #     ⚠ 并**反向**断言那两个值**真传进了** `should_sell`（⭐ 否则「只取不传」会让前三条全绿）。
    #     ⭐ **双向喂靶过**：拆掉 `or "RANGING"` ⇒ 红 `market_temperature` 那条；拆掉包裹 ⇒
    #     红 `rel_strength` 那条（⚠ 各自只红对应那条 ⇒ 语义级）✓ 已注册进 `.githooks/pre-commit` ✓
    #     ⇒ ⭐ 本段那句「**改这里时请一并核包裹还在**」现在**不用靠记性**了 ✓
    #   ⚠ 同一改动还引入了 `decider.get_market_temperature`（也已包 `_bounded_fetch`），但它**以引用形式**
    #     传入（`self._bounded_fetch(decider.get_market_temperature, ...)`）而非调用表达式
    #     ⇒ **普查看不见它**（`--loops` 只认调用点）。这是本登记簿的一条已知盲区，如实记下。
    #   ⚠⚠ 上面「有界」那两条理由**缺一不可，而且还有一个隐含前提**（独立复核 F2 挖出来的）：
    #     温度的兜底值必须是 `or "RANGING"`（= `get_market_temperature` 自己异常分支的返回值）。
    #     若漏掉它 ⇒ 超时给出 `None` ⇒ `should_sell` 视其为「没传」⇒ **回退逐仓位自取无界出网**
    #     ⇒ 恰好在要修的失败路径上**比改前更差**。⇒ **改这里时三样一起核**：
    #     ① `_bounded_fetch` 包裹在 ② 守卫（`_rel_map is None` / `_temp_taken`）在 ③ 兜底值在。
    ("trading_daemon.py", "get_relative_strength"),         # 有界：_bounded_fetch(15s) + 每 tick 至多 1 次（W8）
    ("trading_daemon.py", "_redeploy_cash"),                # 容器（其内 _get_current_price 有界）
    ("trading_daemon.py", "_tick"),                         # P3(非 P1): 体内网络词 0；它【是调用那些函数的那个循环】⇒ 按 P3 读，不是 P1 的假阳性
    ("trading_daemon.py", "get_stock_daily"),               # **真**：第 4 处，已修（_bounded_fetch）
    ("trading_daemon.py", "send"),                          # 有界：notify timeout=10 + per-symbol 冷却
    # ⚠⚠ 2026-09-25 订正（独立核验分片逐跳复算 + 本条由队长读过其 §0/证据段）：
    #   原注释写 `# FP: 体内无网络` —— **那是错的**。`should_sell` 走
    #   `get_relative_strength`（`SinaClient(cache_enabled=False)` ⇒ `_cache_get` 恒 None）
    #   → `get_stock_quotes` / `get_index_quotes` → `urlopen` / `_NO_PROXY_OPENER.open`
    #   ⇒ **真·未修**（总账 `W8`）。⚠ 它**必须留在 PINNED 里**（删了才会红）；
    #   要改的是**这条注释**，不是那个 tuple。
    #   ⚠ 判错它的机制：原判据写「体内无网络」，而这只对**直接函数体**成立、
    #   对**传递闭包**不成立 —— 正是 `_build_net_closure()` 当初要治的那个盲区在复发。
    ("trading_daemon.py", "should_sell"),                   # **真**：未修（总账 W8；原写 FP 是错的）
    # ⚠ 未量提示（2026-09-25）：下面两条的判词与上面**同形**（都是「体内无网络」/「读本地」式理由），
    #   可能落在**同一个盲区**里 —— 核验分片**没有逐条复核这 19 条注释** ⇒ ⛔ 别把它们当已核。
    ("trading_daemon.py", "take_snapshot"),                 # FP(P1): 两分支（sqlite3 INSERT OR REPLACE / SQLAlchemy refresh+SELECT）—— 本地 SQL，无出口
    #   ⭐ 2026-09-28 实测订正：原写 `# FP: 体内无网络` —— ⛔ 那对**传递闭包**不成立。
    #     判据：`python -X utf8 scripts/unbounded_call_census.py --loops` 逐字输出
    #     `src/agent/trading_daemon.py:1868 循环内调用 validate_buy_intent()（其函数体含网络出口）`
    #     ⇒ ⭐ **同 should_sell 那一类**（⚠ 上面那条 `未量提示` 点的就是这个盲区）。
    #     ⛔ **不改这个 tuple**（⚠ 删了才会红 —— 要改的是注释）。
    ("trading_daemon.py", "validate_buy_intent"),           # **真**：体内无网络（⚠ 2026-09-28 实测订正，原写 FP）
    ("dual_portfolio.py", "query"),                         # FP(P1): 调用点全是 s.query(SimPortfolio/SimPosition/SimDailySnapshot) —— SQLAlchemy 本地会话，无出口
    ("paper_broker.py", "_get_slippage_penalty"),           # FP(P1): 只调 get_config() + _get_base_slippage()（后者全文是 return 0.001/0.0005）—— 无出口
    ("web_server.py", "_check_minute_heartbeat"),           # 有界：仅交易时段 + 10 分钟去重
    ("web_server.py", "_extract_target_price"),             # 同 _miaoxiang_fetch（离线批）
    ("web_server.py", "get_stock_quotes"),                  # 调度线程（非 tick），且已 30s 超时
    ("web_server.py", "query"),                             # FP(P1): 调用点全是 s.query(SimPortfolio/SimPosition/SimDailySnapshot) —— SQLAlchemy 本地会话，无出口
    ("web_server.py", "research_news"),                     # 同 _miaoxiang_fetch（离线批）
    ("web_server.py", "smart_remember"),                    # 记忆写入（本地）
    ("web_server.py", "take_snapshot"),                     # 本地 SQLite 快照
    # ⭐ 2026-10-17 新增（**用户逐字授权**：「把 web_server.py :: run / :: send 两条按守卫自己的
    #   流程登记进 PINNED」，并要求注明来源与 as-of）。⚠ **来源 = `src/web_server.py` 的未提交改动**
    #   （as-of **2026-10-14 12:50**，静置 ~2.5 天）：它新增了调度循环所在的函数
    #   （`_run_mairui_pool_event`，`git show HEAD:src/web_server.py` 里**没有**它）
    #   ⇒ 把这个新循环推上 tick/调度可达面 ⇒ 叶子名 `run` / `send` **首次进入候选集**。
    #   ⚠ 判词按守卫自己的 **P1/P2/P3** 三问写（⛔ 不写「看着没事」），见下两条。
    ("web_server.py", "run"),    # FP(P1)：**裸名假阳性** —— `--loops` 报出的唯一位点是
                                 #   `:2253 subprocess.run([py,"-X","utf8","-m",module], …,
                                 #   timeout=1500)`；而叶子名 `run` 是**按裸名**在闭包里撞上了
                                 #   **仓内本地**的 `def run(...)`（如 `factor_researcher.py:683`，
                                 #   其函数体有 LLM 出口）⇒ **名不对物**（这正是本登记簿 docstring
                                 #   点名的「按裸函数名做传递闭包」假阳性形状）。
                                 #   ⚠ 即便改按「子进程内触网」读，它也有 `timeout=1500` 封顶 ⇒ **有界**。
    ("web_server.py", "send"),   # 真(P1) + 有界(P2)：唯一位点 `:2269 get_notifier().send(...)`
                                 #   ⇒ `src/utils/notify.py:136 def send` → `_post()`
                                 #   的 `urllib.request.urlopen(req, timeout=10/5)`
                                 #   （⚠ 我读的是 notify.py **它自己**，⛔ 不是转抄
                                 #   `trading_daemon.py :: send` 那条判词）⇒ **有界**。
                                 #   ⚠⚠ 与授权函里「裸名假阳性」的措辞**不同**：本条证据给的是
                                 #   「真 + 有界」（它真是通知的 webhook 出口）⇒ 措辞按证据写
                                 #   （准则 08 措辞强度=证据强度）。两条的**处置相同**：都留 PINNED。
}


def _tick_candidates(src_root: pathlib.Path | None = None) -> set[tuple[str, str]]:
    """用普查自己的机器算出 tick 路径候选集（**不重新实现一遍**）。

    `src_root` 可注入 ⇒ **自证时能指向一个临时目录喂真样本**（准则 10）。
    """
    spec = importlib.util.spec_from_file_location("ucc", CENSUS)
    ucc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ucc)

    parsed = []
    for f in sorted((src_root or (ROOT / "src")).rglob("*.py")):
        try:
            parsed.append((str(f).replace("\\", "/"),
                           ast.parse(f.read_text(encoding="utf-8", errors="replace"))))
        except SyntaxError:
            continue
    net = ucc._build_net_closure([ucc._collect_defs(t) for _, t in parsed])
    out: set[tuple[str, str]] = set()
    for rel, tree in parsed:
        if not any(t in rel for t in TICK_MODULES):
            continue
        w = ucc._LoopWalk(rel, net)
        w.visit(tree)
        for h in w.hits:
            out.add((pathlib.Path(rel).name, h["call"].rsplit(".", 1)[-1]))
    return out


def test_tick_path_network_candidates_do_not_grow():
    """候选集**不得增长**。新增一条 ⇒ 去判它是不是第五处 N13。"""
    got = _tick_candidates()
    new = got - PINNED
    assert not new, (
        "tick/调度路径上出现了**新的**网络调用候选：\n"
        + "\n".join(f"    {f} :: {leaf}" for f, leaf in sorted(new))
        + "\n  ⇒ 跑 `python scripts/unbounded_call_census.py --loops` 逐条判：\n"
          "     · 真的无界 ⇒ 用 `_bounded_fetch()` 包起来（见 N13）并建 N 号\n"
          "     · 假阳性   ⇒ 在总账里标 FP\n"
          "     判完更新本文件的 PINNED（并写清为什么可以留）。")


def test_registry_has_no_stale_entries():
    """反向：登记簿里**已经消失**的条目要清掉 —— 否则它会一直虚占着白名单。

    ⚠ 没有这条，PINNED 会单向累积：修好一处后条目还在，登记簿慢慢变成一份
      「曾经存在过」的清单，而不是「现在是什么」的清单（准则 13 的同族）。
    """
    got = _tick_candidates()
    stale = PINNED - got
    assert not stale, (
        f"登记簿里有 {len(stale)} 条**已经不在候选集里**（多因你把它改好了）：\n"
        + "\n".join(f"    {f} :: {leaf}" for f, leaf in sorted(stale))
        + "\n  ⇒ 从 PINNED 里删掉（若是修好的，顺便在总账里标 ✅）。")


# ⭐⭐ 2026-09-30（账本 `W7` 残端的【最后一条】）：**FP 型判词的「可推翻性」锁**。
#
#   ## 它补的是什么（⚠ 这是审计 D12 那条「无判据」的答案）
#
#   `W7` 的审计逐字问：「『做成机制』**无判据**（**什么算『能被推翻』？谁验？**）」
#   ⇒ ⭐ 本笔给的可判形式 = **一条判词「能被推翻」⇔ 能指出一个【会让它变红的输入】** ✓
#   ⚠ 而按这条量：3 处 tick 出口（`TICK_EGRESS_SITES`）＋ `should_sell` **已经有**这样的输入；
#   ⚠ **FP 型那些没有** —— ⭐ 它们的判词是「receiver 是本地会话 ⇒ 不出网」⇒
#     ⭐ **能让它变红的输入 = ① receiver 换成网络客户端 ② 首参不再是 `Sim*` 模型** ✓
#   ⇒ ⭐ 下面两张表把这两个输入**做成会红的** ✓
#
#   ⚠ **为什么要按【文件】列，⛔ 不全局判**：实测全仓 `.query(` **33 处里只有 17 处**是
#     `s.query(Sim*)`（其它是 `session.query(Stock)` / `miaoxiang_client` 自己的 `self.query` 等）
#     ⇒ ⚠ 全局判会**误伤** ⇒ ⭐ 按文件定位才准（同 `TICK_EGRESS_SITES` 的教训）✓
#   ⚠ **为什么这几条能做文件级**：实测 `paper_broker.py` 与 `frequency_engine.py`
#     **整个文件不 import 任何网络件** ⇒ ⭐ 那是**最强、最难腐烂**的一层 ✓
#     ⚠ 而 `dual_portfolio.py` **确实 import 了 `sina_client`** ⇒ ⛔ 它**不能**走文件级，
#     只能靠调用点级（⚠ 本表就是这么分的）✓

# 网络件的判据 = 模块名里出现这些片段（⚠ 显式列，⛔ 不用闭包）
_NET_PAT = ("sina", "requests", "urllib", "http", "akshare", "baostock", "miaoxiang",
            "tushare", "llm_client", "zhipu", "openai", "websocket", "aiohttp")

# 表①：**整个文件不 import 网络件**（⚠ 下界 ≥2）
NETWORK_FREE_FILES = (
    "src/simulation/paper_broker.py",
    "src/agent/frequency_engine.py",
)
# 表②：**该文件里每一处 `.query(` 的 receiver 都是本地会话 `s`、首参都是 `Sim*` 模型**
SESSION_QUERY_FILES = (
    "src/agent/frequency_engine.py",
    "src/simulation/dual_portfolio.py",
    "src/web_server.py",
)
MIN_QUERY_SITES = 14          # ⚠ 下界：三文件实测 3+2+9=14 ⇒ 塌了要看得出来


def _net_imports(src: str) -> list:
    """该文件 import 了哪些「网络件」（⚠ 顶层与函数内都算）。"""
    out = []
    try:
        t = ast.parse(src)
    except SyntaxError:
        return ["<syntax-error>"]
    for n in ast.walk(t):
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else (
            [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
        for m in mods:
            if any(p in m.lower() for p in _NET_PAT):
                out.append(m)
    return sorted(set(out))


def _query_sites(src: str) -> list:
    """`[(行, receiver名, 首参名)]` —— 该文件里每一处 `.query(`。"""
    out = []
    try:
        t = ast.parse(src)
    except SyntaxError:
        return out
    for n in ast.walk(t):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "query"):
            continue
        recv = n.func.value
        r = recv.id if isinstance(recv, ast.Name) else ast.dump(recv)[:20]
        a0 = n.args[0] if n.args else None
        a = a0.id if isinstance(a0, ast.Name) else (
            a0.attr if isinstance(a0, ast.Attribute) else None)
        out.append((n.lineno, r, a))
    return out


def test_fp_annotation_files_are_network_free():
    """表①：那几个文件**不该出现网络件** —— ⭐ 出现即说明判词的依据没了。"""
    assert len(NETWORK_FREE_FILES) >= 2, "⛔ 表塌了 ⇒ 本判据恒真"
    bad = []
    for rel in NETWORK_FREE_FILES:
        p = ROOT / rel
        if not p.exists():
            bad.append((rel, ["<文件不在>"]))
            continue
        ni = _net_imports(p.read_text(encoding="utf-8", errors="replace"))
        if ni:
            bad.append((rel, ni))
    assert not bad, (
        "⛔ 这些文件现在**有网络件**了 ⇒ ⭐ `PINNED` 里那几条『本地会话，无出口』判词的依据没了：\n"
        + "\n".join("    %s -> %s" % (r, n) for r, n in bad)
        + "\n  ⇒ ⭐ 这不一定是缺陷 —— ⚠ 但**那条判词必须重判**（本锁就是让它变红的那一个输入）")


def test_fp_annotation_query_sites_are_local_sessions():
    """表②：那几处 `.query(` 的 receiver 必须是本地会话、首参必须是 `Sim*` 模型。"""
    assert len(SESSION_QUERY_FILES) >= 3, "⛔ 表塌了 ⇒ 本判据恒真"
    tot, bad = 0, []
    for rel in SESSION_QUERY_FILES:
        p = ROOT / rel
        if not p.exists():
            bad.append((rel, 0, "<文件不在>", None))
            continue
        for ln, r, a in _query_sites(p.read_text(encoding="utf-8", errors="replace")):
            tot += 1
            if not (r == "s" and a and a.startswith("Sim")):
                bad.append((rel, ln, r, a))
    assert tot >= MIN_QUERY_SITES, (
        "⛔ 只找到 %d 处 `.query(`（下界 %d）⇒ 分母塌了、本判据变恒真" % (tot, MIN_QUERY_SITES))
    assert not bad, (
        "⛔ 这些 `.query(` 的 receiver/首参**不再是本地会话 + `Sim*` 模型**：\n"
        + "\n".join("    %s:%s  receiver=%s 首参=%s" % b for b in bad)
        + "\n  ⇒ ⭐ `PINNED` 里那些『SQLAlchemy 本地会话，无出口』的判词**必须重判**\n"
          "     （⚠ 若 receiver 换成了网络客户端，那它就从『假阳性』变成了**真出口**）")


# ⭐⭐ 2026-09-30（补 `W7` 收口时记下的那条**覆盖面限度**）：**函数级【调用闭包】锁**。
#
#   ⚠ 前两张表用的是【文件级】—— 那要求**整个文件**不 import 网络件。
#     而 `take_snapshot`（`portfolio.py`）与 `smart_remember`（`memory.py`）**所在的文件本身
#     就有网络件**（`memory.py:28` 的 `llm_client` · `:1050` 的 `sina_client`）
#     ⇒ ⛔ **文件级对它们不适用** ⇒ ⭐ 正确的粒度是**函数（及其调用闭包）** ✓
#
#   ⭐ 而**闭包内要分【两类出口】**（⚠ 这是本锁的关键）：
#     · **数据出口**（`sina`/`akshare`/`requests`/… ）⇒ ⭐ **必须为 0**（出现即真出网）
#     · **加载型出口**（`SentenceTransformer`）⇒ ⚠ **允许，但当且仅当**那个模块**显式设了
#       `HF_HUB_OFFLINE`**（⚠ `memory.py:35-36` 逐字就有）⇒ ⭐ 本条让「**有人把那两行删掉**」**会红** ✓
#       ⚠ 这条正是本笔收口时**如实标的那条未覆盖** —— 现在补上了 ✓
FUNCTION_CLOSURE_TARGETS = (
    ("src/simulation/portfolio.py", "take_snapshot"),
    ("src/agent/memory.py", "smart_remember"),
)
# 数据出口：出现即判「闭包内有真出网」
# ⚠⚠ **两类都要收**（⭐ 本条由自证当场抓到过：第一版只收了【客户端名】，而
#   `sc.get_stock_quotes(...)` 这种**方法名**才是实际写出来的形状 ⇒ 判据当时**恒真**）：
#   · **客户端/库名**：`SinaClient` / `akshare` / `requests` / `urlopen` …
#   · ⭐ **取数方法名**：`get_stock_quotes` / `get_stock_daily` / `get_index_quotes` / …
_DATA_EGRESS_PAT = ("sina", "akshare", "baostock", "requests", "urllib", "miaoxiang",
                    "tushare", "http", "websocket", "aiohttp",
                    "get_stock_quotes", "get_stock_daily", "get_index_quotes",
                    "get_relative_strength", "get_flow", "urlopen", "collect_snapshot",
                    "get_valuation_history", "_miaoxiang_fetch")
# 加载型出口：允许，但要有离线开关兜着
_LOADER_EGRESS = ("SentenceTransformer",)
_OFFLINE_MARK = 'HF_HUB_OFFLINE'


def _func_closure(src: str, root: str, depth: int = 3):
    """`(本模块内闭包名集, 外部名集)` —— ⚠ 只跟【本模块内定义】的函数（⛔ 不用裸名全局闭包，它假阳性多）。"""
    t = ast.parse(src)
    funcs = {}
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.setdefault(n.name, n)
    seen, frontier, external = set(), {root}, set()
    for _ in range(depth):
        nxt = set()
        for name in frontier:
            f = funcs.get(name)
            if f is None:
                continue
            for n in ast.walk(f):
                if not isinstance(n, ast.Call):
                    continue
                a = n.func
                c = a.attr if isinstance(a, ast.Attribute) else (
                    a.id if isinstance(a, ast.Name) else "")
                if not c:
                    continue
                if c in funcs:
                    if c not in seen:
                        seen.add(c)
                        nxt.add(c)
                else:
                    external.add(c)
        frontier = nxt
    return seen, external


def test_function_closure_has_no_data_egress():
    """表③：那两个函数的**调用闭包**里不得出现【数据出口】。"""
    assert len(FUNCTION_CLOSURE_TARGETS) >= 2, "⛔ 表塌了 ⇒ 本判据恒真"
    bad = []
    for rel, fn in FUNCTION_CLOSURE_TARGETS:
        p = ROOT / rel
        if not p.exists():
            bad.append((rel, fn, ["<文件不在>"]))
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        seen, ext = _func_closure(src, fn)
        hit = sorted(x for x in (list(seen) + list(ext))
                     if any(k in x for k in _DATA_EGRESS_PAT))
        if hit:
            bad.append((rel, fn, hit))
    assert not bad, (
        "⛔ 这些函数的**调用闭包**里出现了【数据出口】⇒ `PINNED` 里那几条『本地』判词的依据没了：\n"
        + "\n".join("    %s :: %s -> %s" % b for b in bad)
        + "\n  ⇒ ⭐ 那两条判词**必须重判**（⚠ 本锁就是让它变红的那一个输入）")


def test_loader_egress_needs_an_offline_switch():
    """⭐ 加载型出口（`SentenceTransformer`）**允许，但必须被 `HF_HUB_OFFLINE` 兜着**。

    ⚠ 少了这条：`smart_remember` 的闭包里那个模型加载**没有界** ——
      而它所在模块 `memory.py:35-36` 的 `setdefault("HF_HUB_OFFLINE","1")` **就是那道界**。
    ⭐ 于是本锁的「推翻输入」= **有人把那两行删掉** ✓
    """
    bad = []
    for rel, fn in FUNCTION_CLOSURE_TARGETS:
        p = ROOT / rel
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8", errors="replace")
        seen, ext = _func_closure(src, fn)
        names = list(seen) + list(ext)
        if any(any(k in x for k in _LOADER_EGRESS) for x in names):
            if _OFFLINE_MARK not in src:
                bad.append((rel, fn))
    assert not bad, (
        "⛔ 这些函数的闭包里有【加载型出口】(`SentenceTransformer`)，**而所在模块没有 "
        + _OFFLINE_MARK + "** ⇒ ⭐ 那条加载**没有界**（会去网上下模型）：\n"
        + "\n".join("    %s :: %s" % b for b in bad)
        + "\n  ⇒ ⭐ 要么把 `os.environ.setdefault(\"" + _OFFLINE_MARK + "\", \"1\")` 加回去，"
          "要么把那次加载包进调用方侧的截止 ✓")


def test_function_closure_lock_can_go_red():
    """⭐ 自证：拿**已知会失败**的样本喂这两条判据。"""
    fake = ("def f():\n"
            "    x = sc.get_stock_quotes(['a'])\n")
    seen, ext = _func_closure(fake, "f")
    assert any(k in x for x in (list(seen) + list(ext)) for k in _DATA_EGRESS_PAT), \
        "⛔ 含数据出口的样本没被认出来 ⇒ 表③恒真"
    clean = "def g():\n    return 1\n"
    seen, ext = _func_closure(clean, "g")
    assert not any(k in x for x in (list(seen) + list(ext)) for k in _DATA_EGRESS_PAT), \
        "⛔ 干净样本被误判 ⇒ 表③会常红"


def test_fp_annotation_locks_can_go_red():
    """⭐ 自证（准则 10）：两张表各自的判据，拿**已知会失败**的样本喂一遍。"""
    """⭐ 自证（准则 10）：两张表各自的判据，拿**已知会失败**的样本喂一遍。"""
    # ① 文件级：喂一个 import 了网络件的假样本
    fake_net = "import urllib.request\nfrom src.data.sources.sina_client import SinaClient\n"
    assert _net_imports(fake_net), "⛔ 含网络件的样本没被认出来 ⇒ 表①的判据恒真"
    assert not _net_imports("import sqlite3\nfrom src.utils.config_loader import get_config\n"), \
        "⛔ 干净样本被误判成有网络件 ⇒ 表①会常红"
    # ② 调用点级：喂一个 receiver 不是 `s` 的假样本
    bad_q = "x = client.query(Stock).first()\n"
    sites = _query_sites(bad_q)
    assert sites and not (sites[0][1] == "s" and (sites[0][2] or "").startswith("Sim")), \
        "⛔ 非本地会话的 `.query(` 被判成合格 ⇒ 表②的判据恒真"
    good_q = "p = s.query(SimPortfolio).filter(SimPortfolio.name == n).first()\n"
    sites = _query_sites(good_q)
    assert sites and sites[0][1] == "s" and sites[0][2].startswith("Sim"), \
        "⛔ 合法调用被判成违规 ⇒ 表②会常红"


def test_the_check_itself_can_go_red():
    """自证：这份判据**不是恒真的** —— 喂一个"集合变大了"的已知坏样本。

    ⚠ 没有这条，"测试通过"可能只是因为集合永远等于 PINNED（判据恒真）。
    """
    got = _tick_candidates()
    fake = got | {("trading_daemon.py", "__a_new_unbounded_call__")}
    assert fake - PINNED, "自证失败：多塞一条假样本，差集却为空 ⇒ 判据恒真"
    # 且反向也要能翻：少一条必须被 stale 那条抓到
    fake2 = got - {next(iter(got))}
    assert PINNED - fake2, "自证失败：少一条却看不出 stale ⇒ 反向判据恒真"


def test_detector_sees_a_real_loop_nested_network_call(tmp_path):
    """**端到端**喂靶：往一个临时 src 里放一个"循环内发网络"的模块 ⇒ 探测器必须看见它。

    ⚠ 上面那条 `test_the_check_itself_can_go_red` 只证了**集合差逻辑**不空泛；
      本条证的是**探测器本身**会看见新的调用 —— 那才是准则 10 要的那一步
      （「拿已知坏样本喂**这个检查**」）。两条都要有。
    ⚠ 用 `tmp_path` 而不是往真 `src/` 里塞文件：**自证不得碰生产文件**。
    """
    pkg = tmp_path / "trading_daemon.py"          # 命中 TICK_MODULES 的文件名
    pkg.write_text(
        "import urllib.request\n"
        "def f(xs):\n"
        "    for x in xs:\n"
        "        urllib.request.urlopen('http://example.invalid')\n",   # 循环内无界网络
        encoding="utf-8")
    got = _tick_candidates(src_root=tmp_path)
    assert ("trading_daemon.py", "urlopen") in got, (
        f"探测器**没看见**临时 src 里那个循环内的 urlopen ⇒ 它对本类失明。看到的是 {got}")
    assert got - PINNED, "端到端坏样本没能落进「新增」差集 ⇒ 增长判据抓不住它"
