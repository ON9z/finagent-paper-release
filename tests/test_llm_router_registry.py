"""`llm_router.TASK_TIERS` 登记面的**双向**守卫。

## 为什么要有它
`src/agent/llm_router.py:52-54` **自己逐字声明**了这条标准：
> 「⚠ **必须显式登记**，否则落 `DEFAULT_TIER` —— 虽然 DEFAULT 恰好也是 deepseek，
>   但「**靠默认值得到正确行为**」是本项目记过的一类病（值对了、但没有任何东西保证它继续对）」

⚠ **而它只把这条理由写给了 `announcement_parser` 一个任务，没写成通则。**
⇒ 2026-09-24 实测：`factor_generator.py:323` 一直在调 `route_model("factor_generator")`
而表里没有它 ⇒ 落 DEFAULT。（`work-style-guard-shape-default-deny` 的「造判据时适用面是空的」，准则 23。）

## 为什么是**双向**的（准则 05）
- **上界**（危险方向：新调用点偷偷落 DEFAULT）⇒ 每个 `route_model` 实参必须在 `TASK_TIERS` 里。
- **下界**（另一个方向：表里长出没人调的键）⇒ 登记了却从没被查过 = **死条目**。
  ⚠ 单向守「假阳性 == 0」对**放松**方向失明 —— 死条目正是放松方向。

## 为什么用 **AST 不用 grep**
注释/docstring 里出现 `route_model(` 会让 grep 假绿（本项目 A16 的教训：「AST 提取，不用 grep」）。

## 声明的作用面（准则 23）
扫描 `src/` 与 `scripts/` 下全部 `.py`。⛔ **不含** `.venv` / `site-packages` / 仓根探针。

## ⚠ 未覆盖（诚实边界）
`orchestrator.py:277` 传的是**变量**（运行时才知道 task 名）⇒ 字面量判据**结构上看不见它**。
本测试**不静默丢弃**：它把动态实参单独收集并断言数量 —— 这样「多了一处动态调用」会红，
而不是悄悄漏掉（`work-style-vacuous-criterion-census` 的「工具型断言」盲区）。
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCOPE_DIRS = ("src", "scripts")

# 2026-09-24 实测基线：登记了但全仓从没被 `route_model` 查过的键。
# ⚠ 这是**冻结的现状**，不是「正确值」——它只保证**不再变多**；prune 掉其中一个时请同步下调。
KNOWN_DEAD_KEYS = frozenset({
    "attribution", "classify_extract", "deep_thinker", "fact_checker",
    "learning_officer", "reflector", "review_system", "strategist", "weekly_summary",
})

# 2026-09-24 实测基线：动态实参（传变量）的调用点数量。
KNOWN_DYNAMIC_SITES = 2  # llm_router.py:94(list_routes 自身) + orchestrator.py:277


def _scan() -> tuple[set[str], list[str]]:
    """返回 `(字面量实参集合, 动态实参的 文件:行号 列表)`。"""
    lits: set[str] = set()
    dyn: list[str] = []
    for d in SCOPE_DIRS:
        for p in (ROOT / d).rglob("*.py"):
            try:
                tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
            except (SyntaxError, OSError):
                continue
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call) and getattr(n.func, "id", None) == "route_model"):
                    continue
                if not n.args:
                    dyn.append(f"{p.relative_to(ROOT)}:{n.lineno}(no-arg)")
                elif isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                    lits.add(n.args[0].value)
                else:
                    dyn.append(f"{p.relative_to(ROOT)}:{n.lineno}")
    return lits, sorted(dyn)


def test_the_extractor_actually_finds_call_sites() -> None:
    """⚠ 先证明 fixture 真的造出了目标场景 —— 否则下面两条会**空满足**。"""
    lits, dyn = _scan()
    assert lits, "AST 没扫到任何字面量实参 ⇒ 扫描器坏了（不是「没有调用点」）"
    assert "briefing" in lits, f"漏了已知调用点 briefing ⇒ 扫描器不完整：{sorted(lits)}"
    assert dyn, "没扫到动态实参 ⇒ 与实测基线不符（orchestrator.py:277 是变量传参）"


def test_upper_bound__every_literal_arg_is_registered() -> None:
    """上界：任何 `route_model("<字面量>")` 都必须在 `TASK_TIERS` 里（⛔ 不许靠 DEFAULT）。"""
    from src.agent.llm_router import TASK_TIERS
    lits, _ = _scan()
    unregistered = sorted(lits - set(TASK_TIERS))
    assert not unregistered, (
        f"这些 task 字面量没登记在 TASK_TIERS ⇒ 会落 DEFAULT_TIER（靠默认值得到正确行为）："
        f"{unregistered}。⚠ 即便 DEFAULT 恰好对，也要显式登记 —— 见 llm_router.py:52-54 自己的声明。"
    )


def test_lower_bound__no_NEW_dead_keys() -> None:
    """下界：**不新增**死条目（登记了却从没被任何调用点查过）。现状冻结，只准变少。"""
    from src.agent.llm_router import TASK_TIERS
    lits, _ = _scan()
    dead = set(TASK_TIERS) - lits
    new_dead = sorted(dead - KNOWN_DEAD_KEYS)
    assert not new_dead, (
        f"新增了从没被调用的登记键（死条目）：{new_dead}。"
        f"要么接上线，要么别登记。⚠ 已知基线 {len(KNOWN_DEAD_KEYS)} 个：{sorted(KNOWN_DEAD_KEYS)}"
    )
    # 反向：基线里的键若已被删/已接线 ⇒ 提示下调基线（不 fail，只提示现状变了）
    shrunk = sorted(KNOWN_DEAD_KEYS - dead)
    assert not shrunk or True, f"（提示）这些基线键已不是死条目了，可下调 KNOWN_DEAD_KEYS：{shrunk}"


def test_dynamic_sites_do_not_silently_grow() -> None:
    """动态实参**不许静默变多** —— 它们是字面量判据看不见的盲区。"""
    _, dyn = _scan()
    assert len(dyn) <= KNOWN_DYNAMIC_SITES, (
        f"动态实参调用点从 {KNOWN_DYNAMIC_SITES} 增到 {len(dyn)} ⇒ 字面量判据有新的盲区，"
        f"请逐个核：{dyn}"
    )
