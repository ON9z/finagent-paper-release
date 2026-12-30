# -*- coding: utf-8 -*-
"""因子 → 面板列映射（研究翼 R0b）。

回测一条假设只需要它**声明**的输入列 + 回测引擎自身要读的价格核心列。本模块把
``factor_library.FACTORS[name]["inputs"]`` 翻成 ``FactorBacktester(columns=...)`` 的参数。

契约：

    required_columns_for_factor(name: str) -> set[str]
    required_columns_for_spec(spec: dict) -> set[str]

- ``required_columns_for_factor`` = 该因子的 ``inputs`` 集合（**不含**价格核心列）。
- ``required_columns_for_spec`` = 组合分量的 ``inputs`` 并集 ∪ :data:`PRICE_CORE_COLUMNS`；
  单因子 spec 同样并上价格核心列（回测引擎要 open/close/amount/total_mv/volume 等）。
- 未知因子 / 未知输入 ⇒ ``UnsupportedColumn``
  （⛔ 不静默退回全量面板；静默退回 = 每晚 MEMCAP 失败原样复发）。

⚠ **本模块必须能在未应用列裁剪补丁的 HEAD 上直接 import**
  （见 ``docs/patches/research-column-pruning.md``）。因此：
  - 价格核心列与可产出列都在本文件里从 ``factor_library.raw_columns()`` 推导/声明，
    ⛔ 不从工作区新增的 ``factor_backtester.FAMILY_OUTPUTS`` import；
  - ``UnsupportedColumn`` 优先复用 ``src.research.panel.UnsupportedColumn``；若 panel 自己
    在 clean HEAD 上 import 失败（它 import 了**未跟踪**的 ``src.agent.finance_pit_factors``），
    则用同名的 ValueError 子类兜底，保证本模块仍可 import。工作区（panel 可 import）里
    两者是**同一个类**。
"""
from __future__ import annotations

from src.agent import factor_library as fl

try:  # 正常路径：与 panel 共用同一个异常类
    from src.research.panel import UnsupportedColumn
except ImportError:  # pragma: no cover - clean HEAD without the untracked finance_pit_factors
    class UnsupportedColumn(ValueError):  # type: ignore[no-redef]
        """clean HEAD 上 panel 自身不可 import 时的兜底（同一语义）。"""

__all__ = [
    "PRICE_CORE_COLUMNS",
    "UnsupportedColumn",
    "required_columns_for_factor",
    "required_columns_for_spec",
]

# 回测引擎**自身**要读的列（与工作区版 `factor_backtester.PRICE_CORE_COLUMNS` 同一集合）：
# open/close/pre_close/change_pct（对齐+可卖出场+可买性）、volume/amount（数据契约 U1 + 成本）、
# total_mv（中性化/缺失审计）、close_nom（数据契约 U1 的 ref 与 U3 —— 缺它会让裁剪臂的
# data_contract 静默变弱，Fix round 2 · F2）。它们是**引擎**的需求，与因子 inputs 无关。
PRICE_CORE_COLUMNS: frozenset[str] = frozenset({
    "open", "close", "pre_close", "change_pct", "volume", "amount", "total_mv",
    "close_nom",
})

# Minor：cross-module 相等断言。工作区版 backtester 导出同名集合时二者必须逐元素相同
# （两份手写清单会漂移）；clean HEAD 上 backtester 没有这个名字 ⇒ 跳过断言、仍可 import。
try:  # pragma: no cover - branch depends on whether the working-tree patch is applied
    from src.agent.factor_backtester import PRICE_CORE_COLUMNS as _BT_PRICE_CORE
except ImportError:
    _BT_PRICE_CORE = None
if _BT_PRICE_CORE is not None:
    assert set(PRICE_CORE_COLUMNS) == set(_BT_PRICE_CORE), (
        "inputs.PRICE_CORE_COLUMNS 与 factor_backtester.PRICE_CORE_COLUMNS 不一致: "
        f"{sorted(set(PRICE_CORE_COLUMNS) ^ set(_BT_PRICE_CORE))}")

# 权威列名来自 factor_library（HEAD 上就有）；holder_change 是注册输入但不在 raw_columns()。
_SUPPORTED_COLUMNS = {r["name"] for r in fl.raw_columns()} | {"holder_change"}


def _inputs_of(name: str) -> list[str]:
    """校验因子名并返回其声明的输入列（原样，不补核心列）。"""
    if not isinstance(name, str):
        raise UnsupportedColumn(f"因子名须为 str，得到 {type(name)!r}: {name!r}")
    spec = fl.FACTORS.get(name)
    if spec is None:
        raise UnsupportedColumn(
            f"未知因子 {name!r}；可用: {sorted(fl.FACTORS)}（⛔ 不静默退回全量面板）")
    inputs = list(spec.get("inputs") or [])
    if not inputs:
        # 没有声明输入 = 本模块无法证明它只读哪些列 ⇒ 拒绝猜（⛔ 不退回全量）。
        raise UnsupportedColumn(f"因子 {name!r} 未声明 inputs ⇒ 无法列裁剪")
    missing = [c for c in inputs if c not in _SUPPORTED_COLUMNS]
    if missing:
        raise UnsupportedColumn(
            f"因子 {name!r} 的输入 {missing} 不在 factor_library.raw_columns() ∪ "
            "{holder_change} 里；⛔ 不静默少列，也不退回全量面板")
    return inputs


def required_columns_for_factor(name: str) -> set[str]:
    """单因子所需的面板列（= ``FACTORS[name]["inputs"]``）。"""
    return set(_inputs_of(name))


def _component_factor(comp) -> str:
    if not isinstance(comp, dict):
        raise UnsupportedColumn(
            f"组合分量须为 dict，得到 {type(comp).__name__}: {comp!r}")
    name = comp.get("factor")
    if not name:
        raise UnsupportedColumn(f"组合分量缺 factor 字段: {comp!r}")
    return name


def required_columns_for_spec(spec: dict) -> set[str]:
    """一条假设（单因子或组合）所需的列 = 分量输入并集 ∪ PRICE_CORE_COLUMNS。

    ``spec`` 的形状与 ``factor_researcher._backtest_one`` 的内存合同一致：
    单因子 ``{"factor": name, "params": {...}}``；组合
    ``{"components": [{"factor": name, ...}, ...], "weights": [...]}``。
    """
    if not isinstance(spec, dict):
        raise UnsupportedColumn(f"spec 须为 dict，得到 {type(spec).__name__}: {spec!r}")
    comps = spec.get("components")
    if comps:
        if not isinstance(comps, list):
            raise UnsupportedColumn(
                f"components 须为 list[dict]（内存合同），得到 {type(comps).__name__}")
        needed: set[str] = set()
        for comp in comps:
            needed |= required_columns_for_factor(_component_factor(comp))
        return needed | set(PRICE_CORE_COLUMNS)
    name = spec.get("factor")
    if not name:
        raise UnsupportedColumn(f"spec 既无 components 也无 factor: {spec!r}")
    return required_columns_for_factor(name) | set(PRICE_CORE_COLUMNS)
