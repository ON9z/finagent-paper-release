# -*- coding: utf-8 -*-
r"""闸：`_execute_trading_cycle` 里那次取指数日线（ADX 用）**必须包在 `_bounded_fetch` 里**。

## 为什么有它（⚠ 这一处是【人读】查出来的，⛔ 不是普查查出来的）

账本 `W7` 的「那 20 条判词逐条人读复核」（2026-09-30）查出：
`src/agent/trading_daemon.py` 的 `idx = sc_idx.get_stock_daily("000001", …)` 原来**裸调** ⇒
它是本文件「**tick 线程上的同步无界网络调用**」的第 **5** 处。

⚠ **两样东西都看不见它**，所以它活了这么久：
- **普查看不见**：`scripts/unbounded_call_census.py --loops` **只标循环内**的调用，
  而这一处**不在任何循环里** ⇒ ⭐ 「**没红 ≠ tick 路径干净**」（记忆
  `finagent-tick-path-unbounded-network` 自己就写着这句）。
- **注释也提醒不了**：`_bounded_fetch` 的 docstring 自己列了「本文件已经出现**四次**」，
  而它列的「第 4 处」是 `signals[:3]` 那条 **`chart_math`** 路径 ⇒ ⭐ **注释会数错，判据不会**。

⚠ **为什么包一层是安全的**：下游紧接着就是 `if idx is not None and len(idx) >= 14:`
⇒ ⭐ **拿不到（`_bounded_fetch` 超时/触顶都返回 `None`）本来就是被容忍的状态**。

⚠ 只读源码；⛔ 不起 daemon、⛔ 不碰库、⛔ 不碰网络。
"""
from __future__ import annotations

import ast
import pathlib

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "agent" / "trading_daemon.py"


def _is_wrapped(src: str) -> bool:
    """⭐ 那个**取 `000001` 日线**的调用，是否落在某个 `self._bounded_fetch(...)` 的**内部**。

    ⚠ 用 `ast` 判**调用嵌套**，⛔ 不用字符串搜 —— 字符串搜索分不清「包在里面」与「写在旁边」。
    """
    tree = ast.parse(src)
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if not (isinstance(f, ast.Attribute) and f.attr == "_bounded_fetch"):
            continue
        for sub in ast.walk(n):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute) \
                    and sub.func.attr == "get_stock_daily" \
                    and sub.args and isinstance(sub.args[0], ast.Constant) \
                    and sub.args[0].value == "000001":
                return True
    return False


def _tree_src() -> str:
    return SRC.read_text(encoding="utf-8")


def test_index_daily_fetch_is_wrapped():
    """核心：那次取指数日线必须在 `_bounded_fetch` 内。"""
    assert _is_wrapped(_tree_src()), (
        "⛔ `sc_idx.get_stock_daily(\"000001\", …)` **不在** `self._bounded_fetch(...)` 里了 ⇒\n"
        "   ⭐ tick 线程上又出现了一次**无界**网络调用（第 5 处的回归）\n"
        "   ⚠ 它不在循环里 ⇒ **普查不会报它**；⚠ 它也不在任何注释的清单里 ⇒ **注释也不会报它**")


def test_downstream_still_tolerates_none():
    """⭐ **反向**：包了一层之后，下游必须**仍然容忍 `None`**（⛔ 否则会从「卡住」变成「报错」）。"""
    src = _tree_src()
    assert "if idx is not None and len(idx) >= 14:" in src, (
        "⛔ 下游那个 `None` 容忍判据不见了 ⇒ ⭐ `_bounded_fetch` 超时返回的 `None` 会**往下传**\n"
        "   （⚠ 本闸的前提就是「拿不到本来就被容忍」—— 前提没了，包一层就不再安全）")


# ⭐⭐ 2026-09-30（账本 `W7` 的「循环外」出网普查）：**把这一处扩成一张表**。
#   ⚠ 普查（`--loops`）**看不见循环外**的调用 ⇒ 已查出的这三处**只能靠人读 + 判据**守住。
#   ⭐ 每行 = (所在函数, 被调叶子)。判据 = 该调用**必须落在 `self._bounded_fetch(...)` 内部**。
#   ⚠ 为什么不按「叶子名」全局判：同一个叶子（如 `get_stock_quotes`）在本文件**多处**出现，
#     有些**本来就有别的界**（循环 + 冷却）⇒ ⭐ 按「函数 + 叶子」定位**才不误伤**。
TICK_EGRESS_SITES = (
    ("_execute_trading_cycle", "get_stock_daily"),        # ADX 取指数日线（第 5 处）
    ("_force_liquidate_hunter", "get_stock_quotes"),      # 尾盘强平取价（第 6 处）
    ("_ai_analyze", "get_index_quotes"),                  # regime 判定取指数（第 7 处）
    # ⭐⭐ 2026-09-30 晚：按 DeepSeek 那条四项判据（主循环线程 ∧ 可能真实出网 ∧ 无硬超时保证 ∧
    #   卡住会阻心跳）逐条核完 ⇒ **又查出四处**，而 ⭐ **同类里 `_check_all_stop_loss` 早已包了**
    #   （`_bounded_fetch(…, "stop-loss-quotes")`）⇒ ⚠ 这四处是**被漏掉的**（准则 17「半个修复」）。
    #   ⭐ 四处**下游全都容忍拿不到** ⇒ 包一层不引入新失败模式 ✓
    ("_collect_core_minute", "get_stock_quotes"),         # 核心股分钟采集取价（第 8 处）
    ("_check_overnight_gap", "get_stock_quotes"),         # 隔夜跳空止损取价（第 9 处，← _tick）
    ("_check_t3_exit", "get_stock_quotes"),               # T+3 退出取价（第 10 处）
    ("_check_stop_loss", "get_stock_quotes"),             # ⚠ legacy 但仍可调（第 11 处）
)


def _wrapped_pairs(src: str) -> set:
    """`{(所在函数, 被调叶子)}` —— ⭐ 落在某个 `self._bounded_fetch(...)` **内部**的那些调用。"""
    tree = ast.parse(src)
    out = set()
    # 先建 父→子 图（ast 不提供 parent）
    parents: dict = {}
    for par in ast.walk(tree):
        for ch in ast.iter_child_nodes(par):
            parents[ch] = par
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr == "_bounded_fetch"):
            continue
        for sub in ast.walk(n):
            if not (isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute)):
                continue
            leaf = sub.func.attr
            cur, fn, hops = sub, None, 0
            while cur in parents and hops < 60:
                cur = parents[cur]
                hops += 1
                if fn is None and isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fn = cur.name
            out.add((fn, leaf))
    return out


def test_tick_egress_sites_are_wrapped():
    """⭐ 那张表里的每一处，都必须在 `_bounded_fetch` 内（⚠ 且**下界**：表不能变空）。"""
    assert len(TICK_EGRESS_SITES) >= 7, "⛔ 表塌了（下界 7）⇒ 本判据恒真"
    got = _wrapped_pairs(_tree_src())
    missing = [p for p in TICK_EGRESS_SITES if p not in got]
    assert not missing, (
        "⛔ 这些 tick 出网调用**不在** `_bounded_fetch` 内了:\n"
        + "\n".join("    %s :: %s" % p for p in missing)
        + "\n  ⇒ ⭐ 它们都**不在循环里** ⇒ **普查看不见它们**（`--loops` 只标循环内的）\n"
          "  ⇒ 这一道锁是目前**唯一**会红的东西")


def test_wrapped_pairs_check_can_go_red():
    """⭐ 自证：拿一个**没包**的样本喂同一条谓词。"""
    bad = (
        "class D:\n"
        "    def _ai_analyze(self, quotes):\n"
        "        idx = sc.get_index_quotes(['000001'])\n"
        "        return idx\n"
    )
    assert ("_ai_analyze", "get_index_quotes") not in _wrapped_pairs(bad), \
        "⛔ 裸调样本被判成「已包」⇒ 本判据恒真"
    good = bad.replace("        idx = sc.get_index_quotes(['000001'])",
                       "        idx = self._bounded_fetch(\n"
                       "            lambda: sc.get_index_quotes(['000001']), 'x')")
    assert ("_ai_analyze", "get_index_quotes") in _wrapped_pairs(good), \
        "⛔ 包起来之后仍判成「没包」⇒ 判据对正确形状失明"


def test_the_check_itself_can_go_red():
    """⭐ 自证（准则 10）：拿一个**已知会失败**的样本喂同一条谓词。

    ⚠ 少了这条：`_is_wrapped` 若恒返回 True，上面那条判据就是**恒真**的。
    """
    bad = (
        "class D:\n"
        "    def _execute_trading_cycle(self):\n"
        "        sc_idx = SinaClient()\n"
        "        idx = sc_idx.get_stock_daily('000001', '20260101', '20260131')\n"
        "        if idx is not None and len(idx) >= 14:\n"
        "            pass\n"
    )
    assert not _is_wrapped(bad), "⛔ 裸调样本被判成「已包」⇒ 本判据恒真"
    # 反向：把它包起来之后必须变 True（⚠ 两向都喂，才叫自证）
    good = bad.replace(
        "idx = sc_idx.get_stock_daily('000001', '20260101', '20260131')",
        "idx = self._bounded_fetch(\n"
        "    lambda: sc_idx.get_stock_daily('000001', '20260101', '20260131'), 'adx')")
    assert _is_wrapped(good), "⛔ 包起来之后仍判成「没包」⇒ 判据对正确形状失明"
