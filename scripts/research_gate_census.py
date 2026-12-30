# -*- coding: utf-8 -*-
"""研究翼 R3 — **闸门普查**（反机制自转）。

    python scripts/research_gate_census.py \
        --market-db <market_data.db> --research-db <ledger.db> \
        --out docs/research-gate-census-YYYYMMDD.md [--json <path>]

## 它回答的问题

「整套研究机制里，**有没有一道闸在结构上排除了一切**？」——即：某道闸的通过率
< 5%，且「距阈值的余量中位数」远离阈值（不是贴着线输，而是**离得很远**）。
这种闸不是运维噪声，而是**研究结论**：该闸在当前数据/口径下不可能通过，继续
在里面扫 trial 只是在**烧预算**。

## 两个只读数据源

| 源 | 表 | 读什么 |
|---|---|---|
| 市场库 | ``factor_hypotheses`` | ``status`` / ``metrics``（JSON：``verdict`` / ``gates`` / ``failed_gates`` / 数值字段） |
| 研究台账 | ``research_experiments`` | ``verdict`` / ``gate_margins_json``（``{gate: {value,threshold,margin,passed}}`` 或旧形状标量 margin） |

⚠ **两条连接都 ``mode=ro``**：本脚本不建表、不迁移、不写任何库。台账 schema 由
R1 的 ``ledger.init_schema`` 负责；这里只读已有行。

## 「结构上排除一切」的判据（写死，可被测试咬）

- ``pass_rate < 0.05``（``STRUCTURAL_PASS_RATE``）；
- **``judged >= 5``**（``MIN_STRUCTURAL_JUDGED``）——0/1、0/3 只写
  ``insufficient_n (n=N)``，⛔ 不出结构结论；
- ``margin`` 中位数 **在失败侧**（本仓 ``margin`` 约定「正 = 有余量」⇒ 失败侧为负）；
- ``|margin 中位数| >= far_band``：
  - 阈值非零：``far_band = 0.5 * |threshold|``；
  - 阈值为 0 / 缺阈值：``far_band = 0.5 * median(|value|)``
    （⚠ 这是**较弱**的口径：0 阈值没有「远离」的天然尺度，只能拿该闸自己的
      量级当尺；报告里会显式标 ``weak_scale``）。

⚠ 判据只对**能取到数值**的闸适用；``train/test同号`` / ``缺失机制随机`` /
``数据契约`` 这类布尔闸没有 margin，不进结构结论（它们仍参与 fail 计数）。

## 空输入

两个源**都没有行** ⇒ 报告写 ``NO_DATA``、**rc=2**。⛔ 空库不是「全部通过」：
没有数据就没有结论。只有一个源为空 ⇒ 该源写 ``NO_DATA``，另一源照常统计，rc=0。

## 退出码

| rc | 含义 |
|---|---|
| 0 | 有数据并已产出报告（可能含结构排除结论） |
| 2 | 两源皆空 / 输入路径不存在 / 读库失败 |
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import statistics
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    # 直接 ``python scripts/research_gate_census.py`` 时 ``src`` 不在 sys.path
    # （sys.path[0] 是 scripts/）。阈值常量从 ``src.agent.factor_backtester`` 导入，
    # ⛔ 不在本脚本手抄一份（两处会漂移）。
    sys.path.insert(0, str(_REPO_ROOT))

__all__ = [
    "FAR_MARGIN_FRACTION",
    "MIN_STRUCTURAL_JUDGED",
    "STRUCTURAL_PASS_RATE",
    "build_report",
    "main",
    "read_factor_hypotheses",
    "read_research_experiments",
]

#: 通过率低于此值 ⇒ 才可能被判「结构上排除一切」。
STRUCTURAL_PASS_RATE = 0.05
#: 「远离阈值」的带宽（相对 |threshold| 或 median|value| 的比例）。
FAR_MARGIN_FRACTION = 0.5
#: 结构结论的最小可判分母：0/1、0/3 只能写 ``insufficient_n``，⛔ 不写研究结论。
MIN_STRUCTURAL_JUDGED = 5

_RC_OK, _RC_ENV = 0, 2


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v: Any) -> float | None:
    if _is_num(v) and math.isfinite(float(v)):
        return float(v)
    return None


def _median(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None and math.isfinite(float(v))]
    return float(statistics.median(vals)) if vals else None


def _median_abs(values: list[float]) -> float | None:
    vals = [abs(float(v)) for v in values if v is not None and math.isfinite(float(v))]
    return float(statistics.median(vals)) if vals else None


def _pct(num: int, den: int) -> float | None:
    return float(num) / float(den) if den else None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ro_connect(path: Path) -> sqlite3.Connection:
    """``mode=ro`` 连接；文件不存在 ⇒ FileNotFoundError。⛔ 不改/不建库。"""
    if not path.exists():
        raise FileNotFoundError(f"数据库不存在：{path}")
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10)
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(r[1]) for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _parse_json(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return None


# ── factor_hypotheses ───────────────────────────────────────────────────────
def _verdict_of(metrics: Any) -> str:
    """纯串 / ``{"verdict": "PASS"}`` / ``{"verdict": {...}}`` 三种历史形状。"""
    if not isinstance(metrics, dict):
        return "unknown"
    v = metrics.get("verdict")
    if isinstance(v, dict):
        v = v.get("verdict")
    return str(v) if isinstance(v, str) and v else "unknown"


def _gate_payload(metrics: dict) -> tuple[dict, list, list]:
    """两种历史形状：

    - 新：``{"verdict": {"verdict":..., "gates":[...], "failed_gates":[...], "dsr":...}}``
    - 旧：``{"verdict": "FAIL", "gates":[...], "failed_gates":[...]}``
    """
    v = metrics.get("verdict")
    vd = v if isinstance(v, dict) else {}
    gates = vd.get("gates") if isinstance(vd.get("gates"), list) else metrics.get("gates")
    failed = (vd.get("failed_gates") if isinstance(vd.get("failed_gates"), list)
              else metrics.get("failed_gates"))
    return (vd,
            gates if isinstance(gates, list) else [],
            failed if isinstance(failed, list) else [])


def _factor_gate_numeric(name: str, metrics: dict) -> tuple[float | None, float | None, str]:
    """从 metrics 取该闸的 ``(value, threshold, direction)``。

    ``direction``：``ge``（越大越好）/ ``le``（越小越好）/ ``bool``（无数值）。
    ⚠ 阈值常量优先从 ``factor_backtester`` 导入（⛔ 不手抄，避免两处漂移）；
      ``0.05`` / ``0.75`` 是 ``_verdict`` 里逐字写死的字面量，这里按闸名解析。
    """
    te = metrics.get("test") if isinstance(metrics.get("test"), dict) else {}
    full = metrics.get("full") if isinstance(metrics.get("full"), dict) else {}
    stab = metrics.get("stability") if isinstance(metrics.get("stability"), dict) else {}
    vs = metrics.get("vs_best_single") if isinstance(metrics.get("vs_best_single"), dict) else {}
    vd, _gates, _failed = _gate_payload(metrics)

    if name.startswith("test超额>0且|t|>=2"):
        # 迁移行把同一读数放在顶层 ``test_excess``（见 metrics._migration）。
        return _finite(te.get("excess_per_horizon", metrics.get("test_excess"))), 0.0, "ge"
    if name.startswith("test动态成本后净超额显著为正"):
        return _finite(te.get("excess_net_per_horizon")), 0.0, "ge"
    if name.startswith("test扣费仍正"):
        # 旧闸：test 超额 > 双边摩擦。阈值从 factor_backtester 导入（⛔ 不手抄）。
        from src.agent.factor_backtester import ROUNDTRIP_COST
        return _finite(te.get("excess_per_horizon")), float(ROUNDTRIP_COST), "ge"
    if name.startswith("train/test同号"):
        return None, None, "bool"
    if name.startswith("子区间符号一致>="):
        return _finite(stab.get("sign_consistent_frac")), 0.75, "ge"
    if name.startswith("置换p<0.05"):
        return _finite(metrics.get("p_value_permuted")), 0.05, "le"
    if name.startswith("vs最强单分量有增量"):
        return _finite(vs.get("increment")), 0.0, "ge"
    if name.startswith("DSR>=0.95"):
        from src.agent.factor_backtester import _DSR_MIN_PROB
        dsr = vd.get("dsr", metrics.get("dsr"))
        return _finite(dsr), float(_DSR_MIN_PROB), "ge"
    if name.startswith("覆盖>=20%"):
        from src.agent.factor_backtester import COVERAGE_MIN
        cov = full.get("coverage", te.get("coverage", metrics.get("coverage")))
        return _finite(cov), float(COVERAGE_MIN), "ge"
    if name.startswith("容量闸门"):
        from src.agent.factor_backtester import CAPACITY_MIN_AMOUNT
        cap = full.get("capacity_med_amount", te.get("capacity_med_amount"))
        return _finite(cap), float(CAPACITY_MIN_AMOUNT), "ge"
    return None, None, "bool"


def _margin(value: float | None, threshold: float | None, direction: str) -> float | None:
    if value is None or threshold is None:
        return None
    if direction == "ge":
        return value - threshold
    if direction == "le":
        return threshold - value
    return None


def read_factor_hypotheses(conn: sqlite3.Connection) -> dict:
    """读 ``factor_hypotheses``（只读）：status/verdict 分布 + 每闸 fail 计数与 margin。"""
    out: dict[str, Any] = {
        "rows": 0, "table": False, "status_counts": {}, "verdict_counts": {},
        "unparsable_metrics": 0, "gates": {},
    }
    if not _table_exists(conn, "factor_hypotheses"):
        return out
    out["table"] = True
    cols = _columns(conn, "factor_hypotheses")

    def expr(name: str) -> str:
        return name if name in cols else "NULL"

    rows = conn.execute(
        f"SELECT id, {expr('status')}, {expr('factor')}, {expr('metrics')} "
        "FROM factor_hypotheses ORDER BY id").fetchall()
    out["rows"] = len(rows)

    status_counts: dict[str, int] = {}
    verdict_counts: dict[str, int] = {}
    gates: dict[str, dict[str, Any]] = {}

    for _id, status, _factor, raw_metrics in rows:
        status_counts[str(status) if status else "unknown"] = \
            status_counts.get(str(status) if status else "unknown", 0) + 1
        metrics = _parse_json(raw_metrics)
        if raw_metrics not in (None, "") and metrics is None:
            out["unparsable_metrics"] += 1
            continue
        if not isinstance(metrics, dict):
            metrics = {}
        verdict = _verdict_of(metrics)
        verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1

        _vd, gate_list, failed = _gate_payload(metrics)
        complete = bool(gate_list)      # 有完整 gates 列表时才谈得上 pass 率
        observed: list[tuple[str, bool | None]] = []
        if complete:
            for item in gate_list:
                if isinstance(item, dict) and isinstance(item.get("gate"), str):
                    observed.append((item["gate"], item.get("pass") if isinstance(
                        item.get("pass"), bool) else None))
        else:
            # 只有 failed_gates（迁移行）⇒ 只能记失败。⚠ **judged 不增加**：
            #   我们不知道分母，⛔ 不许把「1 次失败 / 1 次已知失败」写成 0% pass 率。
            observed = [(str(n), False) for n in failed]

        for name, passed in observed:
            g = gates.setdefault(name, {"observed": 0, "passed": 0, "failed": 0,
                                        "judged": 0, "margins": [], "values": [],
                                        "thresholds": [], "direction": None})
            g["observed"] += 1
            if passed is True:
                g["passed"] += 1
                if complete:
                    g["judged"] += 1
            elif passed is False:
                g["failed"] += 1
                if complete:
                    g["judged"] += 1
            value, threshold, direction = _factor_gate_numeric(name, metrics)
            if g["direction"] is None:
                g["direction"] = direction
            margin = _margin(value, threshold, direction)
            if margin is not None:
                g["margins"].append(margin)
            if value is not None:
                g["values"].append(value)
            if threshold is not None:
                g["thresholds"].append(threshold)

    out["status_counts"] = dict(sorted(status_counts.items()))
    out["verdict_counts"] = dict(sorted(verdict_counts.items()))
    out["gates"] = {name: _summarize_gate(g) for name, g in sorted(gates.items())}
    return out


# ── research_experiments ────────────────────────────────────────────────────
def _gate_record(raw: Any) -> dict | None:
    """兼容 ``{passed,value,threshold,margin}`` 与旧形状标量 margin。"""
    if isinstance(raw, dict):
        margin = _finite(raw.get("margin"))
        passed = raw.get("passed") if isinstance(raw.get("passed"), bool) else None
        return {
            "passed": passed,
            "value": _finite(raw.get("value")),
            "threshold": _finite(raw.get("threshold")),
            "margin": margin,
        }
    m = _finite(raw)
    if m is None:
        return None
    return {"passed": None, "value": None, "threshold": None, "margin": m}


def read_research_experiments(conn: sqlite3.Connection) -> dict:
    """读 ``research_experiments``（只读）：verdict 分布 + 每闸 passed 率与 margin 中位。"""
    out: dict[str, Any] = {"rows": 0, "table": False, "verdict_counts": {},
                           "unparsable_gate_margins": 0, "gates": {}}
    if not _table_exists(conn, "research_experiments"):
        return out
    out["table"] = True
    cols = _columns(conn, "research_experiments")

    def expr(name: str) -> str:
        return name if name in cols else "NULL"

    rows = conn.execute(
        f"SELECT {expr('experiment_id')}, {expr('verdict')}, {expr('gate_margins_json')} "
        "FROM research_experiments").fetchall()
    out["rows"] = len(rows)

    verdict_counts: dict[str, int] = {}
    gates: dict[str, dict[str, Any]] = {}
    for _eid, verdict, raw_margins in rows:
        v = str(verdict) if verdict else "unknown"
        verdict_counts[v] = verdict_counts.get(v, 0) + 1
        parsed = _parse_json(raw_margins)
        if raw_margins not in (None, "") and parsed is None:
            out["unparsable_gate_margins"] += 1
            continue
        if not isinstance(parsed, dict):
            continue
        for name, raw in parsed.items():
            rec = _gate_record(raw)
            if rec is None:
                continue
            g = gates.setdefault(str(name), {"observed": 0, "passed": 0, "failed": 0,
                                             "judged": 0, "margins": [], "values": [],
                                             "thresholds": [], "direction": "ge"})
            g["observed"] += 1
            if rec["passed"] is True:
                g["passed"] += 1
                g["judged"] += 1
            elif rec["passed"] is False:
                g["failed"] += 1
                g["judged"] += 1
            if rec["margin"] is not None:
                g["margins"].append(rec["margin"])
            if rec["value"] is not None:
                g["values"].append(rec["value"])
            if rec["threshold"] is not None:
                g["thresholds"].append(rec["threshold"])

    out["verdict_counts"] = dict(sorted(verdict_counts.items()))
    out["gates"] = {name: _summarize_gate(g) for name, g in sorted(gates.items())}
    return out


# ── 统计 / 结构判定 ─────────────────────────────────────────────────────────
def _summarize_gate(g: dict) -> dict:
    judged = int(g.get("judged") or 0)
    passed = int(g["passed"])
    # ⚠ 旧形状（只有 failed_gates）⇒ judged=0 ⇒ pass 率不可计算，⛔ 不写成 0%。
    pass_rate = _pct(passed, judged) if judged else None
    margins = g["margins"]
    margin_median = _median(margins)
    threshold_median = _median(g["thresholds"])
    value_abs_median = _median_abs(g["values"])
    summary = {
        "observed": int(g["observed"]),
        "passed": passed,
        "failed": int(g["failed"]),
        "judged": judged,
        "pass_rate": pass_rate,
        "margin_median": margin_median,
        "margin_abs_median": _median_abs(margins),
        "threshold_median": threshold_median,
        "value_abs_median": value_abs_median,
        "direction": g.get("direction"),
    }
    structural, scale, status = _structural_gate(summary)
    summary["structurally_excluding"] = structural
    summary["far_scale"] = scale
    summary["structural_status"] = status
    return summary


def _structural_gate(summary: dict) -> tuple[bool, str | None, str | None]:
    """``(is_structural, scale_kind, status)``；判据见模块 docstring。

    ⚠ **最小分母**：``judged < MIN_STRUCTURAL_JUDGED`` 时即使 0/1 且 margin
    远离阈值，也**不允许**输出「结构上排除一切」——那是样本不足，不是研究结论。
    status ∈ {"structural", "insufficient_n", "not_far", None}。
    """
    pass_rate = summary.get("pass_rate")
    judged = int(summary.get("judged") or 0)
    if pass_rate is None or pass_rate >= STRUCTURAL_PASS_RATE:
        return False, None, None
    if judged < MIN_STRUCTURAL_JUDGED:
        return False, None, "insufficient_n"
    med = summary.get("margin_median")
    if med is None or med >= 0:
        return False, None, "not_far"
    threshold = summary.get("threshold_median")
    if threshold is not None and abs(threshold) > 0:
        band = FAR_MARGIN_FRACTION * abs(threshold)
        scale = "threshold"
    else:
        abs_value = summary.get("value_abs_median")
        if abs_value is None or abs_value <= 0:
            return False, None, "not_far"
        band = FAR_MARGIN_FRACTION * abs_value
        scale = "weak_scale"
    if abs(med) >= band:
        return True, scale, "structural"
    return False, None, "not_far"


# ── 报告 ────────────────────────────────────────────────────────────────────
def _fmt(v: Any, digits: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        if v != 0 and (abs(v) < 1e-3 or abs(v) >= 1e6):
            return f"{v:.3e}"
        return f"{v:.{digits}g}"
    return str(v)


def _fmt_rate(v: Any) -> str:
    return "—" if v is None else f"{float(v):.2%}"


def _cell(value: Any) -> str:
    """markdown 表格单元格：闸名里**含 ``|``**（如 ``|t|>=2``）⇒ 必须转义，
    否则这一行会被按列重新切开、看起来仍像正常表格（失败是静默的）。"""
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(_cell(c) for c in header) + " |",
             "|" + "|".join("---" for _ in header) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_cell(c) for c in row) + " |")
    return lines


def _structural_cell(s: dict) -> str:
    if s.get("structurally_excluding"):
        return "**是**（%s）" % s["far_scale"]
    if s.get("structural_status") == "insufficient_n":
        return "insufficient_n (n=%d)" % s["judged"]
    return ""


def _gate_table(gates: dict) -> list[str]:
    rows = []
    for name, s in gates.items():
        rows.append([
            name,
            s["failed"],
            s["judged"],
            _fmt_rate(s["pass_rate"]),
            _fmt(s["margin_median"]),
            _fmt(s["threshold_median"]),
            _structural_cell(s),
        ])
    return _table(
        ["闸", "fail 次数（含仅失败行）", "可判行", "pass 率", "margin 中位",
         "阈值中位", "结构上排除一切"],
        rows)


def _conclusions(market: dict, research: dict) -> list[str]:
    out: list[str] = []
    for source, data in (("factor_hypotheses", market),
                         ("research_experiments", research)):
        for name, s in data.get("gates", {}).items():
            if s.get("structurally_excluding"):
                out.append(
                    f"- `{source}` / **{name}**：pass 率 {_fmt_rate(s['pass_rate'])}"
                    f"（{s['passed']}/{s['judged']}，judged={s['judged']}），"
                    f"margin 中位 {_fmt(s['margin_median'])}，"
                    f"阈值中位 {_fmt(s['threshold_median'])} ⇒ "
                    "**该闸在结构上排除一切（研究结论，不是运维噪声）**")
    return out


def build_report(market: dict, research: dict, *, market_db: str,
                 research_db: str) -> tuple[str, dict]:
    """→ ``(markdown, json_payload)``。"""
    both_empty = market["rows"] == 0 and research["rows"] == 0
    today = date.today().isoformat()
    lines: list[str] = [f"# 研究闸门普查（{today}）", ""]

    if both_empty:
        lines += [
            "**NO_DATA** — 两个数据源都没有行：没有数据就没有结论。",
            "",
            f"- market-db: `{market_db}`（`factor_hypotheses` 行数 0）",
            f"- research-db: `{research_db}`（`research_experiments` 行数 0）",
            "",
            "⛔ 这不是「全部通过」：零行 ⇒ 任何 pass 率都不可计算。",
        ]
        payload = {
            "generated_at": _now_iso(), "report_date": today, "no_data": True,
            "market_db": market_db, "research_db": research_db,
            "factor_hypotheses": market, "research_experiments": research,
            "conclusions": [],
        }
        return "\n".join(lines) + "\n", payload

    lines += ["## 数据源", "",
              f"- market-db: `{market_db}`",
              f"- research-db: `{research_db}`",
              ""]

    # ── factor_hypotheses ──
    lines += ["## factor_hypotheses", ""]
    if market["rows"] == 0:
        lines += ["**NO_DATA** — `factor_hypotheses` 没有行。", ""]
    else:
        lines += [f"总行数 **{market['rows']}**"
                  + (f"；metrics 不可解析 {market['unparsable_metrics']} 行"
                     if market["unparsable_metrics"] else ""), ""]
        lines += ["### status 分布", ""]
        lines += _table(["status", "计数"],
                        [[k, v] for k, v in market["status_counts"].items()])
        lines += ["", "### verdict 分布", ""]
        lines += _table(["verdict", "计数"],
                        [[k, v] for k, v in market["verdict_counts"].items()])
        lines += ["", "### 每道闸", ""]
        lines += _gate_table(market["gates"]) if market["gates"] else ["（没有可识别的闸记录）"]
        lines += [""]

    # ── research_experiments ──
    lines += ["## research_experiments", ""]
    if research["rows"] == 0:
        lines += ["**NO_DATA** — `research_experiments` 没有行。", ""]
    else:
        lines += [f"总行数 **{research['rows']}**"
                  + (f"；gate_margins 不可解析 {research['unparsable_gate_margins']} 行"
                     if research["unparsable_gate_margins"] else ""), ""]
        lines += ["### verdict 分布", ""]
        lines += _table(["verdict", "计数"],
                        [[k, v] for k, v in research["verdict_counts"].items()])
        lines += ["", "### 每道闸", ""]
        lines += _gate_table(research["gates"]) if research["gates"] else ["（没有可识别的闸记录）"]
        lines += [""]

    # ── 结论 ──
    conclusions = _conclusions(market, research)
    lines += ["## 结论", ""]
    if conclusions:
        lines += conclusions
    else:
        lines += ["未发现「pass 率 <5% 且 margin 中位远离阈值」的闸（按本脚本的判据）。"]
    lines += [
        "",
        f"> 判据：pass 率 < {STRUCTURAL_PASS_RATE:.0%} 且 **judged ≥ {MIN_STRUCTURAL_JUDGED}**"
        f" 且 margin 中位在失败侧、"
        f"|margin 中位| ≥ {FAR_MARGIN_FRACTION:g}×|阈值|（阈值为 0 时用 {FAR_MARGIN_FRACTION:g}×median|value|，"
        "标为 weak_scale）。⛔ 布尔闸没有数值 margin，不参与该结论。",
        f"> 分母不足（judged < {MIN_STRUCTURAL_JUDGED}）时只写 ``insufficient_n (n=N)``，"
        "⛔ 不输出结构结论（0/1 的「远离」不是研究结论）。",
        "> ``fail 次数`` 含**只保留失败清单的迁移行**；``pass 率`` 的分母是 ``可判行``"
        "（有完整 gates 列表的行）⇒ **fail 与 judged 不必相等**，"
        "⛔ 不要把 pass 率读成 (judged-fail)/judged。",
        "> 迁移行（``metrics._migration``）只保留 ``failed_gates``、没有分母 ⇒ 该闸"
        " pass 率记为 ``—``（不可计算），⛔ 不写成 0%。",
    ]

    payload = {
        "generated_at": _now_iso(), "report_date": today, "no_data": False,
        "market_db": market_db, "research_db": research_db,
        "factor_hypotheses": market, "research_experiments": research,
        "conclusions": conclusions,
    }
    return "\n".join(lines) + "\n", payload


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def run(args: argparse.Namespace) -> int:
    market_db = Path(args.market_db)
    research_db = Path(args.research_db)
    try:
        mconn = _ro_connect(market_db)
    except (FileNotFoundError, sqlite3.Error) as e:
        print(f"ERROR: 市场库读不到：{e}", file=sys.stderr)
        return _RC_ENV
    try:
        rconn = _ro_connect(research_db)
    except (FileNotFoundError, sqlite3.Error) as e:
        mconn.close()
        print(f"ERROR: 研究台账读不到：{e}", file=sys.stderr)
        return _RC_ENV

    try:
        market = read_factor_hypotheses(mconn)
        research = read_research_experiments(rconn)
    except sqlite3.Error as e:
        print(f"ERROR: 读库失败：{e}", file=sys.stderr)
        return _RC_ENV
    finally:
        mconn.close()
        rconn.close()

    markdown, payload = build_report(
        market, research, market_db=str(market_db), research_db=str(research_db))
    _write_text(Path(args.out), markdown)
    if args.json:
        _write_text(Path(args.json),
                    json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    print(markdown, end="")
    return _RC_ENV if payload["no_data"] else _RC_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="研究闸门普查（反机制自转）")
    parser.add_argument("--market-db", required=True, help="市场库（factor_hypotheses）")
    parser.add_argument("--research-db", required=True, help="研究台账（research_experiments）")
    parser.add_argument("--out", required=True, help="markdown 输出路径")
    parser.add_argument("--json", default=None, help="把机器可读结果另存到该路径")
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
