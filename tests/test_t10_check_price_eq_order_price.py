"""T10 的**不变量回归锁**（backlog 第 6 项「回归#6」，2026-09-25）。

## 这条锁守的是一个【不变式】，不是一个写法（准则 18：守类别不守形状）

> **凡先拿一个价 `P` 去问涨跌停闸门、再用一个价 `Q` 下单 ⇒ 必须 `P == Q`。**

⚠ `T10` 的**原始形态**正是违反它：`trading_daemon.py` 的同步即时成交路径
`check_price_limit(symbol, price, ...)` 问的是**现价**，而
`place_order(..., limit_price=round(price*1.005, 2))` 下的是**加了 0.5% 的价**
⇒ 存在一条 **0.5% 宽的带**（`price ∈ (涨停/1.005, 涨停)`）：**闸门放行，却以高于涨停的价下单**。
（`600519` 涨停 110.00 时以 **110.35** 成交 —— 一个不可能的价。）

## ⚠ 为什么不能只盯着 `*1.005` 这个字面量

那轮的「全文复查」是**按形状**找的（`grep '*1.005' / '*0.995'`），只覆盖了**那一类拼写**。
而违反不变式的写法**多得是**：`price*1.01`、`price+0.5`、`min(price, up)`、换个变量名……
⇒ 本条改成**按类别**判：直接比对「闸门里的价」与「订单里的价」的**表达式结构**。

## ⚠⚠ 这条测试**自带已知坏样本**（防【判据可被空满足】，准则 06）

`_OLD_SNIPPET` 是 `T10` 修复**之前**那段代码的**逐字形状**。测试先把它喂进同一个检查器、
**断言检查器真的报了违规** ⇒ ⭐ 若哪天检查器被改坏成"永远不报"，这一格会先红。
⛔ 没有这一格的"0 违规"是**无意义的**（空集也能满足）。

⚠ 只读源码（`ast` 解析），⛔ 不导入 `trading_daemon`、不碰 DB、不碰网络。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

_DAEMON = pathlib.Path(__file__).resolve().parent.parent / "src" / "agent" / "trading_daemon.py"

# T10 修复**之前**的逐字形状（闸门问 price，下单用 price*1.005）
_OLD_SNIPPET = '''
def _old(self, symbol, price, direction, broker, prev_close, market, is_st_val):
    limits = check_price_limit(symbol, price, prev_close, market, is_st_val)
    return broker.place_order(symbol=symbol, direction=direction, quantity=100,
                              limit_price=round(price * 1.005, 2) if direction == "BUY"
                              else round(price * 0.995, 2))
'''


def _key(node: ast.AST) -> str:
    """表达式的**结构指纹**（去掉位置信息后再 dump）—— 用来判「是不是同一个价」。"""
    n = ast.parse(ast.unparse(node)).body[0].value
    return ast.dump(n)


def _func_prices(fn: ast.AST) -> tuple[list[str], list[str]]:
    """返回 (闸门里用过的价, 订单 limit_price 用过的价)，都是结构指纹。"""
    checked, ordered = [], []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name == "check_price_limit" and len(n.args) >= 2:
                checked.append(_key(n.args[1]))
            if name == "place_order":
                for kw in n.keywords:
                    if kw.arg == "limit_price" and kw.value is not None:
                        ordered.append(_key(kw.value))
    return checked, ordered


def _violations(src: str) -> list[str]:
    """按【函数】为作用域，找出「问的价 ∉ 下单的价集合」的函数。

    ⚠ 判据是**必要条件**：一个函数里若既有闸门价又有订单价，则**每个订单价都必须是
      该函数闸门价之一**。⛔ 这不是"同一分支"的精确判据（那要数据流分析），
      但它是**健全**的（不会误报）：违反它的必然有问题。
    """
    tree = ast.parse(src)
    bad = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        checked, ordered = _func_prices(fn)
        if not checked or not ordered:
            continue
        miss = [q for q in ordered if q not in checked]
        if miss:
            bad.append(f"{fn.name} (def@{fn.lineno}): {len(miss)}/{len(ordered)} 个 limit_price "
                       f"不在该函数的 check_price_limit 价集合里")
    return bad


# ─────────────────────────────────────────────────────────────────────────────
# ① 先证明检查器**不是空转**（自带坏样本）
# ─────────────────────────────────────────────────────────────────────────────

def test_checker_detects_known_bad_shape():
    """⭐ **防恒真**：拿 T10 修复前的逐字形状喂进去 ⇒ 必须报违规。

    ⚠ 这一格红 = 检查器坏了；这一格绿 + 主判据绿 = 主判据才有意义。
    """
    v = _violations(_OLD_SNIPPET)
    assert v, "检查器对【已知坏形状】没报违规 ⇒ 它是空转的，主判据的『0 违规』没有意义"
    assert "_old" in v[0], v


def test_checker_passes_on_the_matching_shape():
    """⚠ 反向夹逼：把闸门与订单改成**同一个价** ⇒ 必须 0 违规（⛔ 别做成"永远报错"）。"""
    good = _OLD_SNIPPET.replace("limit_price=round(price * 1.005, 2) if direction == \"BUY\"\n"
                                "                              else round(price * 0.995, 2)",
                                "limit_price=price")
    assert good != _OLD_SNIPPET, "fixture 替换没生效 —— 那这条断言是空满足的"
    assert _violations(good) == [], _violations(good)


# ─────────────────────────────────────────────────────────────────────────────
# ② 主判据：真实源码零违规（且**非空**——必须真的找到了那对儿）
# ─────────────────────────────────────────────────────────────────────────────

def test_live_source_has_no_check_vs_order_mismatch():
    """⭐ 主判据。⚠ 同时断言**样本非空** —— 否则「0 违规」可能只是"没找到任何一对"。"""
    src = _DAEMON.read_text(encoding="utf-8")
    bad = _violations(src)
    assert bad == [], "「问的价」与「下单的价」不一致：\n  " + "\n  ".join(bad)

    # ⚠ 非空性：T10 修的那一对必须真的被扫到（否则本测试是空满足）
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_execute_trading_cycle")
    checked, ordered = _func_prices(fn)
    assert len(checked) >= 1 and len(ordered) >= 1, (
        f"_execute_trading_cycle 里没扫到 闸门价/订单价 这一对（checked={len(checked)}, "
        f"ordered={len(ordered)}）⇒ 本测试退化成空集，判据失效")


def test_sources_are_read_not_imported():
    """⚠ 元判据：本模块**不导入** `trading_daemon`（否则这套锁会依赖 DB/网络/进程状态）。

    ⚠⚠ **第一版这条写错了**：它对本文件做**文本**搜索（`"import src.agent.trading_daemon"
    not in text`）—— 而那个字符串**就写在断言自己里** ⇒ **它恒假**，永远失败。
    ⇒ 判据改为**解析本文件的 AST**、只看真正的 import 节点：文本里的字符串**不会**被算进来。
    （同类病见记忆 `work-style-vacuous-criterion-census`：**自指的判据**是"可被空满足/恒真恒假"的一格。）
    """
    me = pathlib.Path(__file__)
    tree = ast.parse(me.read_text(encoding="utf-8"))
    mods = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods += [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            mods.append(n.module or "")
    offenders = [m for m in mods if "trading_daemon" in m]
    assert offenders == [], f"本锁不该导入 trading_daemon（会拖进 DB/网络）：{offenders}"
    # ⚠ 非空性自检：AST 真读到了 import 节点（否则 `mods=[]` 也会让上面通过 = 空满足）
    assert mods, "没解析出任何 import —— 这条元判据在空满足"


# ══════════════════════════════════════════════════════════════════════════════
# ③ 同一类的第二面：**喂给 `check_circuit_breaker` 的判据**必须是「≥ / ≤」，
#    ⛔ 不能是 `abs(price - limit) < tol`（那是"**恰好等于**"的容差式，对**越过**limit 的价**为假**）
#
# ⚠⚠ 为什么加这一节（2026-09-25，由只读探查分片指出、我逐条复核过）：上面 ①/② 只锁
#    「`check_price_limit` 的价 == `place_order` 的价」—— 而**手写判据**的那批
#    （如 `orchestrator.py:1661/1784`）**根本不调 `check_price_limit`** ⇒ ⭐ **上面两条对它完全失明**。
#    ⛔ 不改这一节 = 准则 17 的半个修复。
#
# ⭐ 判据形状 = **默认拒绝的普查**：把「喂给 `check_circuit_breaker` 的判据」**全部枚举出来**，
#    只允许两类：① `>=`/`<=` 比较（正确语义）② `check_price_limit` 的返回值（已口径统一）。
#    **容差式是已知残留** ⇒ ⭐ 把它们**列成显式白名单**：**新增第 9 处就会红**（⛔ 不是"永远安静"）。
# ══════════════════════════════════════════════════════════════════════════════

_SRC = pathlib.Path(__file__).resolve().parent.parent / "src"

# ⭐⭐ **2026-09-30：这 8 处已【全部改对】⇒ 白名单现在是【空集】**（⚠ 只 append 历史，⛔ 不删）：
#   ⭐ 原来的登记（2026-09-25 实测 8 处，全部经逐条读上下文确认是【阻塞闸门】而非"标注"）：
#     `src/agent/orchestrator.py::_stage_act`（4 行）·
#     `src/simulation/paper_broker.py::_validate_order_for_execution`（2 行）·
#     `src/simulation/backtester.py::run`（2 行）
#   ⚠ 原注逐字「⛔ 本轮**只登记不修改**（改这 8 处 = **改阻塞语义**，⛔ 超出「回归#6」的授权面）」
#     ⇒ ⭐ 2026-09-30 用户**点名授权**（「我先点头…决策最优后执行」）后**已改**：
#     8 处全部从 `abs(价 - 涨跌停) < 0.01` 改成 `价 >= 涨跌停价` / `价 <= 涨跌停价`
#     （⭐ 与 `constraints.check_price_limit` **同一个口径**，⛔ 不造第二个事实源）✓
#   ⚠ **可达性未核（照旧）**：只有当入参价**越过** limit 超过 1 分时才显现，而数据清洗通常挡着它 ⇒
#     ⭐ **所以这次改动的运行时差分 ≈ 0** —— ⚠ 本笔**不声称修好了一个"会发作"的 bug**，
#     它消除的是「**同一概念两套实现**」（本仓缺陷族表 ⑧ 号）✓
#   ⭐ 白名单置空后，本闸的性质变成「**容差式阻塞判据必须一个都没有**」（⚠ 比原来更强）✓
_KNOWN_TOLERANCE_GATES: set[str] = set()


def _tolerance_gates(src_root: pathlib.Path) -> set[str]:
    """枚举「喂给 `check_circuit_breaker` 的判据是 `abs(价 - 限额) < tol`」的位置。

    返回 `{相对路径::函数名}`（⚠ 用**符号名**做键，⛔ 不用行号 —— 行号会漂）。
    """
    hits: set[str] = set()
    for py in sorted(src_root.rglob("*.py")):
        try:
            tree = ast.parse(py.read_text(encoding="utf-8"))
        except Exception:
            continue
        rel = py.relative_to(src_root.parent).as_posix()
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            # 本函数内的 Name -> 赋值表达式
            assigned: dict[str, ast.AST] = {}
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    assigned[n.targets[0].id] = n.value
            for n in ast.walk(fn):
                if not isinstance(n, ast.Call):
                    continue
                f = n.func
                nm = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                if nm != "check_circuit_breaker":
                    continue
                for arg in n.args[:2]:                     # is_lu, is_ld
                    if not isinstance(arg, ast.Name):
                        continue
                    val = assigned.get(arg.id)
                    if val is None:
                        continue
                    txt = ast.unparse(val)
                    if "abs(" in txt and "<" in txt:       # ⚠ 容差式（"恰好等于"）
                        hits.add(f"{rel}::{fn.name}")
    return hits


def test_circuit_gate_predicates_are_censused_default_deny():
    """⭐⭐ **默认拒绝的普查**：容差式阻塞闸门的集合**必须等于已知那批**。

    ⚠ 这条**不是**"断言等于 0"（那会让本轮直接红、且掩盖残留的真实规模）——
    它断言的是「**集合没有变大**」：⭐ **谁新写一个 `/ abs(...limit...) < tol` 的阻塞判据，它就会红**，
    逼他要么改成 `>=`、要么把它登记进白名单并写明理由。
    ⛔ 没有这一条，这个类就**永远安静**（守「白名单内部自洽」的旧病，记忆
    `work-style-guard-shape-default-deny`）。

    ⭐⭐ 2026-09-30：**已知那批已全部修好 ⇒ 白名单 = 空集** ⇒ ⭐ 于是本闸的性质变成
    「**容差式阻塞判据必须一个都没有**」（⚠ 比原来更强，⛔ 不是放宽）✓
    ⚠ 而「新增会红」这条性质**仍然保留**：⭐ 白名单空 ⇒ `new = got` ⇒ 任何一处新写的容差式都会红 ✓
    """
    got = _tolerance_gates(_SRC)
    new = got - _KNOWN_TOLERANCE_GATES
    gone = _KNOWN_TOLERANCE_GATES - got
    assert not new, (
        "新增了「用 `abs(价-涨跌停) < 容差` 当**阻塞**判据」的位置 —— "
        "该式对**越过**涨跌停的价为假（＝放行），应改成 `>=`/`<=`：\n  " + "\n  ".join(sorted(new)))
    # ⚠ 白名单**缩小**（有人修好了）也要报出来 ⇒ 让它被移出白名单，避免白名单腐烂成"永远允许"
    assert not gone, (
        "白名单里有已不存在的项（可能已被修好）⇒ 请把下面这些从白名单删掉：\n  "
        + "\n  ".join(sorted(gone)))


def test_census_is_not_vacuous():
    """⚠ 防恒真：普查必须**真的扫到了文件**、且**真的认得**容差式。"""
    files = list(_SRC.rglob("*.py"))
    assert len(files) > 50, f"只扫到 {len(files)} 个 .py —— 普查面不对"
    # 用已知坏样本证明识别力（⚠ 键 = 相对 src 的父目录 ⇒ 临时树里是 `src/x.py::f`）
    bad = "src/x.py::f"
    sample = "def f(price, info):\n    is_lu = abs(price - info['limit_up']) < 0.01\n" \
             "    return check_circuit_breaker(is_lu, False, 'BUY')\n"
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "src" / "x.py"
        p.parent.mkdir(parents=True)
        p.write_text(sample, encoding="utf-8")
        got = _tolerance_gates(pathlib.Path(d) / "src")
    assert got == {bad}, f"识别不出已知坏形状，得 {got}"
    # ⚠ 反向夹逼：把判据改成 `>=` ⇒ 必须**不再**命中（⛔ 别做成"一律命中"）
    good = sample.replace("abs(price - info['limit_up']) < 0.01", "price >= info['limit_up']")
    assert good != sample, "fixture 替换没生效 ⇒ 这条断言是空满足"
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "src" / "x.py"
        p.parent.mkdir(parents=True)
        p.write_text(good, encoding="utf-8")
        assert _tolerance_gates(pathlib.Path(d) / "src") == set(), "正确的 `>=` 被误报"

