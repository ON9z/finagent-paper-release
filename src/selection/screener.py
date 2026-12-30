# -*- coding: utf-8 -*-
"""Explainable, PIT-aware stock screening (S1 — the PIT-strict selection core).

Why this module exists
----------------------
The repository already has several screeners. S1 adds exactly one thing they do
not have: an **as-of, windowed, explainable** ranking with a coverage gate.
It deliberately does **not** replace any of them.

| 引擎 | 用途 | 数据 / 口径 | 结果为何可能不同 |
|---|---|---|---|
| **S1（本模块）** | PIT-strict 的 as-of 选股核（研究/生产共用） | `stock_daily_qfq` 的 120 日窗口；逐日 transform（z 或 0 中心 pct-rank）+ winsor + 覆盖率闸；输出 `value/z/contribution/source_table` | as-of 过滤（涨停/ST/退市/上市天数）+ 逐日横截面 + 未过覆盖率闸直接 `ok=False` |
| `src/analysis/screening.py` | CLI 预设快照筛选（`screen_stocks` / `SCREENER_PRESETS`） | 调用方给的**当前快照**；百分位 rank（缺失取中性 0.5）+ 预设权重和为 1；无 as_of、无覆盖率闸 | 快照 vs 窗口；百分位+中性 0.5 vs z/rank+NaN 丢弃；`exclude_st` 读的是**从不填充**的 `stocks.is_st`，S1 用**名字前缀**（limited_pit） |
| `src/agent/radar_engine.py` | 生产雷达 / 极端收益集中持仓 | `minute_bars.db::daily_factor`；Z = 0.4 动量 + 0.3 趋势 + 0.2 资金 + 0.1 相对；top 1% 集中 | 数据源不同（分钟因子），公式固定，且是组合层而非可解释排名 |
| `src/agent/dividend_lowvol_selector.py` | 红利低波防御底仓（月末/季度再平衡） | 股息率 + 低波动 + 排雷护栏；只看沪/深个股 | 目标函数是防御 β + 打新市值，不是横截面 alpha |
| `tools/local_screener.py` | 问财不可用时的**规则表**回落 | 15 条本地规则；不认识的措辞返回 `[]` | 规则匹配，不是打分排序 |

⚠ **不要把两套名单当作一个分数互相验证**：数据源（快照 vs 窗口）、缺失值口径
（0.5 中性 vs NaN 丢弃）、权重归一化（预设和为 1 vs 任意权重 + winsor）都不同。
S1 的默认 spec 也**不是** `screening.py::momentum` 预设：后者含 RSI/turnover/amount
与 `above_ma20`，S1 默认只有 20 日动量 + 低波动（`idio_vol`）。
`min_amount` 的单位是**元**（当日 `amount`）；`screening.py` 的同义字段叫
`min_volume_amount`，单位是**万元**（内部 ×1e4）—— ⛔ 同名不同义。

## Universe / PIT（顾问裁决，2026-12-06）

- universe = **`as_of` 当日 `stock_daily_qfq` 有成交的代码**（`amount > 0`），
  **包含之后才退市的股票**；⛔ 不用当前 `stocks` 快照做 universe。
- `industry` / `is_st` 仍是当前快照 ⇒ `meta.survivorship_bias = true`（永远），
  并写进 `meta.limited_pit`。**禁止**把本输出当作历史标签或做历史归因。
- live 选股不是研究实验：面板 loader 显式 `assert_end=None`（封存锁是研究协议），
  每次运行记录 `meta.purpose="live_screen"`；⛔ 不写 protocol / experiment / ledger。

## Output (YAGNI)

- canonical：`logs/selection/<as_of>.json`；
- `logs/selection/latest.json` = **指针**（`as_of` / `path` / `spec_hash` / `coverage` / `n_rows`）；
- `logs/research/panel/selection.json` = 裁剪摘要（≤10 行、不带 terms）；
- ⛔ 不写每日 markdown、不做全链路引用图；每 term 只保留
  `value / z / contribution / source_table`。
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent.pretrade import limit_pct
from src.research.panel import COLUMN_FAMILIES, load_panel, supported_columns
from src.research.spec import SpecInvalid
from src.research.strategy_engine import score_matrix_from_terms

SCREEN_VERSION = 1
WINDOW_TRADING_DAYS = 120
MAX_TOP_N = 200
MIN_COVERAGE = 0.20
MIN_AS_OF_CODES = 3000  # a half-written qfq table must not be ranked

_FILTER_DEFAULTS = {
    "min_amount": 5.0e7,
    "max_price": 200.0,
    "exclude_st": True,
    "exclude_limit_up": True,
    "min_list_days": 60,
}
_FILTER_KEYS = set(_FILTER_DEFAULTS)
_TOP_KEYS = {"screen_version", "universe", "as_of", "filters", "score", "top_n"}
_SCORE_KEYS = {"terms", "winsor"}
_TERM_KEYS = {"factor", "params", "weight", "transform"}

DEFAULT_SPEC = {
    "screen_version": SCREEN_VERSION,
    "universe": "main",
    "as_of": "2026-12-04",
    "filters": dict(_FILTER_DEFAULTS),
    "score": {
        "terms": [
            {"factor": "ret", "params": {"days": 20}, "weight": 1.0,
             "transform": "z"},
            # 低波动 = 20 日特质波动（IVOL）：越低越好 ⇒ 负权重。
            {"factor": "idio_vol", "params": {}, "weight": -1.0,
             "transform": "z"},
        ],
        "winsor": [0.01, 0.99],
    },
    "top_n": 20,
}


class ScreenSpecInvalid(SpecInvalid):
    """The screen spec is malformed; the caller must not run it.

    ⚠ 继承 :class:`src.research.spec.SpecInvalid`（brief 的公开契约名）——
    调用方 ``except SpecInvalid`` 必须能接住本模块的规格错误。
    """


class IncompleteQfq(RuntimeError):
    """The as-of qfq cross-section is half-written; defer, do not rank."""


class ScreenDataError(RuntimeError):
    """市场库/面板数据错误（CLI rc=2）；⛔ 不得读成「空结果」。"""


def _as_date(value, field: str = "date") -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise ScreenSpecInvalid(f"{field} 须为 YYYY-MM-DD，得到 {value!r}") from exc


def _canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def _term_checked(raw) -> dict:
    if not isinstance(raw, dict):
        raise ScreenSpecInvalid(f"term 须为 dict，得到 {type(raw)!r}")
    unknown = set(raw) - _TERM_KEYS
    if unknown:
        raise ScreenSpecInvalid(f"term 含未知键 {sorted(unknown)}")
    factor = raw.get("factor")
    if factor not in fl.FACTORS:
        raise ScreenSpecInvalid(f"未知因子 {factor!r}")
    params = raw.get("params") or {}
    if not isinstance(params, dict):
        raise ScreenSpecInvalid("term.params 须为 dict")
    defaults = {k: v.get("default") for k, v in fl.FACTORS[factor]["params"].items()}
    merged = dict(defaults, **params)
    for key, spec in fl.FACTORS[factor]["params"].items():
        value = merged.get(key)
        if spec.get("type") == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ScreenSpecInvalid(f"{factor}.{key} 须为 int")
            if not (spec["min"] <= value <= spec["max"]):
                raise ScreenSpecInvalid(
                    f"{factor}.{key}={value} 超出 [{spec['min']},{spec['max']}]")
    weight = raw.get("weight")
    if isinstance(weight, bool) or not isinstance(weight, (int, float)):
        raise ScreenSpecInvalid("term.weight 须为数值")
    if float(weight) == 0.0:
        raise ScreenSpecInvalid("term.weight 不能为 0")
    transform = raw.get("transform", "z")
    if transform not in ("z", "rank"):
        raise ScreenSpecInvalid(f"term.transform 只允许 z/rank，得到 {transform!r}")
    return {"factor": factor, "params": merged, "weight": float(weight),
            "transform": transform}


def validate_screen_spec(spec: dict) -> dict:
    """Normalize a screen spec; raise :class:`ScreenSpecInvalid` on any defect."""
    if not isinstance(spec, dict):
        raise ScreenSpecInvalid("spec 须为 dict")
    unknown = set(spec) - _TOP_KEYS
    if unknown:
        raise ScreenSpecInvalid(f"spec 含未知键 {sorted(unknown)}")
    if spec.get("screen_version") != SCREEN_VERSION:
        raise ScreenSpecInvalid(f"screen_version 须为 {SCREEN_VERSION}")
    universe = spec.get("universe", "main")
    if universe not in ("main", "all"):
        raise ScreenSpecInvalid("universe 只允许 main/all")
    as_of = _as_date(spec.get("as_of"), "as_of")
    top_n = spec.get("top_n", 20)
    if isinstance(top_n, bool) or not isinstance(top_n, int) or not (1 <= top_n <= MAX_TOP_N):
        raise ScreenSpecInvalid(f"top_n 须为 1..{MAX_TOP_N} 的整数")
    filters = spec.get("filters", {})
    if not isinstance(filters, dict):
        raise ScreenSpecInvalid("filters 须为 dict")
    unknown = set(filters) - _FILTER_KEYS
    if unknown:
        raise ScreenSpecInvalid(f"filters 含未知键 {sorted(unknown)}")
    merged = dict(_FILTER_DEFAULTS)
    merged.update(filters)
    for key in ("min_amount", "max_price", "min_list_days"):
        value = merged[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ScreenSpecInvalid(f"filters.{key} 须为数值")
        if value < 0:
            raise ScreenSpecInvalid(f"filters.{key} 不能为负")
    for key in ("exclude_st", "exclude_limit_up"):
        if not isinstance(merged[key], bool):
            raise ScreenSpecInvalid(f"filters.{key} 须为 bool")
    score = spec.get("score")
    if not isinstance(score, dict):
        raise ScreenSpecInvalid("score 须为 dict")
    unknown = set(score) - _SCORE_KEYS
    if unknown:
        raise ScreenSpecInvalid(f"score 含未知键 {sorted(unknown)}")
    terms = score.get("terms")
    if not isinstance(terms, list) or not terms:
        raise ScreenSpecInvalid("score.terms 须为非空列表")
    if len(terms) > 8:
        raise ScreenSpecInvalid("score.terms 最多 8 项")
    checked = [_term_checked(term) for term in terms]
    winsor = score.get("winsor", [0.01, 0.99])
    if (not isinstance(winsor, list) or len(winsor) != 2
            or not all(isinstance(v, (int, float)) and 0.0 <= v <= 1.0
                       for v in winsor) or winsor[0] >= winsor[1]):
        raise ScreenSpecInvalid("score.winsor 须为 [lo,hi] 且 0<=lo<hi<=1")
    return {
        "screen_version": SCREEN_VERSION,
        "universe": universe,
        "as_of": as_of.isoformat(),
        "filters": merged,
        "score": {"terms": checked, "winsor": [float(winsor[0]), float(winsor[1])]},
        "top_n": top_n,
    }


def screen_hash(spec: dict) -> str:
    return hashlib.sha256(_canonical(validate_screen_spec(spec)).encode("utf-8")).hexdigest()


def _required_columns(terms: list[dict]) -> list[str]:
    need = {"open", "high", "low", "close", "pre_close", "amount", "volume",
            "industry", "is_st", "list_date", "delist_date"}
    for term in terms:
        need |= set(fl.FACTORS[term["factor"]]["inputs"])
    supported = supported_columns()
    missing = sorted(c for c in need if c not in supported)
    if missing:
        raise ScreenSpecInvalid(f"加载器不支持这些列 {missing}")
    return sorted(need)


def _window_dates(conn: sqlite3.Connection, as_of: str,
                  n: int = WINDOW_TRADING_DAYS) -> list[str]:
    # brief 的字面口径：DISTINCT date <= as_of，取最后 n 个（⛔ 不额外加 close>0）。
    rows = conn.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=?"
        " ORDER BY date DESC LIMIT ?", (as_of, n)).fetchall()
    return sorted(str(r[0])[:10] for r in rows)


def _listing_ages(db: str, as_of: str,
                  list_dates: list) -> dict[str, int]:
    """Trading days from ``list_date`` to ``as_of`` (full calendar, not the window).

    The windowed panel only carries ~120 dates; counting inside it would make a
    2020 listing look 120 days old. The calendar here is the full qfq date set
    up to ``as_of`` (the same PIT source the panel uses), requested once.
    """
    import bisect
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT DISTINCT date FROM stock_daily_qfq WHERE date<=?"
            " ORDER BY date", (as_of,)).fetchall()
    except sqlite3.Error as exc:
        # ⛔ 不许静默返回 {}（那会把「判不了」读成「所有股票都够老」）。
        raise ScreenDataError(f"读取上市日历失败（{db}）：{exc}") from exc
    finally:
        conn.close()
    all_dates = [str(r[0])[:10] for r in rows]
    ages: dict[str, int] = {}
    for value in set(list_dates):
        if pd.isna(value):
            continue
        iso = str(pd.Timestamp(value).date())
        pos = bisect.bisect_left(all_dates, iso)
        ages[iso] = max(0, len(all_dates) - pos)
    return ages


def _name_map(db: str, symbols: list[str]) -> dict[str, str]:
    if not symbols:
        return {}
    marks = ",".join("?" for _ in symbols)
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                f"SELECT code, name FROM stocks WHERE code IN ({marks})",
                tuple(symbols)).fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return {}
    return {str(code): str(name or "") for code, name in rows}


def _limit_price(pre_close: float, pct: float) -> float:
    """涨停价 = ``pre_close * (1 + pct)``。

    ⚠ 面板的 ``pre_close`` 是**前复权**价，不是交易所挂牌价 ⇒ ⛔ 不能按 0.01 元
    做 half-up 取整（那会把复权价的边界挪走）。比较时用 brief 的
    ``close >= 涨停价 * (1 - 1e-6)``。
    """
    return float(pre_close) * (1.0 + float(pct))


def _load_live_panel(market_db: str, as_of: str, terms: list[dict],
                     universe: str) -> tuple[pd.DataFrame, list[str], int]:
    """The windowed panel ending at ``as_of``; never touches the seal.

    ``load_panel(assert_end=None)`` is intentional: the sealed holdout is a
    research-evaluation protocol. Live screening is not an evaluation and the
    research ledger is untouched.
    """
    conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
    try:
        dates = _window_dates(conn, as_of)
        codes = conn.execute(
            "SELECT COUNT(DISTINCT code) FROM stock_daily_qfq WHERE date=?",
            (as_of,)).fetchone()[0]
        if codes < MIN_AS_OF_CODES:
            raise IncompleteQfq(f"as_of codes={codes} < {MIN_AS_OF_CODES}")
    finally:
        conn.close()
    if not dates:
        return pd.DataFrame(), [], 0
    start = dates[0]
    df = load_panel(start, as_of, _required_columns(terms),
                    universe=universe, db_path=market_db, assert_end=None)
    print(f"[selection] purpose=live_screen window {start}..{as_of} "
          f"rows={len(df)}", file=sys.stderr)
    return df, dates, len(df)


def _apply_filters(as_of_df: pd.DataFrame, dates: list[str], as_of: str,
                   filters: dict, age_map: dict[str, int]) -> tuple[pd.DataFrame, dict, bool]:
    counts: dict[str, int] = {
        "universe_n": int(len(as_of_df)),
        "universe_rows": int(len(as_of_df)),
    }
    df = as_of_df.copy()
    survivor = False

    # Listing age in **trading days on the full calendar** (list_date may be
    # missing in old rows -> keep and count, never silently drop).
    min_days = int(filters["min_list_days"])
    list_dates = (pd.to_datetime(df["list_date"], errors="coerce")
                  if "list_date" in df else pd.Series(pd.NaT, index=df.index))
    keep = []
    missing_list_date = 0
    for idx, value in list_dates.items():
        if pd.isna(value):
            missing_list_date += 1
            keep.append(idx)
            continue
        iso = str(pd.Timestamp(value).date())
        age = age_map.get(iso)
        if age is None:
            keep.append(idx)  # cannot judge -> keep, but the bias flag is set
            survivor = True
            continue
        if age < min_days:
            continue
        keep.append(idx)
    df = df.loc[keep]
    counts["list_date_missing"] = missing_list_date
    counts["after_min_list_days"] = int(len(df))
    counts["list_days_removed"] = counts["universe_rows"] - counts["after_min_list_days"]

    # 3) ST first, then delisting (brief 的顺序)。
    if filters["exclude_st"]:
        is_st = df["is_st"].fillna(False).astype(bool)
        df = df.loc[~is_st]
        survivor = True
    counts["after_st"] = int(len(df))
    counts["st_removed"] = counts["after_min_list_days"] - counts["after_st"]

    if "delist_date" in df:
        delisted = pd.to_datetime(df["delist_date"], errors="coerce") <= pd.Timestamp(as_of)
        df = df.loc[~delisted.fillna(False)]
    counts["after_delist"] = int(len(df))
    counts["delist_removed"] = counts["after_st"] - counts["after_delist"]

    # 4) 涨停剔除；跌停只计数（brief：保留）。
    blocked = []
    no_pre = 0
    down_kept = 0
    exclude_up = bool(filters["exclude_limit_up"])
    for idx, row in df.iterrows():
        pre = row.get("pre_close")
        close = row.get("close")
        if pd.isna(pre) or pd.isna(close) or float(pre) <= 0:
            no_pre += 1
            continue
        pct = limit_pct(str(row["symbol"]), bool(row.get("is_st") or False),
                        as_of, row.get("list_date"))
        if float(close) <= _limit_price(float(pre), -pct) * (1.0 + 1e-6):
            down_kept += 1
        if exclude_up and float(close) >= _limit_price(float(pre), pct) * (1.0 - 1e-6):
            blocked.append(idx)
    if blocked:
        df = df.drop(index=blocked)
    counts["limit_up_removed"] = len(blocked)
    counts["limit_up_excluded"] = len(blocked)
    counts["limit_down_kept"] = down_kept
    counts["pre_close_missing"] = no_pre
    counts["after_limit_up"] = int(len(df))

    # 5) 当日流动性 / 价格。停牌/无当日行由 run_screen 从宇宙差集里计。
    before = len(df)
    if "amount" in df:
        amount = pd.to_numeric(df["amount"], errors="coerce")
        df = df.loc[amount.fillna(-1.0) >= float(filters["min_amount"])]
    counts["after_min_amount"] = int(len(df))
    counts["min_amount_removed"] = before - counts["after_min_amount"]

    before = len(df)
    if "close" in df:
        close = pd.to_numeric(df["close"], errors="coerce")
        df = df.loc[(close > 0) & (close <= float(filters["max_price"]))]
    counts["after_max_price"] = int(len(df))
    counts["max_price_removed"] = before - counts["after_max_price"]
    counts["filtered_n"] = int(len(df))
    return df, counts, survivor


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _default_out_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "logs" / "selection"


def _panel_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "logs" / "research" / "panel"


# ── 逐项 source_table（brief 只要求「这个词来自哪张表」，⛔ 不做引用图）──────
_INPUT_TABLES = {
    "close_nom": "stock_daily",
    "pb_bs": "valuation_baostock_hist",
    "ps_ttm": "valuation_baostock_hist",
    "pcf_ncf": "valuation_baostock_hist",
    "inst_net": "dragon_tiger_seat",
    "insider_net": "insider_trades",
    "block_wp": "block_trades",
    "block_amt": "block_trades",
    "block_inst_net": "block_trades",
    "holder_change": "holder_number",
    "main_net": "money_flow_daily",
    "super_large": "money_flow_daily",
    "large": "money_flow_daily",
    "analyst_score": "analyst_rating",
    "analyst_tp": "analyst_rating",
    "upgrade": "analyst_rating",
    "downgrade": "analyst_rating",
}
_FAMILY_TABLES = {
    "价格": "stock_daily_qfq",
    "量价": "stock_daily_qfq",
    "估值": "stock_daily_qfq",
    "规模": "stock_daily_qfq",
    "结构": "stocks",
    "分类": "stocks",
    "基本面": "fundamental_indicators",
    "基本面PIT": "finance_pit",
}


def _source_tables(inputs: list[str]) -> str:
    """因子输入列 → 源表名（多项用 ``+`` 连接）。"""
    tables: list[str] = []
    for col in inputs:
        if col.startswith("ths_"):
            table = "ths_income_statements+ths_balance_sheets"
        elif col.startswith("fpit_"):
            table = "finance_pit"
        else:
            table = (_INPUT_TABLES.get(col)
                     or _FAMILY_TABLES.get(COLUMN_FAMILIES.get(col, "")))
        if table and table not in tables:
            tables.append(table)
    return "+".join(tables) if tables else "unknown"


def _num_or_none(value) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _raw_value_maps(panel: pd.DataFrame, terms: list[dict],
                    as_of: str) -> list[dict]:
    """每项因子的 as-of 原始值（``terms[].value``）；transform 仍走同一 helper。"""
    work = panel.copy()
    work["date"] = pd.to_datetime(work["date"]).astype("datetime64[ns]")
    work["symbol"] = work["symbol"].astype(str)
    work = work.rename(columns={"symbol": "code"})
    work = work.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)
    mask = work["date"] == pd.Timestamp(as_of)
    out: list[dict] = []
    for term in terms:
        raw = fl.compute_factor(work, term["factor"], term["params"])
        vals = pd.to_numeric(pd.Series(np.asarray(raw)), errors="coerce")
        vals.index = work.index
        out.append(dict(zip(work.loc[mask, "code"].astype(str), vals[mask])))
    return out


def _result(ok: bool, reason: str | None, rows: list[dict],
            meta: dict) -> dict:
    """brief 的顶层形状：``ok/reason/as_of/spec_hash/rows/meta`` 永远齐全。"""
    return {
        "ok": bool(ok),
        "reason": reason,
        "as_of": meta.get("as_of"),
        "spec_hash": meta.get("spec_hash"),
        "rows": rows,
        "meta": meta,
    }


def _latest_pointer(result: dict) -> dict:
    """``latest.json`` 只是指针（⛔ 不再复制整份 canonical）。"""
    meta = result["meta"]
    return {
        "as_of": result["as_of"],
        "path": f"{result['as_of']}.json",
        "spec_hash": result["spec_hash"],
        "ok": result["ok"],
        "reason": result["reason"],
        "coverage": meta.get("coverage"),
        "n_rows": len(result["rows"]),
    }


def _summary(result: dict, *, mode: str = "close", partial_day: bool = False,
             panel_filename: str = "selection.json") -> dict:
    """Panel summary (all ranked rows, no terms) with window provenance."""
    meta = result["meta"]
    return {
        "ok": result["ok"],
        "reason": result["reason"],
        "as_of": meta["as_of"],
        "spec_hash": meta["spec_hash"],
        "generated_at": meta["generated_at"],
        "coverage": meta["coverage"],
        "survivorship_bias": meta.get("survivorship_bias"),
        "filter_counts": meta.get("filter_counts"),
        "mode": mode,
        "partial_day": bool(partial_day),
        "panel_filename": panel_filename,
        "rows": [{k: row.get(k) for k in
                  ("symbol", "name", "score", "close", "amount", "industry")}
                 for row in result["rows"]],
    }


def registry_states(market_db: str, factors: list[str]) -> dict[str, str]:
    """``factor -> state``；表缺失/未知因子 ⇒ ``missing``（fail closed）。"""
    states = {f: "missing" for f in factors}
    try:
        conn = sqlite3.connect(f"file:{market_db}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT factor, state FROM factor_registry").fetchall()
        finally:
            conn.close()
    except sqlite3.Error:
        return states
    for factor, state in rows:
        if str(factor) in states:
            states[str(factor)] = str(state)
    return states


def run_screen(spec: dict, *, market_db: str | None = None,
               out_dir: str | None = None, panel_dir: str | None = None,
               dry_run: bool = False,
               registry_gate: bool = False,
               panel_override: "pd.DataFrame | None" = None,
               panel_dates: list[str] | None = None,
               panel_filename: str = "selection.json") -> dict:
    """Run one screen and (unless ``dry_run``) persist the canonical output.

    返回 brief 的顶层形状 ``{ok, reason, as_of, spec_hash, rows, meta}``；
    ``ok=False``（``empty_universe`` / ``low_coverage`` / ``no_as_of_rows``）时
    ``rows == []`` —— ⛔ 不把空排名当成功。
    """
    spec = validate_screen_spec(spec)
    as_of = spec["as_of"]
    db = market_db or os.environ.get("FINAGENT_MARKET_DB") or \
        r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
    if registry_gate:
        factors = [t["factor"] for t in spec["score"]["terms"]]
        states = registry_states(db, factors)
        allowed = {"observing", "live"}
        bad = {f: s for f, s in states.items() if s not in allowed}
        if bad:
            return _result(False, "no_eligible_factors", [], {
                "as_of": as_of, "registry_states": states,
                "rejected_factors": bad,
                "note": "registry_gate is opt-in; refusing dead/untested/missing",
            })
    if panel_override is not None:
        panel = panel_override
        dates = panel_dates or sorted(
            str(d) for d in panel["date"].astype(str).unique())
        panel_rows = int(len(panel))
    else:
        panel, dates, panel_rows = _load_live_panel(
            db, as_of, spec["score"]["terms"], spec["universe"])
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    base_meta = {
        "as_of": as_of,
        "spec_hash": screen_hash(spec),
        "generated_at": now,
        "purpose": "live_screen",
        "window_start": dates[0] if dates else None,
        "calendar_n": len(dates),
        "panel_rows": panel_rows,
        "universe_n": 0,
        # 顾问裁决：universe = as_of 当日有成交的代码（含之后退市者），
        # ⛔ 不用当前 stocks 快照。
        "universe_source": "as_of_traded",
        "survivorship_bias": True,  # industry/ST are current snapshots
        "limited_pit": [
            "universe = as_of 当日 stock_daily_qfq 有成交（amount>0）的代码，"
            "含之后才退市的股票",
            "industry = stocks.industry_sw_l1 当前快照（无 PIT）",
            "is_st = 当前名称前缀（无历史 PIT）",
            "禁止把本输出当作历史标签或做历史归因（survivorship_bias=true）",
        ],
        "coverage": 0.0,
        "engine": "selection.screener",
    }
    try:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            row = c.execute("SELECT MAX(report_date) FROM analyst_rating"
                            ).fetchone()
            base_meta["analyst_report_max_date"] = row[0] if row else None
        finally:
            c.close()
    except sqlite3.Error:
        base_meta["analyst_report_max_date"] = None
    if panel.empty:
        base_meta["filter_counts"] = {
            "universe_n": 0, "universe_rows": 0,
            "suspended_removed": 0, "no_daily_row_removed": 0, "filtered_n": 0,
        }
        return _result(False, "no_data", [], base_meta)

    as_of_df = panel[panel["date"] == pd.Timestamp(as_of)].copy()
    if as_of_df.empty:
        base_meta["filter_counts"] = {
            "universe_n": 0, "universe_rows": 0,
            "suspended_removed": 0, "no_daily_row_removed": 0, "filtered_n": 0,
        }
        return _result(False, "no_as_of_rows", [], base_meta)

    # Universe = as_of 当日**有成交**的代码。有行但 amount<=0/NaN 的按停牌计数
    # （suspended_removed），⛔ 不静默混进宇宙。
    if "amount" in as_of_df.columns:
        traded = pd.to_numeric(as_of_df["amount"], errors="coerce").fillna(0.0) > 0
        suspended = int((~traded).sum())
        universe_df = as_of_df.loc[traded].copy()
    else:
        suspended = 0
        universe_df = as_of_df
    universe_set = set(universe_df["symbol"].astype(str))
    base_meta["universe_n"] = len(universe_set)
    if universe_df.empty:
        base_meta["filter_counts"] = {
            "universe_n": 0, "universe_rows": 0,
            "suspended_removed": suspended, "no_daily_row_removed": 0,
            "filtered_n": 0,
        }
        return _result(False, "empty_universe", [], base_meta)

    age_map = _listing_ages(
        db, as_of,
        (universe_df["list_date"].tolist() if "list_date" in universe_df else []))
    filtered, counts, survivor = _apply_filters(
        universe_df, dates, as_of, spec["filters"], age_map)
    counts["universe_n"] = len(universe_set)
    counts["universe_rows"] = int(len(universe_df))
    counts["suspended_removed"] = suspended
    counts["no_daily_row_removed"] = 0  # 宇宙按定义全部有当日行
    counts["filtered_n"] = int(len(filtered))
    base_meta["filter_counts"] = counts
    # industry / is_st 都是当前快照（无历史 PIT）⇒ 本结果始终带幸存者偏差标记。
    base_meta["survivorship_bias"] = True
    if filtered.empty:
        return _result(False, "empty_universe", [], base_meta)

    # ⚠ Rank on the **un-winsorized** composite. Winsorizing first clips the
    # top 1% (~60 names in a 6k universe) to the same value; with top_n=20 the
    # entire selection would be a tie and the "ranking" would be the stable
    # sort order. The spec's winsor is still applied for display only.
    matrix = score_matrix_from_terms(
        panel, spec["score"]["terms"], winsor=(0.0, 1.0))
    if pd.Timestamp(as_of) not in matrix.index:
        return _result(False, "no_as_of_rows", [], base_meta)
    raw_scores = matrix.loc[pd.Timestamp(as_of)]
    w_lo, w_hi = spec["score"]["winsor"]
    if w_lo > 0.0 or w_hi < 1.0:
        display_scores = raw_scores.clip(
            raw_scores.quantile(w_lo), raw_scores.quantile(w_hi))
    else:
        display_scores = raw_scores
    symbols = filtered["symbol"].astype(str).tolist()
    eligible = pd.Series(raw_scores.reindex(symbols).to_numpy(), index=symbols)
    coverage = float(eligible.notna().mean()) if len(eligible) else 0.0
    base_meta["coverage"] = round(coverage, 6)
    if coverage < MIN_COVERAGE:
        return _result(False, "low_coverage", [], base_meta)

    # 逐项解释：value = as-of 原始值；z 走**同一** helper（权重 1，不裁剪）；
    # contribution = weight * z。⚠ winsor 会裁剪总分，所以 score 是裁剪后的值，
    # 而 sum(contribution) 是裁剪前的值 —— 未触发裁剪时两者严格相等。
    term_mats = [
        score_matrix_from_terms(panel, [term], winsor=(0.0, 1.0))
        .loc[pd.Timestamp(as_of)]
        for term in spec["score"]["terms"]
    ]
    raw_maps = _raw_value_maps(panel, spec["score"]["terms"], as_of)
    source_tables = [
        _source_tables(fl.FACTORS[term["factor"]]["inputs"])
        for term in spec["score"]["terms"]
    ]
    term_cov = {}
    for term in spec["score"]["terms"]:
        need = fl.FACTORS[term["factor"]]["inputs"]
        if need:
            term_cov[term["factor"]] = round(
                float(as_of_df[need].notna().all(axis=1).mean())
                if not as_of_df.empty else 0.0, 6)
        else:
            term_cov[term["factor"]] = 1.0
    base_meta["term_coverage"] = term_cov
    ranked = eligible.dropna().sort_values(ascending=False).head(spec["top_n"])
    if len(ranked) < int(spec["top_n"]):
        base_meta["eligible_n"] = int(eligible.notna().sum())
        return _result(False, "insufficient_eligible", [], base_meta)
    names = _name_map(db, ranked.index.tolist())
    rows = []
    by_symbol = filtered.set_index(filtered["symbol"].astype(str))
    for symbol, score in ranked.items():
        src = by_symbol.loc[symbol]
        terms_out = []
        for term, zmat, raw_map, source_table in zip(
                spec["score"]["terms"], term_mats, raw_maps, source_tables):
            z = _num_or_none(zmat.get(symbol))
            contribution = (float(term["weight"]) * z) if z is not None else None
            terms_out.append({
                "factor": term["factor"],
                "value": _num_or_none(raw_map.get(symbol)),
                "z": z,
                "contribution": contribution,
                "source_table": source_table,
            })
        rows.append({
            "symbol": symbol,
            "name": names.get(symbol, ""),
            "score": float(score),
            "score_winsorized": _num_or_none(display_scores.get(symbol)),
            "close": _num_or_none(src.get("close")),
            "amount": _num_or_none(src.get("amount")),
            "industry": str(src.get("industry") or "unknown"),
            "terms": terms_out,
        })

    result = _result(True, None, rows, base_meta)
    if not dry_run:
        out = Path(out_dir) if out_dir is not None else _default_out_dir()
        _atomic_write(out / f"{as_of}.json", _canonical(result) + "\n")
        # latest.json 只是指针：canonical 只有 <as_of>.json 一份。
        _atomic_write(out / "latest.json",
                      _canonical(_latest_pointer(result)) + "\n")
        panel_path = Path(panel_dir) if panel_dir is not None else _panel_dir()
        mode = ("premarket" if "premarket" in panel_filename else
                "intraday" if "intraday" in panel_filename else "close")
        _atomic_write(panel_path / panel_filename,
                      _canonical(_summary(
                          result, mode=mode,
                          partial_day=(mode == "intraday"),
                          panel_filename=panel_filename)) + "\n")
    return result


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="PIT-aware explainable screener")
    parser.add_argument("--date", default=None,
                        help="as_of（缺省：spec 自带；无 spec 则今天）")
    parser.add_argument("--spec", default=None, help="screen spec JSON file")
    parser.add_argument("--top", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--db", default=None)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--panel-dir", default=None)
    parser.add_argument("--registry-gate", action="store_true",
                        help="只允许 factor_registry 的 observing/live 因子")
    args = parser.parse_args(argv)

    if args.spec:
        try:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"ERROR: 读不了 spec: {exc}", file=sys.stderr)
            return 2
        if not isinstance(spec, dict):
            print("ERROR: spec 顶层须为 dict", file=sys.stderr)
            return 2
        if args.date is not None:
            spec["as_of"] = args.date       # --date 显式覆盖 spec.as_of
    else:
        spec = dict(DEFAULT_SPEC,
                    as_of=args.date or date.today().isoformat())
    if args.top is not None:
        spec = dict(spec, top_n=args.top)
    try:
        result = run_screen(spec, market_db=args.db, out_dir=args.out_dir,
                            panel_dir=args.panel_dir, dry_run=args.dry_run,
                            registry_gate=args.registry_gate)
    except IncompleteQfq as exc:
        print(json.dumps({"ok": True, "status": "skipped_incomplete_qfq",
                          "detail": str(exc)}, ensure_ascii=False))
        return 0
    except (ScreenSpecInvalid, ScreenDataError, sqlite3.Error, OSError,
            ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"ok": result["ok"], "reason": result["reason"],
                      "as_of": result["meta"].get("as_of"),
                      "coverage": result["meta"].get("coverage"),
                      "rows": len(result["rows"])}, ensure_ascii=False))
    if not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
