# -*- coding: utf-8 -*-
"""研究翼 R2a — **声明式策略规格**（校验 / 规范化哈希 / 编译 manifest）。

## 为什么是 dict（同 R1 ``protocol`` 的理由）

规格必须能 **JSON 往返**并**逐字节可哈希**：R2b/R3 落盘后要能证明「跑的那份规格
== 登记的那份规格」。dataclass 的默认值/类型转换会引入第二套口径；dict 只有一个
权威来源 —— :func:`validate_spec` 返回的**规范化副本**。

## 三条硬规则

1. **未知键一律 ``SpecInvalid``**（顶层与每一层子 dict 都查；⛔ 不许静默忽略）。
   缺必填键同样 ``SpecInvalid``；只有 brief 明写默认值的键可省略
   （``score.winsor`` / ``score.nan_policy`` / ``score.terms[*].params``）。
2. **因子与参数域以 ``factor_library`` 为准**：因子名必须存在于 ``FACTORS``；
   ``params`` 的每个键必须在该因子的 ``FACTORS[name]["params"]`` 里，且按
   ``type/min/max`` 校验（当前库内 18 个参数全为 ``int``；出现其它 type ⇒
   ``SpecInvalid``，⛔ 不猜语义）。未给的参数**填默认值**，因此
   ``params={}`` 与 ``params={"days": 默认值}`` 哈希相同。
3. **规范化 = 全字段显式**：``validate_spec`` 的输出里每个键都写出来（默认值已填），
   :func:`canonical_hash` 只对规范化副本做
   ``json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)``
   的 sha256。

## R4 ``score.code_hash``（可选分支，与 ``terms`` 互斥）

LLM 写的策略代码（``src.research.code_spec``）表达不了「命名因子 × 权重」，因此
``score`` 允许一条**互斥**分支：``{"code_hash": <sha256(code)>}``。

- ``terms`` 必须**缺省或空表**；规范化输出写 ``terms: []``（给
  ``walk_forward._term_matrices`` 一个明确的「没有命名项」）。⛔ 不许占位 term：那会把
  一个不存在的逐项覆盖率主张变成一道**恒绿**闸。
- ``entry``（默认 ``"score"``）**进规范化输出** ⇒ 进 ``canonical_hash``：同一份代码
  换入口就是另一份实现，⛔ 不许一份登记哈希跑出两个不同的函数。
  该键只在 code 分支有意义（term 分支出现 ⇒ ``SpecInvalid``）。
- ``winsor`` / ``nan_policy`` 与 term 分支**同一条**校验（:func:`_validate_winsor_and_nan`）。
- ⛔ 规范化输出**不新增** ``kind`` 之类的键：既有 term 规格的 ``canonical_hash``
  必须逐字节不变（已登记协议的 ``implemented_by.hash`` 依赖它）。
- :func:`src.research.strategy_engine.compute_scores` 拿到 code 分支会**抛**
  ``SpecInvalid``（它没有代码正文，全 0 矩阵会把「没算」读成「分数是 0」）。

## ``compile_spec`` 的 manifest

``env`` 里带 ``git_sha``（brief 的签名要求该参数，但 manifest 字段清单没给它位置；
放在 ``env`` 与 ``python`` / ``pandas`` 同级，便于复现时一眼看到跑的是哪棵树）。
``cost_model`` 直接实例化 :class:`simulation.backtester.Backtester` 读它的构造默认值
（⛔ 不手抄数字，否则 Backtester 改默认值时这里会静默漂移）。

⚠ ``universe`` 只是**元数据**：面板由 :func:`src.research.panel.load_panel` 按
``universe`` 加载；``run_spec`` 信任调用方给的面板，⛔ 不按这里的字符串二次过滤。
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import re
from datetime import date, datetime
from typing import Any

import pandas as pd

from src.agent import factor_library as fl
from src.simulation.backtester import Backtester

__all__ = [
    "ENGINE_NAME",
    "ENGINE_VERSION",
    "SpecInvalid",
    "canonical_hash",
    "compile_spec",
    "default_cost_model",
    "score_kind",
    "validate_spec",
]

ENGINE_NAME = "research.strategy_engine"
ENGINE_VERSION = 1
#: v2 是**独立语义**：选股用 raw 分数、score 权重在选中集合内 winsor、可选 risk_parity
#: 与容量上限。v1 的哈希/行为必须逐字不变，所以版本映射不覆盖 v1。
ENGINE_VERSION_BY_SPEC = {1: 1, 2: 2}

# ⚠ 只接受 000300（R2a review nit）：``panel.load_panel`` 目前也只实现了
# ``all`` / ``main``；``index:<其它>`` 既加载不了、也不该被规格静默接受。
_INDEX_RE = re.compile(r"^index:000300$")

_TOP_KEYS = (
    "spec_version", "universe", "start", "end", "score", "portfolio",
    "regime", "risk", "execution", "benchmark",
)
#: ⚠ ``code_hash`` 是 R4 的**可选**互斥分支：``score.terms`` 或 ``score.code_hash``
#: **恰好一种**。既有 term 规格的规范化输出逐字不变（⛔ 不加 "kind" 之类的键 ——
#: 那会改掉所有已登记协议的 ``canonical_hash``）。
_SCORE_KEYS = ("terms", "winsor", "nan_policy", "code_hash", "entry")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TERM_KEYS = ("factor", "params", "weight", "transform")
_PORT_KEYS = ("top_k", "weighting", "rebalance_days", "max_weight", "industry_cap")
_PORT_KEYS_V2 = _PORT_KEYS + ("cov_window",)
_REGIME_KEYS = ("index", "ma", "when", "action")
_RISK_KEYS = ("stop_loss_pct", "trailing_pct", "time_stop_days", "cash_floor")
_EXEC_KEYS = ("signal_lag_days", "fill", "lot")
_EXEC_KEYS_V2 = _EXEC_KEYS + ("max_participation",)

_WEIGHTINGS = ("equal", "score", "vol_inv")
_WEIGHTINGS_V2 = _WEIGHTINGS + ("risk_parity",)
_TRANSFORMS = ("z", "rank")
_FILLS = ("next_open", "next_close")
_BENCHMARKS = ("equal_weight_all", "000300")


class SpecInvalid(ValueError):
    """规格形状 / 取值域 / 因子参数非法。⛔ 消费方不得把它读成「没有 alpha」。"""


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v: Any) -> bool:
    return _is_num(v) and math.isfinite(float(v))


def _unknown_keys(d: dict, allowed: tuple[str, ...], path: str) -> None:
    extra = sorted(set(d) - set(allowed))
    if extra:
        raise SpecInvalid(f"{path} 含未知键 {extra}；⛔ 不许静默忽略")


def _require_keys(d: dict, required: tuple[str, ...], path: str) -> None:
    missing = [k for k in required if k not in d]
    if missing:
        raise SpecInvalid(f"{path} 缺必填键 {missing}")


def _iso_date(v: Any, path: str) -> str:
    """``date`` / ``datetime`` / ISO 字符串 → ``YYYY-MM-DD``；其余 ⇒ SpecInvalid。"""
    if isinstance(v, datetime):
        d = v.date()
    elif isinstance(v, date):
        d = v
    elif isinstance(v, str):
        # 严格 YYYY-MM-DD（⛔ 不截取前 10 个字符去吞 datetime 串）
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            raise SpecInvalid(f"{path}={v!r} 须为严格 YYYY-MM-DD")
        try:
            d = date.fromisoformat(v)
        except ValueError as e:
            raise SpecInvalid(f"{path}={v!r} 不是合法 ISO 日期") from e
    else:
        raise SpecInvalid(f"{path} 须为 date/ISO str，得到 {type(v)!r}")
    return d.isoformat()


def _range_num(v: Any, lo: float, hi: float, path: str) -> float:
    if not _finite(v):
        raise SpecInvalid(f"{path} 须为有限数值，得到 {v!r}")
    f = float(v)
    if not (lo <= f <= hi):
        raise SpecInvalid(f"{path}={f!r} 超出允许范围 [{lo}, {hi}]")
    return f


def _range_int(v: Any, lo: int, hi: int, path: str) -> int:
    if not _is_int(v):
        raise SpecInvalid(f"{path} 须为整数，得到 {v!r}")
    if not (lo <= v <= hi):
        raise SpecInvalid(f"{path}={v!r} 超出允许范围 [{lo}, {hi}]")
    return int(v)


def _optional_num(v: Any, lo: float, hi: float, path: str) -> float | None:
    if v is None:
        return None
    return _range_num(v, lo, hi, path)


# ── 各层校验 ────────────────────────────────────────────────────────────────
def _validate_term(i: int, term: Any) -> dict:
    path = f"score.terms[{i}]"
    if not isinstance(term, dict):
        raise SpecInvalid(f"{path} 须为 dict，得到 {type(term)!r}")
    _unknown_keys(term, _TERM_KEYS, path)
    _require_keys(term, ("factor", "weight", "transform"), path)

    name = term["factor"]
    if not isinstance(name, str) or not name.strip():
        raise SpecInvalid(f"{path}.factor 须为非空 str")
    if name not in fl.FACTORS:
        raise SpecInvalid(
            f"{path}.factor={name!r} 不在 factor_library.FACTORS 中；"
            f"可用 {sorted(fl.FACTORS)}")

    weight = term["weight"]
    if not _finite(weight):
        raise SpecInvalid(f"{path}.weight 须为有限数值，得到 {weight!r}")
    weight = float(weight)
    if weight == 0.0:
        raise SpecInvalid(f"{path}.weight 不得为 0（该项没有作用，⛔ 不许占位）")
    if not (-3.0 <= weight <= 3.0):
        raise SpecInvalid(f"{path}.weight={weight!r} 超出范围 [-3, 3]")

    transform = term["transform"]
    if transform not in _TRANSFORMS:
        raise SpecInvalid(f"{path}.transform={transform!r} 非法；允许 {list(_TRANSFORMS)}")

    params = term.get("params", {})
    if not isinstance(params, dict):
        raise SpecInvalid(f"{path}.params 须为 dict，得到 {type(params)!r}")
    declared = fl.FACTORS[name]["params"]
    out: dict[str, int] = {}
    for k, v in params.items():
        if k not in declared:
            raise SpecInvalid(
                f"{path}.params 含未知参数 {k!r}；因子 {name} 只接受 {sorted(declared)}")
        ps = declared[k]
        if ps.get("type") != "int":
            # 库内当前没有非 int 参数；出现即说明 FACTORS 换了形状 ⇒ 拒绝而不是猜
            raise SpecInvalid(
                f"{path}.params.{k}: 参数类型 {ps.get('type')!r} 未被 spec 校验支持")
        if not _is_int(v):
            raise SpecInvalid(
                f"{path}.params.{k} 须为整数，得到 {v!r}"
                "（compute_factor 会 int() 截断，⛔ 不许把 3.7 静默变成 3）")
        if not (ps["min"] <= v <= ps["max"]):
            raise SpecInvalid(
                f"{path}.params.{k}={v!r} 超出范围 [{ps['min']}, {ps['max']}]")
        out[k] = int(v)
    for k, ps in declared.items():  # 填默认值 ⇒ 规范化副本全显式
        if k not in out:
            out[k] = int(ps["default"])

    return {"factor": name, "params": out, "weight": weight, "transform": transform}


def _validate_score(score: Any) -> dict:
    if not isinstance(score, dict):
        raise SpecInvalid(f"score 须为 dict，得到 {type(score)!r}")
    _unknown_keys(score, _SCORE_KEYS, "score")

    # ── R4 code 分支（与 terms **互斥**）────────────────────────────────────
    # 规范化输出**保留** ``terms: []``：``walk_forward._term_matrices`` 按 terms 逐项算
    # 覆盖率，空表 ⇒ 没有逐项覆盖率闸（code 策略没有命名因子项）。
    # ⛔ 不接受占位 term：那会把一个不存在的覆盖主张变成一道恒绿的闸。
    if "code_hash" in score:
        code_hash = score["code_hash"]
        if not isinstance(code_hash, str) or not _SHA256_RE.match(code_hash):
            raise SpecInvalid(
                f"score.code_hash 须为 64 位小写十六进制 sha256，得到 {code_hash!r}")
        terms = score.get("terms", [])
        if not isinstance(terms, list):
            raise SpecInvalid(f"score.terms 须为 list，得到 {type(terms)!r}")
        if terms:
            raise SpecInvalid(
                "score.code_hash 与 score.terms 互斥：code 策略没有命名因子项"
                "（⛔ 不许拿占位 term 伪造逐项覆盖率）")
        # ⚠ ``entry`` 进规范化输出（⇒ 进 canonical_hash）：同一份代码 + 同一组参数，
        #   换入口就是**另一份实现**；⛔ 不许让一份登记哈希跑出两个不同函数。
        entry = score.get("entry", "score")
        if not isinstance(entry, str) or not entry.isidentifier():
            raise SpecInvalid(
                f"score.entry 须为合法标识符，得到 {entry!r}")
        winsor, lo, hi = _validate_winsor_and_nan(score)
        return {"code_hash": code_hash, "entry": entry, "terms": [],
                "winsor": winsor, "nan_policy": "drop"}

    if "entry" in score:
        raise SpecInvalid("score.entry 只对 code 分支（score.code_hash）有意义")
    _require_keys(score, ("terms",), "score")

    terms = score["terms"]
    if not isinstance(terms, list):
        raise SpecInvalid("score.terms 须为 list")
    if not (1 <= len(terms) <= 8):
        raise SpecInvalid(f"score.terms 须为 1..8 项，得到 {len(terms)}")
    norm_terms = [_validate_term(i, t) for i, t in enumerate(terms)]
    total = sum(t["weight"] for t in norm_terms)
    if abs(total) < 1e-12:
        raise SpecInvalid("score.terms 的权重和为 0（组合分恒为 0）")

    winsor, lo, hi = _validate_winsor_and_nan(score)
    return {"terms": norm_terms, "winsor": winsor, "nan_policy": "drop"}


def _validate_winsor_and_nan(score: dict) -> tuple[list[float], float, float]:
    """``winsor`` / ``nan_policy`` 的共用校验（terms 与 code 两个分支同一条口径）。"""
    winsor = score.get("winsor", [0.01, 0.99])
    if not isinstance(winsor, (list, tuple)) or len(winsor) != 2:
        raise SpecInvalid(f"score.winsor 须为 [lo, hi]，得到 {winsor!r}")
    lo = _range_num(winsor[0], 0.0, 1.0, "score.winsor[0]")
    hi = _range_num(winsor[1], 0.0, 1.0, "score.winsor[1]")
    if not (lo < hi):
        raise SpecInvalid(f"score.winsor 须满足 lo < hi，得到 [{lo}, {hi}]")

    nan_policy = score.get("nan_policy", "drop")
    if nan_policy != "drop":
        raise SpecInvalid(f"score.nan_policy={nan_policy!r}；当前只允许 'drop'")
    return [lo, hi], lo, hi


def _validate_portfolio(p: Any) -> dict:
    if not isinstance(p, dict):
        raise SpecInvalid(f"portfolio 须为 dict，得到 {type(p)!r}")
    _unknown_keys(p, _PORT_KEYS, "portfolio")
    _require_keys(p, _PORT_KEYS, "portfolio")
    if p["weighting"] not in _WEIGHTINGS:
        raise SpecInvalid(
            f"portfolio.weighting={p['weighting']!r} 非法；允许 {list(_WEIGHTINGS)}")
    return {
        "top_k": _range_int(p["top_k"], 1, 200, "portfolio.top_k"),
        "weighting": p["weighting"],
        "rebalance_days": _range_int(
            p["rebalance_days"], 1, 60, "portfolio.rebalance_days"),
        "max_weight": _range_num(p["max_weight"], 0.01, 1.0, "portfolio.max_weight"),
        "industry_cap": _range_num(p["industry_cap"], 0.1, 1.0, "portfolio.industry_cap"),
    }


def _validate_portfolio_v2(p: Any) -> dict:
    """v2 组合：v1 五项 + cov_window；weighting 多 risk_parity。"""
    if not isinstance(p, dict):
        raise SpecInvalid(f"portfolio 须为 dict，得到 {type(p)!r}")
    _unknown_keys(p, _PORT_KEYS_V2, "portfolio")
    _require_keys(p, _PORT_KEYS, "portfolio")
    if p["weighting"] not in _WEIGHTINGS_V2:
        raise SpecInvalid(
            f"portfolio.weighting={p['weighting']!r} 非法；允许 {list(_WEIGHTINGS_V2)}")
    return {
        "top_k": _range_int(p["top_k"], 1, 200, "portfolio.top_k"),
        "weighting": p["weighting"],
        "rebalance_days": _range_int(
            p["rebalance_days"], 1, 60, "portfolio.rebalance_days"),
        "max_weight": _range_num(p["max_weight"], 0.01, 1.0, "portfolio.max_weight"),
        "industry_cap": _range_num(p["industry_cap"], 0.1, 1.0, "portfolio.industry_cap"),
        "cov_window": _range_int(
            p.get("cov_window", 60), 10, 250, "portfolio.cov_window"),
    }


def _validate_regime(r: Any) -> dict | None:
    if r is None:
        return None
    if not isinstance(r, dict):
        raise SpecInvalid(f"regime 须为 null 或 dict，得到 {type(r)!r}")
    _unknown_keys(r, _REGIME_KEYS, "regime")
    _require_keys(r, _REGIME_KEYS, "regime")
    if r["index"] != "000300":
        raise SpecInvalid(f"regime.index={r['index']!r}；当前只支持 '000300'")
    if r["when"] not in ("above", "below"):
        raise SpecInvalid(f"regime.when={r['when']!r} 非法；允许 'above' | 'below'")
    if r["action"] not in ("invest", "cash"):
        raise SpecInvalid(f"regime.action={r['action']!r} 非法；允许 'invest' | 'cash'")
    return {
        "index": "000300",
        "ma": _range_int(r["ma"], 20, 500, "regime.ma"),
        "when": r["when"],
        "action": r["action"],
    }


def _validate_risk(r: Any) -> dict:
    if not isinstance(r, dict):
        raise SpecInvalid(f"risk 须为 dict，得到 {type(r)!r}")
    _unknown_keys(r, _RISK_KEYS, "risk")
    _require_keys(r, _RISK_KEYS, "risk")
    ts = r["time_stop_days"]
    if ts is not None:
        ts = _range_int(ts, 1, 250, "risk.time_stop_days")
    return {
        "stop_loss_pct": _optional_num(r["stop_loss_pct"], 0.01, 0.5, "risk.stop_loss_pct"),
        "trailing_pct": _optional_num(r["trailing_pct"], 0.01, 0.5, "risk.trailing_pct"),
        "time_stop_days": ts,
        "cash_floor": _range_num(r["cash_floor"], 0.0, 0.95, "risk.cash_floor"),
    }


def _validate_execution(e: Any) -> dict:
    if not isinstance(e, dict):
        raise SpecInvalid(f"execution 须为 dict，得到 {type(e)!r}")
    _unknown_keys(e, _EXEC_KEYS, "execution")
    _require_keys(e, _EXEC_KEYS, "execution")
    if e["fill"] not in _FILLS:
        raise SpecInvalid(f"execution.fill={e['fill']!r} 非法；允许 {list(_FILLS)}")
    if not _is_int(e["lot"]) or e["lot"] != 100:
        # 688/北交所的 symbol-aware 规则由 constraints.check_board_lot 优先处理；
        # 这里固定 100 = A 股主板一手，⛔ 不开放一个会被忽略的旋钮。
        raise SpecInvalid(
            f"execution.lot={e['lot']!r}；只允许 100（A 股主板一手；"
            "688/北交所手数由 constraints.check_board_lot 的 symbol 规则处理）")
    return {
        "signal_lag_days": _range_int(
            e["signal_lag_days"], 1, 250, "execution.signal_lag_days"),
        "fill": e["fill"],
        "lot": 100,
    }


def _validate_execution_v2(e: Any) -> dict:
    """v2 执行：v1 三项 + max_participation（默认 5% 日成交量）。"""
    if not isinstance(e, dict):
        raise SpecInvalid(f"execution 须为 dict，得到 {type(e)!r}")
    _unknown_keys(e, _EXEC_KEYS_V2, "execution")
    _require_keys(e, _EXEC_KEYS, "execution")
    if e["fill"] not in _FILLS:
        raise SpecInvalid(f"execution.fill={e['fill']!r} 非法；允许 {list(_FILLS)}")
    if not _is_int(e["lot"]) or e["lot"] != 100:
        raise SpecInvalid(
            f"execution.lot={e['lot']!r}；只允许 100（A 股主板一手；"
            "688/北交所手数由 constraints.check_board_lot 的 symbol 规则处理）")
    return {
        "signal_lag_days": _range_int(
            e["signal_lag_days"], 1, 250, "execution.signal_lag_days"),
        "fill": e["fill"],
        "lot": 100,
        "max_participation": _range_num(
            e.get("max_participation", 0.05), 0.001, 1.0,
            "execution.max_participation"),
    }


# ── 主入口 ──────────────────────────────────────────────────────────────────
def validate_spec(spec: dict) -> dict:
    """校验并返回**规范化副本**；任何非法 ⇒ :class:`SpecInvalid`。

    ⛔ 不改入参、⛔ 不静默忽略未知键；默认值（``winsor`` / ``nan_policy`` /
    因子参数默认值）在返回值里**全部显式写出**。
    """
    if not isinstance(spec, dict):
        raise SpecInvalid(f"spec 须为 dict，得到 {type(spec)!r}")
    _unknown_keys(spec, _TOP_KEYS, "spec")
    _require_keys(spec, _TOP_KEYS, "spec")

    version = spec["spec_version"]
    if not _is_int(version) or version not in (1, 2):
        raise SpecInvalid(f"spec_version={version!r}；只允许 1 或 2")

    universe = spec["universe"]
    if not isinstance(universe, str) or not (
            universe in ("all", "main") or _INDEX_RE.match(universe)):
        raise SpecInvalid(
            f"universe={universe!r} 非法；允许 'all' | 'main' | 'index:000300'")

    start = _iso_date(spec["start"], "start")
    end = _iso_date(spec["end"], "end")
    if start > end:
        raise SpecInvalid(f"start={start} 晚于 end={end}")

    benchmark = spec["benchmark"]
    if benchmark not in _BENCHMARKS:
        raise SpecInvalid(
            f"benchmark={benchmark!r} 非法；允许 {list(_BENCHMARKS)}")

    if version == 1:
        return {
            "spec_version": 1,
            "universe": universe,
            "start": start,
            "end": end,
            "score": _validate_score(spec["score"]),
            "portfolio": _validate_portfolio(spec["portfolio"]),
            "regime": _validate_regime(spec["regime"]),
            "risk": _validate_risk(spec["risk"]),
            "execution": _validate_execution(spec["execution"]),
            "benchmark": benchmark,
        }
    return {
        "spec_version": 2,
        "universe": universe,
        "start": start,
        "end": end,
        "score": _validate_score(spec["score"]),
        "portfolio": _validate_portfolio_v2(spec["portfolio"]),
        "regime": _validate_regime(spec["regime"]),
        "risk": _validate_risk(spec["risk"]),
        "execution": _validate_execution_v2(spec["execution"]),
        "benchmark": benchmark,
    }


def score_kind(spec: dict) -> str:
    """``"code"`` | ``"terms"``（R4 的 code 分支）。

    ⚠ 这是**只读判断**，不做校验；调用方应先 :func:`validate_spec`（否则一个非法
    spec 也能在这里被分类成「看起来很正常的 terms」）。
    """
    return "code" if "code_hash" in (spec.get("score") or {}) else "terms"


def canonical_hash(spec: dict) -> str:
    """规范化 JSON（sort_keys / 紧凑分隔 / UTF-8 原文）的 sha256 hex。

    先 :func:`validate_spec` 再哈希 —— 因此 ``params`` 省略默认值、``winsor``
    省略默认值等**等价写法**得到同一个哈希。
    """
    norm = validate_spec(spec)
    payload = json.dumps(
        norm, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def default_cost_model() -> dict:
    """与 ``simulation.backtester.Backtester`` 构造默认值**同源**的费用模型。

    直接实例化读属性（⛔ 不手抄常量）：Backtester 改默认值时 manifest 自动跟随。
    """
    bt = Backtester()
    return {
        "commission_rate": bt.commission_rate,
        "min_commission": bt.min_commission,
        "stamp_tax_rate": bt.stamp_tax_rate,
        "transfer_fee_rate": bt.transfer_fee_rate,
        "slippage_penalty": bt.slippage_penalty,
        "source": "simulation.backtester defaults",
    }


def compile_spec(spec: dict, *, protocol: dict, data_start: Any, data_end: Any,
                 git_sha: str) -> dict:
    """规格 + 协议 + 数据窗口 + 代码版本 → **可落盘的 manifest**。

    Parameters
    ----------
    spec : dict
        原始规格（内部会 :func:`validate_spec`）。
    protocol : dict
        已登记协议（至少含 ``protocol_id`` 与 ``holdout_lock_date``）。
    data_start, data_end : date | str
        面板窗口（**包含**两端）。
    git_sha : str
        跑这份规格的代码版本；写进 ``env.git_sha``。

    Returns
    -------
    dict
        ``{spec_hash, protocol_id, data:{start,end}, cost_model,
        engine:{name,version}, env:{python,pandas,git_sha}, holdout_lock_date}``
    """
    norm = validate_spec(spec)
    spec_hash = canonical_hash(norm)

    if not isinstance(protocol, dict):
        raise SpecInvalid(f"protocol 须为 dict，得到 {type(protocol)!r}")
    pid = protocol.get("protocol_id")
    if not isinstance(pid, str) or not pid.strip():
        raise SpecInvalid("protocol.protocol_id 须为非空 str")
    if "holdout_lock_date" not in protocol or protocol["holdout_lock_date"] in (None, ""):
        raise SpecInvalid("protocol 缺 holdout_lock_date（封存锁日期必须是已冻结的值）")
    lock = _iso_date(protocol["holdout_lock_date"], "protocol.holdout_lock_date")

    ds = _iso_date(data_start, "data_start")
    de = _iso_date(data_end, "data_end")
    if ds > de:
        raise SpecInvalid(f"data_start={ds} 晚于 data_end={de}")

    if not isinstance(git_sha, str) or not git_sha.strip():
        raise SpecInvalid("git_sha 须为非空 str")

    return {
        "spec_hash": spec_hash,
        "protocol_id": pid,
        "data": {"start": ds, "end": de},
        "cost_model": default_cost_model(),
        "engine": {"name": ENGINE_NAME,
                   "version": ENGINE_VERSION_BY_SPEC[norm["spec_version"]]},
        "env": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "git_sha": git_sha,
        },
        "holdout_lock_date": lock,
    }
