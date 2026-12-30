# -*- coding: utf-8 -*-
"""研究翼 R3 — **独立研究审计**（critic）：泄漏复跑 / 字段审计 / 实验审计。

本模块是**函数式**的（⛔ 不持有连接、⛔ 不写台账、⛔ 不持有封存租约）。三件事：

1. :func:`leak_replay` —— 把 ``t0`` 之后的**所有**数据扰动一遍，重算 ``t0`` 之前的
   分数矩阵，与原始逐格比较。任何一格变化 ⇒ 打分函数读到了未来。
2. :func:`audit_spec_fields` —— 逐字段的**声明审计**（不看实现，只看 spec 自己怎么写）。
   实现层的因果性由 ``strategy_engine`` / ``walk_forward`` 保证；这里只抓
   「声明本身就允许未来」的那些字段（``fill=same_close``、``signal_lag_days=0``、
   把表达式塞进 ``score`` …）。
3. :func:`audit_experiment` —— 台账一行 + 协议 → :class:`AuditVerdict` 形状的 dict。
   自带五条自洽检查（verdict vs 闸、pbo/dsr 缺失、机制、覆盖率、族试次数）与
   同族矛盾检测；并**显式列出**不可判定项（``unknowns``）。

## 口径（写死，⛔ 不从 thresholds 读）

- 覆盖率地板 :data:`COVERAGE_FLOOR` = ``0.20`` —— 与 :data:`src.research.walk_forward.COVERAGE_MIN`
  同值；测试 ``test_coverage_floor_matches_walk_forward`` 双向夹逼，防两处漂移。
  ⚠ **不**从 ``protocol["thresholds"]`` 读：R1 的协议登记**拒绝未知键**，
  ``audit_coverage_floor`` 这类键根本登记不进去。
- ``ok = 没有 severity=="high" 的 finding``。``medium``/``low`` 只进报告，不改 rc。

## 与 R1/R2 的关系

只读 ``ledger.family_trial_count``；⛔ 不改协议/台账/封存。封存租约只在
``scripts/run_research_audit.py`` 里获取（见 progress.md 的 R3.1 ↔ R1.3 裁决）。
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any, Callable

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.research import ledger as ledger_mod

__all__ = [
    "COVERAGE_FLOOR",
    "KNOWN_UNKNOWNS",
    "audit_experiment",
    "audit_spec_fields",
    "leak_replay",
]

#: 逐项覆盖率地板（与 ``walk_forward.COVERAGE_MIN`` 同值，由测试锁死）。
COVERAGE_FLOOR = 0.20

#: 已知**不可判定**项的静态清单（本项目数据面的四个固定缺口）。
#: ⚠ 它们对任何 A 股研究实验都成立，所以 ``unknowns`` 不会为空；
#: 真正的「本次无法判定」还要按实际字段动态追加（见 :func:`audit_experiment`）。
KNOWN_UNKNOWNS: tuple[tuple[str, str], ...] = (
    ("industry_snapshot_no_pit",
     "industry 分类是当前快照（无 PIT）：历史窗口里某只股票当时属于哪个行业不可判定"),
    ("st_limited_pit",
     "ST 标记按当前名称口径（panel 的 limited_pit）：历史时点的 ST 状态不可完全判定"),
    ("valuation_baostock_hist_cutoff",
     "valuation_baostock_hist 数据截止 2026-09-23：此后的估值类结论不可判定"),
    ("industry_neutralization_current_class",
     "行业中性化使用当前分类：与历史时点分类可能不一致，中性化后的 alpha 不可完全判定"),
)

#: 泄漏复跑要扰动的列（逐条来自 brief）。
_PRICE_COLS = ("open", "high", "low", "close", "pre_close", "close_nom")
_VOLUME_COLS = ("volume", "amount")
_EVENT_COLS = (
    "inst_net", "insider_net", "block_wp", "block_amt", "block_inst_net",
    "holder_change", "main_net", "super_large", "large",
    "analyst_score", "analyst_tp", "upgrade", "downgrade",
)
#: 不参与扰动的结构键（比较时也用它们对齐）。
_KEY_COLS = ("date", "symbol", "code")

_SCORE_KEYS = ("terms", "winsor", "nan_policy", "code_hash", "entry")
_TERM_KEYS = ("factor", "params", "weight", "transform")
_REGIME_KEYS = ("index", "ma", "when", "action")
_RISK_KEYS = ("stop_loss_pct", "trailing_pct", "time_stop_days", "cash_floor")
_EXEC_KEYS = ("signal_lag_days", "fill", "lot")
_FILLS = ("next_open", "next_close")


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v: Any) -> bool:
    return _is_num(v) and math.isfinite(float(v))


def _finding(code: str, severity: str, note: str, field: str | None = None) -> dict:
    assert severity in ("high", "medium", "low")
    out: dict[str, Any] = {"code": code}
    if field is not None:
        out["field"] = field
    out["severity"] = severity
    out["note"] = note
    return out


def _as_mapping(value: Any, name: str) -> dict | None:
    """接受 dict / JSON 文本 / ``None``；其它类型 ⇒ ValueError（⛔ 不静默当空）。"""
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as e:
            raise ValueError(f"{name} 不是合法 JSON 文本：{e}") from e
        if not isinstance(parsed, dict):
            raise ValueError(f"{name} 须为 JSON object，得到 {type(parsed)!r}")
        return parsed
    raise ValueError(f"{name} 须为 dict 或 JSON 文本，得到 {type(value)!r}")


def _severity_rank(f: dict) -> int:
    return {"high": 0, "medium": 1, "low": 2}[f["severity"]]


# ── 1. 泄漏复跑 ─────────────────────────────────────────────────────────────
def _perturb(df: pd.DataFrame, ts: pd.Timestamp) -> tuple[pd.DataFrame, list[str]]:
    """``date > ts`` 的全部行整体扰动（⛔ 不改入参）。

    返回 ``(out, skipped_non_numeric)``。**非数值/布尔列无法做数值扰动**：
    如实跳过并上报列名，⛔ 不假装扰动过 —— 若打分函数读的是字符串列的「未来值」，
    这次复跑对它**没有检验力**，调用方必须知道这个盲区。
    """
    out = df.copy()
    dates = pd.to_datetime(out["date"])
    mask = dates > ts
    # 盲区列与「有没有行可扰动」无关：先扫出来，空扰动时也要上报。
    skipped = [str(col) for col in out.columns
               if col not in _KEY_COLS
               and (not pd.api.types.is_numeric_dtype(out[col])
                    or pd.api.types.is_bool_dtype(out[col]))]
    if not bool(mask.any()):
        return out, skipped
    skipped_set = set(skipped)
    for col in out.columns:
        if col in _KEY_COLS or str(col) in skipped_set:
            continue
        if col in _PRICE_COLS:
            factor = 1.01
        elif col in _VOLUME_COLS:
            factor = 1.37
        elif col in _EVENT_COLS:
            factor = None  # +1
        else:
            # 其余数值列也整体扰动（brief 的「整体扰动」）。
            factor = None
        # 统一成 float64 再写回：整数列乘 1.37 会被 pandas 截断/告警。
        out[col] = out[col].astype("float64")
        series = out.loc[mask, col]
        if factor is None:
            out.loc[mask, col] = series + 1.0
        else:
            out.loc[mask, col] = series * float(factor)
    return out, skipped


def leak_replay(df: pd.DataFrame, spec: dict, *, t0, perturb_after_t0: bool = True,
                score_fn: Callable[[pd.DataFrame, dict], pd.DataFrame] | None = None) -> dict:
    """扰动 ``t0`` 之后的数据，重算 ``t0`` 之前的分数矩阵并与原始逐格比较。

    Parameters
    ----------
    df : DataFrame
        长表面板（``date`` / ``symbol`` + 因子输入列）。
    spec : dict
        策略规格；原样交给 ``score_fn``。
    t0 : date | datetime | str
        比较边界（**含** ``t0`` 当天的行）。``date > t0`` 的行被扰动。
    perturb_after_t0 : bool
        ``False`` ⇒ 只做一次确定性复算（同一份数据），用于自证「复跑本身不改数」。
    score_fn : callable(df, spec) -> DataFrame
        默认 ``strategy_engine.compute_scores``；测试可注入一个读未来 ``close`` 的函数。

    Returns
    -------
    dict
        ``{"stable": bool|None, "changed_cells": int, "first_change": {...}|None,
        "t0": iso, "n_cells": int, "n_perturbed_rows": int,
        "reason": str|None, "perturbation_applied": bool,
        "skipped_non_numeric": [col, ...]}``

        ⚠ ``stable is None`` 表示**没有扰动任何行**（``t0 >= max(date)``）：
        这时 ``changed_cells == 0`` 是**空扰动**，⛔ 不是「无泄漏」。调用方必须按
        unknown / fail-closed 处理（``reason == "no_rows_perturbed"``）。
        ``perturb_after_t0=False`` 是**有意的确定性自检**，不走这条 None 分支。

        ⚠ ``skipped_non_numeric`` 列出**无法做数值扰动**的列（字符串/类别/布尔）。
        它们被如实跳过；若 ``score_fn`` 读了这些列的未来值，本次复跑对那条通路
        **没有检验力** —— 调用方必须把这个盲区带进结论，⛔ 不得当成已覆盖。

    Raises
    ------
    ValueError
        ``t0`` 之前的可比单元格为 0（⛔ 空比较不得报 ``stable=True``）。
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError(f"面板须为 DataFrame，得到 {type(df)!r}")
    missing = [c for c in ("date", "symbol") if c not in df.columns]
    if missing:
        raise ValueError(f"面板缺必需列 {missing}")
    ts = pd.Timestamp(t0)
    if score_fn is None:
        from src.research.strategy_engine import compute_scores  # 延迟 import
        score_fn = compute_scores

    dates_all = pd.to_datetime(df["date"])
    n_perturbed_rows = int((dates_all > ts).sum()) if perturb_after_t0 else 0
    base = score_fn(df, spec)
    if perturb_after_t0:
        other, skipped_non_numeric = _perturb(df, ts)
    else:
        other, skipped_non_numeric = df.copy(), []
    replay = score_fn(other, spec)
    if not isinstance(base, pd.DataFrame) or not isinstance(replay, pd.DataFrame):
        raise ValueError("score_fn 须返回 DataFrame（index=date, columns=symbol）")

    base.index = pd.DatetimeIndex(pd.to_datetime(base.index))
    replay.index = pd.DatetimeIndex(pd.to_datetime(replay.index))
    a_rows = base.loc[base.index <= ts]
    b_rows = replay.loc[replay.index <= ts]
    cols = a_rows.columns.intersection(b_rows.columns)
    idx = a_rows.index.intersection(b_rows.index)
    if len(cols) == 0 or len(idx) == 0:
        raise ValueError("t0 之前没有可比的 (date, symbol) 单元格；⛔ 空比较不得报 stable")

    a = a_rows.reindex(index=idx, columns=cols)
    b = b_rows.reindex(index=idx, columns=cols)
    equal = (a == b) | (a.isna() & b.isna())
    diff = ~equal.fillna(False)

    n_cells = int(a.size)
    changed_cells = int(diff.to_numpy().sum())
    first_change: dict | None = None
    if changed_cells:
        pos = np.argwhere(diff.to_numpy())
        i, j = int(pos[0][0]), int(pos[0][1])
        before, after = a.iat[i, j], b.iat[i, j]
        first_change = {
            "date": idx[i].isoformat(),
            "symbol": str(cols[j]),
            "before": None if pd.isna(before) else float(before),
            "after": None if pd.isna(after) else float(after),
        }
    # 「没跑」≠「通过」：t0 之后没有任何行被扰动 ⇒ 这次比较对读未来**不敏感**。
    vacuous = bool(perturb_after_t0 and n_perturbed_rows == 0)
    return {
        "stable": None if vacuous else (changed_cells == 0),
        "changed_cells": changed_cells,
        "first_change": first_change,
        "t0": ts.isoformat(),
        "n_cells": n_cells,
        "n_perturbed_rows": n_perturbed_rows,
        "reason": "no_rows_perturbed" if vacuous else None,
        "perturbation_applied": bool(perturb_after_t0),
        "skipped_non_numeric": skipped_non_numeric,
    }


# ── 2. 字段审计（声明层）────────────────────────────────────────────────────
def _is_sha256_hex(v: Any) -> bool:
    return (isinstance(v, str) and len(v) == 64
            and all(c in "0123456789abcdef" for c in v))


def _audit_score(score: Any, findings: list[dict]) -> None:
    if not isinstance(score, dict):
        findings.append(_finding(
            "score_missing", "high",
            f"score 须为 dict，得到 {type(score).__name__}；无法确认只用了已登记因子",
            field="score"))
        return
    extra = sorted(set(score) - set(_SCORE_KEYS))
    if extra:
        findings.append(_finding(
            "score_custom_code", "high",
            f"score 含未知键 {extra}：只允许已登记因子（terms/winsor/nan_policy）"
            "或 R4 的 code_hash 分支；⛔ 不接受未登记的表达式 / 钩子",
            field="score"))
    terms = score.get("terms")
    code_hash = score.get("code_hash")
    if code_hash is not None:
        # R4 的**受登记**代码分支（与 terms 互斥）。声明层无法证明因果性：
        # 由审计脚本的 leak_replay（+ 沙箱执行）负责；这里只核形状。
        if not _is_sha256_hex(code_hash):
            findings.append(_finding(
                "code_hash_invalid", "high",
                f"score.code_hash={code_hash!r} 须为 64 位小写十六进制 sha256",
                field="score.code_hash"))
        else:
            findings.append(_finding(
                "score_code_branch", "low",
                "score 是 R4 的 code 分支（code_hash 已登记）：因果性由审计脚本的 "
                "leak_replay / 沙箱执行检查，⛔ 本静态检查不重算代码",
                field="score.code_hash"))
        # R4 F3：``entry`` 只属于 code 分支，且已进规范化输出/canonical_hash
        # （同一登记哈希不能跑不同入口）。静态层只核形状；因果性仍由 leak_replay。
        entry = score.get("entry", "score")
        if (not isinstance(entry, str) or not entry.strip()
                or not entry.isidentifier()):
            findings.append(_finding(
                "score_entry_invalid", "high",
                f"score.entry={entry!r} 须为非空、合法的 Python 标识符",
                field="score.entry"))
        else:
            findings.append(_finding(
                "score_entry_registered", "low",
                f"score.entry={entry!r} 已进规范化输出 / canonical_hash ⇒ "
                "implemented_by.hash 覆盖入口选择，复跑用同一入口（⛔ 无需重算）",
                field="score.entry"))
        if terms is not None:
            if not isinstance(terms, list):
                findings.append(_finding(
                    "score_terms_invalid", "high",
                    f"score.terms 须为 list，得到 {type(terms).__name__}",
                    field="score.terms"))
            elif terms:
                findings.append(_finding(
                    "score_code_and_terms", "high",
                    "score.code_hash 与 score.terms 互斥：⛔ 不许把代码分支与命名因子"
                    "混在同一份 spec 里",
                    field="score"))
        return
    if "entry" in score:
        findings.append(_finding(
            "score_entry_without_code", "high",
            "score.entry 只对 code 分支（score.code_hash）有意义；term spec 出现 "
            "entry ⇒ 无法确认它是否改变了实现",
            field="score.entry"))
    if not isinstance(terms, list) or not terms:
        findings.append(_finding(
            "score_terms_missing", "high",
            "score.terms 须为非空 list；没有打分项就无法审计",
            field="score.terms"))
        return
    for i, term in enumerate(terms):
        path = f"score.terms[{i}]"
        if not isinstance(term, dict):
            findings.append(_finding(
                "score_term_invalid", "high", f"{path} 须为 dict", field=path))
            continue
        extra = sorted(set(term) - set(_TERM_KEYS))
        if extra:
            findings.append(_finding(
                "score_custom_code", "high",
                f"{path} 含未知键 {extra}：只允许 factor/params/weight/transform",
                field=path))
        name = term.get("factor")
        if not isinstance(name, str) or not name.strip():
            findings.append(_finding(
                "score_term_invalid", "high", f"{path}.factor 须为非空 str", field=path))
            continue
        if name not in fl.FACTORS:
            findings.append(_finding(
                "unregistered_factor", "high",
                f"{path}.factor={name!r} 不在 factor_library.FACTORS 中"
                f"（可用 {sorted(fl.FACTORS)}）⇒ 无法确认它没读未来",
                field=path))
            continue
        params = term.get("params", {})
        if isinstance(params, dict):
            declared = set(fl.FACTORS[name]["params"])
            unknown = sorted(set(params) - declared)
            if unknown:
                findings.append(_finding(
                    "score_term_unknown_param", "medium",
                    f"{path}.params 含因子 {name!r} 未声明的参数 {unknown}",
                    field=f"{path}.params"))
        elif params is not None:
            findings.append(_finding(
                "score_term_invalid", "medium", f"{path}.params 须为 dict", field=path))


def _execution_ok(spec: dict) -> tuple[bool, list[dict]]:
    """``execution`` 声明是否允许「t 日收盘后决策、t+lag 成交」。"""
    out: list[dict] = []
    execu = spec.get("execution")
    ok = True
    if not isinstance(execu, dict):
        out.append(_finding(
            "execution_missing", "high",
            "缺 execution 声明：成交时点不可判定（⛔ 不许默认当日成交）",
            field="execution"))
        return False, out
    fill = execu.get("fill")
    if not isinstance(fill, str) or fill not in _FILLS:
        out.append(_finding(
            "execution_fill_future", "high",
            f"execution.fill={fill!r} 不在 {list(_FILLS)}："
            "same_close 之类等于「t 日收盘决策、t 日收盘成交」⇒ 同bar 前视",
            field="execution.fill"))
        ok = False
    lag = execu.get("signal_lag_days")
    if not _is_int(lag) or int(lag) < 1:
        out.append(_finding(
            "signal_lag_future", "high",
            f"execution.signal_lag_days={lag!r} 须为 >=1 的整数："
            "0 或负数 ⇒ 信号当日成交，读到当日收盘之后的成交价",
            field="execution.signal_lag_days"))
        ok = False
    extra = sorted(set(execu) - set(_EXEC_KEYS))
    if extra:
        out.append(_finding(
            "execution_unknown_key", "medium",
            f"execution 含未知键 {extra}；它们不参与因果性判定",
            field="execution"))
    return ok, out


def audit_spec_fields(spec: dict) -> list[dict]:
    """静态检查 spec 的每个字段是否**可能声明**未来；返回 ``findings[]``。

    每条 finding：``{code, field, severity, note}``。``high`` = 声明本身允许前视；
    ``medium`` = 形状可疑 / 无法确认；``low`` = 静态口径说明（不否定该字段）。

    覆盖（逐条来自 brief）：

    - ``execution.fill`` 只能是 ``next_open``/``next_close``；``signal_lag_days < 1`` ⇒ high；
    - ``score`` 里禁止非 ``factor_library`` 的表达式/自定义代码；
    - ``regime.ma`` 的因果性由 engine 保证（只用 ``<=t`` 的收盘）；这里只查声明形状；
    - ``risk`` 的止损/移动止损声明为「t 日收盘判定、t+lag 成交」——由
      ``execution.signal_lag_days>=1`` 且 ``fill∈next_*`` 承载；否则 high；
    - ``universe``/``benchmark`` 是静态口径（无 PIT 成员快照）⇒ low note。
    """
    if not isinstance(spec, dict):
        return [_finding("spec_invalid", "high",
                         f"spec 须为 dict，得到 {type(spec).__name__}", field="<root>")]
    findings: list[dict] = []

    _, exec_findings = _execution_ok(spec)
    findings.extend(exec_findings)
    exec_ok = not any(f["severity"] == "high" for f in exec_findings)

    _audit_score(spec.get("score"), findings)

    # regime：声明检查（因果性在 engine 里）
    regime = spec.get("regime")
    if regime is not None:
        path = "regime"
        if not isinstance(regime, dict):
            findings.append(_finding(
                "regime_invalid", "medium", f"{path} 须为 null 或 dict", field=path))
        else:
            extra = sorted(set(regime) - set(_REGIME_KEYS))
            if extra:
                findings.append(_finding(
                    "regime_unknown_key", "medium",
                    f"{path} 含未知键 {extra}：⛔ 不接受 shift / lookback 之类"
                    "会改变因果窗口的旋钮（MA 只允许 engine 的 <=t 收盘口径）",
                    field=path))
            ma = regime.get("ma")
            if not _is_int(ma) or int(ma) < 1:
                findings.append(_finding(
                    "regime_ma_invalid", "medium",
                    f"{path}.ma={ma!r} 须为 >=1 的整数", field="regime.ma"))
            elif "index" not in regime:
                findings.append(_finding(
                    "regime_index_missing", "medium",
                    f"{path} 缺 index：MA 没有可判定的价格序列", field="regime.index"))
            else:
                findings.append(_finding(
                    "regime_ma_declaration", "low",
                    f"{path}.ma={int(ma)}：engine 保证 MA 只用 <=t 的收盘；"
                    "本审计只核对声明，⛔ 不重算实现",
                    field="regime.ma"))

    # risk：止损 / 移动止损的成交口径由 execution 声明承载
    risk = spec.get("risk")
    if risk is not None:
        path = "risk"
        if not isinstance(risk, dict):
            findings.append(_finding(
                "risk_invalid", "medium", f"{path} 须为 dict", field=path))
        else:
            extra = sorted(set(risk) - set(_RISK_KEYS))
            if extra:
                findings.append(_finding(
                    "risk_unknown_key", "medium",
                    f"{path} 含未知键 {extra}", field=path))
            stops = {}
            for key in ("stop_loss_pct", "trailing_pct"):
                v = risk.get(key)
                if v is None:
                    continue
                if not _finite(v) or not (0.0 < float(v) <= 0.5):
                    findings.append(_finding(
                        "risk_stop_invalid", "medium",
                        f"{path}.{key}={v!r} 须为 None 或 (0, 0.5] 内的有限数",
                        field=f"{path}.{key}"))
                else:
                    stops[key] = float(v)
            if stops and not exec_ok:
                findings.append(_finding(
                    "risk_execution_future", "high",
                    f"{path} 声明了止损/移动止损 {sorted(stops)}，但 execution "
                    "声明允许当日成交 ⇒「t 日收盘判定、t+lag 成交」的约定不成立",
                    field=path))
            elif stops:
                findings.append(_finding(
                    "risk_stop_declaration", "low",
                    f"{path} 止损/移动止损 {sorted(stops)}：声明为 t 日收盘判定、"
                    "t+signal_lag_days 成交（由 execution 声明承载）",
                    field=path))

    # universe / benchmark：静态口径说明
    universe = spec.get("universe")
    if not isinstance(universe, str) or not universe.strip():
        findings.append(_finding(
            "universe_invalid", "medium",
            f"universe={universe!r} 须为非空 str", field="universe"))
    elif not (universe in ("all", "main") or universe.startswith("index:")):
        findings.append(_finding(
            "universe_invalid", "medium",
            f"universe={universe!r} 非法；允许 all | main | index:<code>",
            field="universe"))
    else:
        findings.append(_finding(
            "universe_not_pit", "low",
            f"universe={universe!r} 是**静态口径**（当前成员/前缀过滤），"
            "不含未来成分，但也**不是**历史 PIT 成员快照 ⇒ 存活偏差不可判定",
            field="universe"))

    benchmark = spec.get("benchmark")
    if not isinstance(benchmark, str) or not benchmark.strip():
        findings.append(_finding(
            "benchmark_invalid", "medium",
            f"benchmark={benchmark!r} 须为非空 str", field="benchmark"))
    else:
        findings.append(_finding(
            "benchmark_not_pit", "low",
            f"benchmark={benchmark!r} 是静态基准；其历史成分/权重不可判定",
            field="benchmark"))

    # 形状检查：spec 顶层是不是带了一堆未知键（可能是自定义代码/钩子）
    known_top = {"spec_version", "universe", "start", "end", "score", "portfolio",
                 "regime", "risk", "execution", "benchmark"}
    extra_top = sorted(set(spec) - known_top)
    if extra_top:
        findings.append(_finding(
            "spec_unknown_key", "high",
            f"spec 顶层含未知键 {extra_top}：⛔ 不接受自定义代码 / 预处理钩子",
            field="<root>"))
    return findings


# ── 3. 实验审计 ─────────────────────────────────────────────────────────────
def _mechanism_key(exp: dict) -> tuple[str, str, str, str] | None:
    """``(family, factor, direction, horizon)``；任一缺失 ⇒ ``None``（不可判）。"""
    family = exp.get("mechanism_family")
    factor = exp.get("factor")
    direction = exp.get("direction")
    horizon = exp.get("horizon", exp.get("horizon_days"))
    if not isinstance(family, str) or not family:
        return None
    if not isinstance(factor, str) or not factor:
        return None
    if not isinstance(direction, str) or not direction:
        return None
    if not _is_int(horizon):
        return None
    return (family, factor, direction, str(int(horizon)))


def _stable_sign(exp: dict, metrics: dict) -> tuple[int | None, float | None]:
    """该实验的「稳定符号」与代表值。

    ``sign_stable`` 显式给出时优先；否则用 CI95 是否排除 0 判稳定
    （``ci95_lower > 0`` ⇒ +1；``ci95_upper < 0`` ⇒ -1；否则不可判）。
    """
    value = exp.get("value")
    if value is None:
        mech = metrics.get("mechanism")
        if isinstance(mech, dict):
            value = mech.get("value")
    if value is None:
        value = metrics.get("rank_ic")
    if not _finite(value):
        return None, None
    v = float(value)
    if v == 0.0:
        return None, v
    flag = exp.get("sign_stable")
    if isinstance(flag, bool):
        return (1 if v > 0 else -1) if flag else None, v
    lo, hi = metrics.get("ci95_lower"), metrics.get("ci95_upper")
    if _finite(lo) and float(lo) > 0.0:
        return (1 if v > 0 else None), v
    if _finite(hi) and float(hi) < 0.0:
        return (-1 if v < 0 else None), v
    return None, v


def _check_verdict_consistency(verdict: Any, gates: dict | None,
                               findings: list[dict]) -> None:
    if verdict not in ("PASS", "WEAK_PASS", "FAIL", "INVALID"):
        findings.append(_finding(
            "verdict_unknown", "high",
            f"verdict={verdict!r} 不在 PASS/WEAK_PASS/FAIL/INVALID 内"))
        return
    gate_items = list(gates.items()) if isinstance(gates, dict) else []
    if verdict == "PASS":
        if not gate_items:
            findings.append(_finding(
                "verdict_inconsistent", "high",
                "verdict=PASS 但 gate_margins 为空：每道闸都 passed 无法确认"))
            return
        failed = [name for name, g in gate_items
                  if not (isinstance(g, dict) and g.get("passed") is True)]
        if failed:
            findings.append(_finding(
                "verdict_inconsistent", "high",
                f"verdict=PASS 但闸 {failed} 不是 passed ⇒ 判决与闸不自洽"))
    elif verdict == "WEAK_PASS" and gate_items:
        all_pass = all(isinstance(g, dict) and g.get("passed") is True
                       for _, g in gate_items)
        if all_pass:
            findings.append(_finding(
                "verdict_inconsistent", "medium",
                "verdict=WEAK_PASS 但每道闸都 passed：与 walk_forward 的判决逻辑"
                "（全过 ⇒ PASS）不一致"))


def _coverage_findings(verdict: Any, metrics: dict, findings: list[dict]) -> None:
    if verdict != "PASS":
        return
    cov = metrics.get("term_coverage")
    if not isinstance(cov, dict) or not cov:
        findings.append(_finding(
            "coverage_missing", "high",
            "verdict=PASS 但 metrics.term_coverage 缺失：逐项覆盖率无法确认"))
        return
    bad = {}
    for name, value in cov.items():
        if not _finite(value):
            bad[str(name)] = value
        elif float(value) < COVERAGE_FLOOR:
            bad[str(name)] = float(value)
    if bad:
        findings.append(_finding(
            "coverage_below_floor", "high",
            f"verdict=PASS 但逐项覆盖率低于地板 {COVERAGE_FLOOR}: {bad}"
            "（覆盖子集上的 PASS 不可外推）"))


def _contradiction_finding(exp: dict, metrics: dict,
                           prior_experiments: list[dict] | None,
                           findings: list[dict], unknowns: list[str]) -> None:
    key = _mechanism_key(exp)
    if key is None:
        unknowns.append(
            "矛盾检验不可判定：本实验未显式声明 (mechanism_family, factor, direction, horizon)")
        return
    if not prior_experiments:
        # 「没检查」≠「无矛盾」：⛔ 不许静默早退。
        unknowns.append(
            "矛盾检验未执行：未提供同族历史实验（prior_experiments 为空）⇒ "
            "本次没有检查符号相反的历史行")
        return
    sign, value = _stable_sign(exp, metrics)
    if sign is None:
        unknowns.append(
            "矛盾检验不可判定：本实验的符号不稳定（sign_stable=False 或 CI95 跨 0）"
            "或代表值缺失 ⇒ 无法与历史行比符号")
        return
    seen = 0
    for prior in prior_experiments:
        if not isinstance(prior, dict):
            continue
        if prior.get("experiment_id") == exp.get("experiment_id"):
            continue
        p_key = _mechanism_key(prior)
        if p_key != key:
            continue
        seen += 1
        try:
            p_metrics = _as_mapping(
                prior.get("metrics", prior.get("metrics_json")), "prior.metrics") or {}
        except ValueError:
            continue
        p_sign, p_value = _stable_sign(prior, p_metrics)
        if p_sign is None or p_sign == sign:
            continue
        findings.append(_finding(
            "contradiction", "medium",
            f"同族同 (factor,direction,horizon)={key[1:]} 的两个实验符号稳定相反："
            f"本实验 {exp.get('experiment_id')!r} 值={value!r}（sign={sign:+d}）；"
            f"历史 {prior.get('experiment_id')!r} 值={p_value!r}（sign={p_sign:+d}）。"
            "两值都列出，⛔ 不替你选哪个对"))
    if seen == 0:
        unknowns.append(
            "矛盾检验未命中可比的历史实验（同族同 (factor,direction,horizon) 的历史行数为 0）")


def audit_experiment(experiment: dict, protocol: dict, *, ledger_conn,
                     prior_experiments: list[dict] | None = None,
                     coverage: dict | None = None) -> dict:
    """台账一行 + 协议 → AuditVerdict 形状的 dict（⛔ 不写库、⛔ 不改实验结果）。

    返回 ``{"ok", "experiment_id", "findings", "unknowns", "checked_at"}``。
    ``ok = 没有 high finding``。

    ``experiment`` 可以是台账原始行（``metrics_json`` / ``gate_margins_json`` 是 JSON
    文本），也可以是已解析的 dict（``metrics`` / ``gate_margins``）。

    ``prior_experiments``：同表的历史行（可含 ``factor`` / ``direction`` / ``horizon`` /
    ``value`` / ``sign_stable`` 可选键）。缺这些键 ⇒ 矛盾检验进 ``unknowns``
    （⛔ 不许用「本实验自己的值」倒推出方向类别 —— 那是用标签统计量选标签）。
    """
    findings: list[dict] = []
    unknowns: list[str] = []
    if not isinstance(experiment, dict):
        raise TypeError(f"experiment 须为 dict，得到 {type(experiment)!r}")
    if not isinstance(protocol, dict):
        raise TypeError(f"protocol 须为 dict，得到 {type(protocol)!r}")

    metrics = _as_mapping(experiment.get("metrics", experiment.get("metrics_json")),
                          "experiment.metrics")
    gates = _as_mapping(experiment.get("gate_margins",
                                       experiment.get("gate_margins_json")),
                        "experiment.gate_margins")
    if metrics is None:
        findings.append(_finding("metrics_missing", "high",
                                 "实验行没有 metrics：判决无法自证"))
        metrics = {}
    if gates is None:
        findings.append(_finding("gate_margins_missing", "medium",
                                 "实验行没有 gate_margins：PASS 的逐闸自洽无法确认"))
        gates = {}

    row_verdict = experiment.get("verdict")
    metrics_verdict = metrics.get("verdict")
    if row_verdict is not None and metrics_verdict is not None \
            and row_verdict != metrics_verdict:
        findings.append(_finding(
            "verdict_mismatch", "high",
            f"台账 verdict={row_verdict!r} 与 metrics.verdict={metrics_verdict!r} 不一致"))
    verdict = row_verdict if row_verdict is not None else metrics_verdict

    _check_verdict_consistency(verdict, gates, findings)

    # 2. pbo / dsr 缺失 ⇒ 不得 PASS；pbo_variant 必须写明
    if verdict == "PASS" and metrics.get("pbo") is None:
        findings.append(_finding(
            "pbo_unavailable_on_pass", "high",
            "verdict=PASS 但 metrics.pbo is None：过拟合概率不可得 ⇒ 不得 PASS"))
    if verdict == "PASS" and metrics.get("dsr") is None:
        findings.append(_finding(
            "dsr_unavailable_on_pass", "high",
            "verdict=PASS 但 metrics.dsr is None：去膨胀显著性不可得 ⇒ 不得 PASS"))
    variant = metrics.get("pbo_variant")
    if not isinstance(variant, str) or not variant.strip():
        findings.append(_finding(
            "pbo_variant_missing", "medium",
            f"metrics.pbo_variant={variant!r} 未写明 PBO 变体"
            "（本项目只允许 cpcv_single_series，⛔ 不得冒充教科书 PBO）"))

    # 2b. family 默认化：协议省略 family ⇒ n_trials≈1 ⇒ DSR 退化成正态 PSR。
    #     R2b 已把该事实写进 ``metrics.family_defaulted``；R3 必须消费它，
    #     否则「族内多重检验后的显著性」会被一个默认值偷偷换掉而审计全绿。
    defaulted = metrics.get("family_defaulted")
    if defaulted is True and verdict == "PASS":
        findings.append(_finding(
            "family_defaulted_on_pass", "medium",
            "verdict=PASS 但 metrics.family_defaulted=True：协议省略了 family ⇒ "
            "DSR 的 n_trials≈1，去膨胀退化成 PSR。该 PASS 不是族内多重检验后的结论"))
    elif defaulted is True:
        unknowns.append(
            "metrics.family_defaulted=True：DSR 的 n_trials 可能≈1（PSR 而非 DSR）；"
            f"本次 verdict={verdict!r} 未按族内多重检验解释")

    # 3. 机制
    mech = metrics.get("mechanism")
    mech_ok = experiment.get("mechanism_ok")
    if mech_ok is None and isinstance(mech, dict):
        mech_ok = mech.get("passed")
    if mech_ok is None:
        findings.append(_finding(
            "mechanism_missing", "medium",
            "metrics.mechanism / mechanism_ok 缺失：机制一致性无法确认"))
    elif mech_ok is False and verdict == "PASS":
        findings.append(_finding(
            "mechanism_failed_on_pass", "high",
            "verdict=PASS 但 mechanism_ok=False：机制在训练段不成立 ⇒ 不得 PASS"))

    # 4. 覆盖率
    _coverage_findings(verdict, metrics, findings)

    # 5. 矛盾检测（同族 + 同 (factor,direction,horizon) + 符号稳定相反）
    _contradiction_finding(experiment, metrics, prior_experiments, findings, unknowns)

    # 6. family_trial_count 与台账一致
    family = experiment.get("mechanism_family")
    if ledger_conn is not None and isinstance(family, str) and family:
        if verdict == "INVALID" and "family_defaulted" not in metrics:
            # 旧代际（61f8e2e1 之前）的 INVALID 行落的是「运行前已烧数 + 1」，
            # 而 ledger 不计 INVALID ⇒ 两者恒差 1，不可比。
            # 新代际（61f8e2e1 起）会在每条 INVALID 行写 ``family_defaulted``，
            # 且 ``n_trials`` 落的是 **prior**（与 ledger 现值相等）⇒ 必须照常核，
            # ⛔ 不许把新行也一并放过。
            unknowns.append(
                "family_trial_count 未比较（旧代际 INVALID 行）：61f8e2e1 之前的 "
                "INVALID 行 n_trials 是「已烧数 + 1」，与 ledger.family_trial_count "
                "（不计 INVALID）恒差 1 ⇒ 口径不可比")
        else:
            actual = int(ledger_mod.family_trial_count(ledger_conn, family))
            # ⚠ R2b 的 metrics 键名在演进：新写入叫 ``n_trials``（参与 DSR 的试验数），
            #   旧写入叫 ``family_trial_count``。两种形状都要核，⛔ 不因改名而静默跳过。
            recorded = metrics.get("n_trials", metrics.get("family_trial_count"))
            if recorded is None:
                recorded = experiment.get("n_trials", experiment.get("family_trial_count"))
            if recorded is None:
                findings.append(_finding(
                    "family_trial_count_missing", "medium",
                    f"metrics.n_trials / family_trial_count 缺失；台账现值 = {actual}"))
            elif not _is_int(recorded):
                findings.append(_finding(
                    "family_trial_count_mismatch", "medium",
                    f"metrics.n_trials={recorded!r} 不是整数；台账现值 = {actual}"))
            elif int(recorded) != actual:
                findings.append(_finding(
                    "family_trial_count_mismatch", "medium",
                    f"metrics.n_trials={int(recorded)} 与台账现值 {actual} 不一致"
                    "（DSR 的 n_trials 口径依赖它）"))
    elif family is None:
        findings.append(_finding(
            "mechanism_family_missing", "medium",
            "实验行没有 mechanism_family：族计数与 DSR 口径无法核对"))
    else:
        unknowns.append(
            "family_trial_count 未与台账核对：调用方未提供 ledger_conn（⛔ 不是「一致」）")

    # protocol 一致性
    exp_pid = experiment.get("protocol_id")
    proto_pid = protocol.get("protocol_id")
    if exp_pid is not None and proto_pid is not None and exp_pid != proto_pid:
        findings.append(_finding(
            "protocol_mismatch", "high",
            f"实验的 protocol_id={exp_pid!r} 与传入协议 {proto_pid!r} 不一致"))

    # unknowns：四个静态缺口（对任何 A 股研究实验都成立）
    unknowns.extend(note for _, note in KNOWN_UNKNOWNS)
    if isinstance(coverage, dict):
        for name in sorted(coverage):
            info = coverage[name]
            if isinstance(info, dict):
                cov = info.get("coverage")
                as_of = info.get("as_of")
                pit = info.get("pit")
                if _finite(cov) and float(cov) < 1.0:
                    unknowns.append(f"数据源 {name} 覆盖率 {float(cov):.4f} < 1：全样本结论不可判定")
                if pit is False:
                    unknowns.append(f"数据源 {name} 无 PIT：历史时点值不可判定")
                if isinstance(as_of, str) and as_of:
                    unknowns.append(f"数据源 {name} 截止 {as_of}：之后的值不可判定")
            elif _finite(info) and float(info) < 1.0:
                unknowns.append(f"数据源 {name} 覆盖率 {float(info):.4f} < 1：全样本结论不可判定")
    if metrics.get("pbo") is None and verdict != "INVALID":
        unknowns.append("PBO 不可用（样本不足）⇒ 过拟合风险本次不可判定")

    # 去重（保序）
    seen: set[str] = set()
    unknowns = [u for u in unknowns if not (u in seen or seen.add(u))]

    findings.sort(key=_severity_rank)
    return {
        "ok": not any(f["severity"] == "high" for f in findings),
        "experiment_id": experiment.get("experiment_id"),
        "findings": findings,
        "unknowns": unknowns,
        "checked_at": _now_iso(),
    }
