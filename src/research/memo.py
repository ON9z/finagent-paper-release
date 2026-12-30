# -*- coding: utf-8 -*-
"""研究翼 R6a — **研究备忘录**：数字只由代码产生，LLM 只写叙述。

## 不变量（本模块存在的理由）

1. **fact bundle 由代码从台账/指标/覆盖率算出**（:func:`build_fact_bundle`）。
   LLM 永远不提供 ``value``；它只能写叙述并引用 ``fact_id``。
2. **正文里每个数字都必须命中某条 fact 的显示值**（:func:`memo_number_audit`）。
   容差 = 该 fact 的**显示精度**（例如 ``value=0.0201`` 显示 ``"2.0%"``，
   因此 ``2.01%`` 可接受而 ``2.1%`` 不可接受）。⛔ 一个数字不命中 ⇒ 整篇拒收。
3. **空 bundle ⇒ ``no_facts``**，⛔ 不调用 LLM、⛔ 不生成空话。
4. 承诺词（保证 / 必然 / 一定盈利 …）命中即 violation。

## 为什么审计要「显示串」而不是「原值」

LLM 只能看到 :func:`display_fact_value` 产生的显示串（提示词里的表格与审计
用的是**同一个函数**）。这样「它写下的那个数」与「审计认的那个数」不会因为
两处各自计算而漂移（准则 32）。⚠ 原值（``0.0201``）本身**不在**可接受集合里：
提示词要求逐字使用显示值。

## 数字 token 的口径（可复核）

- 掩码（不参与审计）：显式日期 ``YYYY-MM-DD``、中文日期 ``YYYY年M月D日``、
  四位年份 19xx/20xx（含 ``19xx`` 占位写法；但 ``2026万元`` / ``2026 条`` /
  ``2026 笔`` / ``2026 家`` / ``2026 项`` / ``2026 张`` 等**带量纲/量词的不豁免**）、
  已知 ``fact_id``、章节编号。
- 章节号只认**整数 + 分隔符**（``1.`` / ``1、`` / ``1)`` / ``1）`` /
  ``## 1.`` / 行首 ``（1）`` / ``第 3 节``）。⛔ **小数永远不是章节号**：
  ``3.7`` 在行首或标题里照常审计（否则 LLM 把幻觉数字放段首就能绕过）。
- 带量纲后缀的 token（``%`` / ``亿元`` / ``万`` / ``倍`` / ``元`` / ``日`` /
  ``个`` / ``条`` / ``笔`` / ``家`` / ``项`` / ``张`` 等）无论前面是字母还是
  汉字都计入 —— 这样 ``IC3.7%``（无空格）也抓得到。
- 无后缀的**整数**若紧邻 ASCII 字母/下划线（``q5``、``q5_q1``）视为标识符跳过；
  带小数点的数字仍计入（``IC3.7`` 这种写法不会被漏掉）。
- 正文引用的 ``fact_id`` 必须在 bundle 里；伪造 id（如 ``F042``）⇒ violation
  （``kind="fact_id"``），⛔ 不能靠 ``F###`` 掩码放行。
- 全角 ``％`` 视同 ``%``。

## 已知边界（limitations）

- **L1 否定句**：承诺词是简单词表，``不保证盈利`` 仍会命中 ``保证``（宁拒错，
  不放行）。
- **L2 过度拒收**：版本号/无单位小数/``1.2`` 这类多层编号会 fail-closed 拒收；
  这是有意的方向（拒收可由人复核，放过的幻觉数字不会有人复核）。
- **L4 失败仍回传全文**：``render_memo`` 在审计失败时仍返回 ``text`` 供人查看，
  但 ``ok=False``；调用方 ⛔ 不得落盘。

## 与 R1/R3 的关系

只读 R1 的台账（``research_experiments``）与 :func:`ledger.family_trial_count`；
⛔ 不重算判决、⛔ 不写台账。R3 的 ``AuditVerdict`` 形状 dict 可由调用方经
``audit=`` 传入，本模块只**数**它的 findings/unknowns，⛔ 不重新判。
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from datetime import datetime, timezone
from typing import Any, Callable

from src.research import ledger as ledger_mod
from src.research.protocol import coerce_date

__all__ = [
    "OATH_PATTERNS",
    "build_fact_bundle",
    "display_fact_value",
    "memo_number_audit",
    "render_memo",
]

#: 承诺词表（简单词表，命中即 violation）。``保证(?!金)`` 放过「保证金」。
OATH_PATTERNS: tuple[str, ...] = (
    "保证(?!金)",
    "必然",
    "一定盈利",
    "稳赚",
    "包赚",
    "必赚",
    "必涨",
    "零风险",
    "承诺收益",
    "确保盈利",
)
_OATH_RE = re.compile("|".join(OATH_PATTERNS))

#: 显示口径：``unit -> (后缀类别, 小数位, 显示缩放, 后缀)``。
#: 类别决定 token 的哪个后缀能匹配它（``pct`` 只配 ``%``，``plain`` 配无后缀整数/小数）。
_UNIT_SPECS: dict[str, tuple[str, int, float, str]] = {
    "pct": ("pct", 1, 100.0, "%"),
    "percent": ("pct", 1, 100.0, "%"),
    "%": ("pct", 1, 100.0, "%"),
    "百分比": ("pct", 1, 100.0, "%"),
    "ratio": ("plain", 2, 1.0, ""),
    "ratio4": ("plain", 4, 1.0, ""),
    "count": ("plain", 0, 1.0, ""),
    "counts": ("plain", 0, 1.0, ""),
    "int": ("plain", 0, 1.0, ""),
    "integer": ("plain", 0, 1.0, ""),
    "days": ("days", 0, 1.0, "日"),
    "day": ("days", 0, 1.0, "日"),
    "日": ("days", 0, 1.0, "日"),
    "天": ("days", 0, 1.0, "日"),
    "yi": ("yi", 2, 1.0, "亿元"),
    "亿元": ("yi", 2, 1.0, "亿元"),
    "亿": ("yi", 2, 1.0, "亿元"),
    "wan": ("wan", 2, 1.0, "万"),
    "万": ("wan", 2, 1.0, "万"),
    "yuan": ("yuan", 2, 1.0, "元"),
    "元": ("yuan", 2, 1.0, "元"),
    "multiple": ("multiple", 2, 1.0, "倍"),
    "倍": ("multiple", 2, 1.0, "倍"),
}

#: token 后缀 -> 类别。``个/次/只/股`` 与无后缀整数同属 ``plain``。
_SUFFIX_CLASS: dict[str, str] = {
    "%": "pct",
    "％": "pct",
    "亿元": "yi",
    "亿": "yi",
    "万元": "wan",
    "万": "wan",
    "元": "yuan",
    "倍": "multiple",
    "日": "days",
    "天": "days",
    "个": "plain",
    "次": "plain",
    "只": "plain",
    "股": "plain",
    "条": "plain",
    "笔": "plain",
    "家": "plain",
    "项": "plain",
    "张": "plain",
    "人": "plain",
    "名": "plain",
    "位": "plain",
    "份": "plain",
    "套": "plain",
    "台": "plain",
    "辆": "plain",
    "页": "plain",
    "行": "plain",
    "段": "plain",
    "轮": "plain",
    "场": "plain",
    "期": "plain",
    "批": "plain",
    "组": "plain",
}

_TOKEN_RE = re.compile(
    r"(?P<num>-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)"
    r"(?P<suffix>[ \t]*(?:亿元|万元|亿|万|倍|%|％|元|日|天|个|次|只|股|条|笔|家|项|张"
    r"|人|名|位|份|套|台|辆|页|行|段|轮|场|期|批|组))?"
)

#: ⚠ 不能用 ``\b``：Python 的 ``\w`` 含 CJK，``F001和F002`` 两侧都没有词边界，
#: 会让「紧邻汉字」的 fact_id 整体漏检。手写 ASCII 边界。
_FACT_ID_RE = re.compile(r"(?<![A-Za-z0-9_])[Ff]\d{3,}(?![0-9A-Za-z_])")
_ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?")
_CN_DATE_RE = re.compile(
    r"\d{4}\s*年\s*\d{1,2}\s*月(?:\s*\d{1,2}\s*日)?"
    r"|\d{1,2}\s*月\s*\d{1,2}\s*日"
)
_YEAR_RE = re.compile(
    r"(?<![\d.])(?:19|20)(?:\d{2}|[xX]{2})(?![\d.])"
    r"(?!\s*(?:亿元|万元|亿|万|倍|元|日|天|个|次|只|股|条|笔|家|项|张"
    r"|人|名|位|份|套|台|辆|页|行|段|轮|场|期|批|组))"
)
#: 章节号只认**整数 + 分隔符**：``1. `` / ``1、`` / ``1)`` / ``1）``。
#: ⛔ 小数永远不是章节号 —— ``3.7`` 在行首/标题里照常审计（判据不得吞掉数字）。
_HEADING_NUM_RE = re.compile(
    r"^([ \t]*#{1,6}[ \t]*)(\d+)(?=[.][ \t]+|[、)）][ \t]*)", re.M)
_LIST_NUM_RE = re.compile(
    r"^([ \t]*)(\d+)(?=[.][ \t]+|[、)）][ \t]*)", re.M)
_CN_SECTION_NUM_RE = re.compile(r"(第[ \t]*)(\d+)([ \t]*(?:节|章|部分|篇))")
_PAREN_NUM_RE = re.compile(r"^([ \t]*[（(])(\d+)([)）])", re.M)


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    v = float(value)
    return v if math.isfinite(v) else None


def _is_ascii_word_char(ch: str) -> bool:
    return bool(ch) and ch.isascii() and (ch.isalnum() or ch == "_")


def _fact_spec(fact: dict) -> tuple[str, int, float, str]:
    unit = fact.get("unit")
    if not isinstance(unit, str) or not unit:
        raise ValueError(
            f"fact {fact.get('fact_id')!r} 缺 unit（⛔ 不猜显示口径）")
    spec = _UNIT_SPECS.get(unit)
    if spec is None:
        raise ValueError(
            f"fact {fact.get('fact_id')!r} 的 unit={unit!r} 未知；"
            f"允许 {sorted(_UNIT_SPECS)}")
    return spec


def display_fact_value(fact: dict) -> str:
    """fact 的**唯一**显示口径（提示词与审计共用同一个函数）。"""
    value = _finite_number(fact.get("value"))
    if value is None:
        raise ValueError(
            f"fact {fact.get('fact_id')!r} 的 value 须为有限数值，"
            f"得到 {fact.get('value')!r}")
    _, decimals, scale, suffix = _fact_spec(fact)
    return f"{value * scale:.{decimals}f}{suffix}"


def _fact_matches(token_value: float, token_class: str, facts: list[dict]) -> bool:
    """token 是否与某条 fact 在**该 fact 的显示精度**内一致。"""
    for fact in facts:
        cls, decimals, scale, _ = _fact_spec(fact)
        if cls != token_class:
            continue
        value = _finite_number(fact.get("value"))
        if value is None:
            continue
        tol = 0.5 * (10.0 ** (-decimals)) + 1e-9
        if abs(token_value - value * scale) <= tol:
            return True
    return False


def _line_context(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    if end < 0:
        end = len(text)
    return text[start:end].strip()


def _blank_match(match: re.Match, group: int) -> str:
    whole = match.group(0)
    inner = match.group(group)
    offset = match.start(group) - match.start(0)
    return whole[:offset] + " " * len(inner) + whole[offset + len(inner):]


def _mask_exempt(text: str) -> str:
    """把豁免片段替换成**等长空格**（保持位置，便于回取原句）。"""
    out = _CN_DATE_RE.sub(lambda m: " " * len(m.group(0)), text)
    out = _ISO_DATE_RE.sub(lambda m: " " * len(m.group(0)), out)
    out = _FACT_ID_RE.sub(lambda m: " " * len(m.group(0)), out)
    out = _YEAR_RE.sub(lambda m: " " * len(m.group(0)), out)
    out = _HEADING_NUM_RE.sub(lambda m: _blank_match(m, 2), out)
    out = _CN_SECTION_NUM_RE.sub(lambda m: _blank_match(m, 2), out)
    out = _LIST_NUM_RE.sub(lambda m: _blank_match(m, 2), out)
    out = _PAREN_NUM_RE.sub(lambda m: _blank_match(m, 2), out)
    return out


# ── fact bundle ─────────────────────────────────────────────────────────────
_ROW_COLUMNS = (
    "experiment_id", "protocol_id", "mechanism_family", "data_start", "data_end",
    "metrics_json", "gate_margins_json", "verdict", "created_at",
)

#: 参与 fact 的 metrics 键与显示单位（顺序即 fact 顺序）。
_METRIC_UNITS: tuple[tuple[str, str], ...] = (
    ("rank_ic", "pct"),
    ("train_ic", "pct"),
    ("icir", "ratio"),
    ("q5_q1_gross_mean_daily", "pct"),
    ("q5_q1_net_mean_daily", "pct"),
    ("q5_q1_net_annual", "pct"),
    ("ls_sharpe_net", "ratio"),
    ("max_drawdown_net", "pct"),
    ("turnover_daily", "pct"),
    ("degradation", "ratio"),
    ("ci95_lower", "pct"),
    ("ci95_upper", "pct"),
    ("pbo", "pct"),
    ("dsr", "pct"),
    ("n_folds", "count"),
    ("n_trials", "count"),
    ("dsr_n_trials", "count"),
    ("pbo_n_paths", "count"),
    ("test_days", "days"),
    ("train_days", "days"),
    ("oos_days_unique", "days"),
    ("train_days_unique", "days"),
    ("label_horizon", "days"),
    ("embargo_days", "days"),
)

_VERDICTS = ("PASS", "WEAK_PASS", "FAIL", "INVALID")


def _has_table(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_experiments'"
    ).fetchone()
    return row is not None


def _load_rows(conn: sqlite3.Connection, protocol_id: str | None,
               experiment_id: str | None, as_of_iso: str | None) -> list[dict]:
    if not _has_table(conn):
        if experiment_id is not None:
            raise ValueError(
                f"台账里没有 research_experiments 表 ⇒ experiment_id={experiment_id!r} 不存在")
        return []

    if experiment_id is not None:
        got = conn.execute(
            "SELECT protocol_id FROM research_experiments WHERE experiment_id=?",
            (experiment_id,)).fetchone()
        if got is None:
            raise ValueError(f"experiment_id={experiment_id!r} 不在台账里")
        if protocol_id is not None and got[0] != protocol_id:
            raise ValueError(
                f"experiment_id={experiment_id!r} 属于 protocol_id={got[0]!r}，"
                f"不是 {protocol_id!r}")

    where: list[str] = []
    params: list[Any] = []
    if experiment_id is not None:
        where.append("experiment_id=?")
        params.append(experiment_id)
    elif protocol_id is not None:
        where.append("protocol_id=?")
        params.append(protocol_id)
    if as_of_iso is not None:
        # ``as_of`` = 数据截止日：只纳入 data_end <= as_of 的实验。
        where.append("data_end<=?")
        params.append(as_of_iso)

    sql = f"SELECT {','.join(_ROW_COLUMNS)} FROM research_experiments"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at, rowid"
    return [dict(zip(_ROW_COLUMNS, row)) for row in conn.execute(sql, params)]


def _parse_mapping(raw: Any, name: str) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"{name} 不是合法 JSON：{e}") from e
        if not isinstance(parsed, dict):
            raise ValueError(f"{name} 须为 JSON object，得到 {type(parsed)!r}")
        return parsed
    raise ValueError(f"{name} 须为 dict 或 JSON 文本，得到 {type(raw)!r}")


def _margin_of(value: Any) -> float | None:
    """兼容 ``{gate: 0.1}`` 与 R2b 的 ``{gate: {"margin": 0.1, ...}}``。"""
    if isinstance(value, dict):
        value = value.get("margin")
    return _finite_number(value)


def _push(facts: list[dict], *, label: str, value: Any, unit: str,
          source: str, as_of: str | None) -> None:
    facts.append({
        "fact_id": f"F{len(facts) + 1:03d}",
        "label": label,
        "value": value,
        "unit": unit,
        "source": source,
        "as_of": as_of,
    })


def _check_audit_binding(audit: dict, selected: dict) -> None:
    """审计结果必须属于**本次选中的实验**；归属不符 ⇒ 拒绝。

    ⚠ 只看 ``ok`` 不看归属，等于让调用方拿 A 实验的审计结果给 B 实验背书。
    """
    audit_eid = audit.get("experiment_id")
    if audit_eid != selected["experiment_id"]:
        raise ValueError(
            f"audit.experiment_id={audit_eid!r} 与本次实验 "
            f"{selected['experiment_id']!r} 不一致 ⇒ 拒绝把审计结果绑到别的实验")
    audit_pid = audit.get("protocol_id")
    if audit_pid is not None and audit_pid != selected["protocol_id"]:
        raise ValueError(
            f"audit.protocol_id={audit_pid!r} 与本次实验的 "
            f"{selected['protocol_id']!r} 不一致 ⇒ 拒绝")


def _audit_facts(facts: list[dict], audit: dict, as_of: str | None,
                 source: str) -> None:
    """把 R3 的 AuditVerdict 形状**数**成 fact（⛔ 不重算判决）。"""
    ok = audit.get("ok")
    if not isinstance(ok, bool):
        raise ValueError(f"audit.ok 须为 bool，得到 {ok!r}")
    findings = audit.get("findings")
    unknowns = audit.get("unknowns")
    if not isinstance(findings, list):
        raise ValueError(f"audit.findings 须为 list，得到 {type(findings)!r}")
    if not isinstance(unknowns, list):
        raise ValueError(f"audit.unknowns 须为 list，得到 {type(unknowns)!r}")
    counts = {"high": 0, "medium": 0, "low": 0}
    contradictions = 0
    for finding in findings:
        if not isinstance(finding, dict):
            raise ValueError(f"audit.findings 含非 dict 项：{finding!r}")
        sev = finding.get("severity")
        if sev in counts:
            counts[sev] += 1
        if finding.get("code") == "contradiction":
            contradictions += 1
    checked_at = audit.get("checked_at")
    audit_as_of = as_of
    if isinstance(checked_at, str) and len(checked_at) >= 10:
        audit_as_of = checked_at[:10]
    _push(facts, label="audit_ok", value=1 if ok else 0, unit="count",
          source=f"{source}.ok", as_of=audit_as_of)
    _push(facts, label="audit_high_findings", value=counts["high"], unit="count",
          source=f"{source}.findings[high]", as_of=audit_as_of)
    _push(facts, label="audit_medium_findings", value=counts["medium"], unit="count",
          source=f"{source}.findings[medium]", as_of=audit_as_of)
    _push(facts, label="audit_low_findings", value=counts["low"], unit="count",
          source=f"{source}.findings[low]", as_of=audit_as_of)
    _push(facts, label="audit_unknowns", value=len(unknowns), unit="count",
          source=f"{source}.unknowns", as_of=audit_as_of)
    _push(facts, label="audit_contradictions", value=contradictions, unit="count",
          source=f"{source}.findings[contradiction]", as_of=audit_as_of)


def build_fact_bundle(conn: sqlite3.Connection, *, protocol_id: str | None = None,
                      experiment_id: str | None = None,
                      as_of: str | None = None,
                      audit: dict | None = None) -> dict:
    """从台账/指标/覆盖率生成 fact bundle。

    Parameters
    ----------
    conn : sqlite3.Connection
        研究台账（``research_experiments`` 表）。本函数**不写台账行**；
        唯一会碰 schema 的调用是 :func:`ledger.family_trial_count` 内部的幂等
        ``CREATE TABLE IF NOT EXISTS``（表已存在时是 no-op）。
    protocol_id / experiment_id : str, optional
        过滤范围。``experiment_id`` 优先；两者同给时必须一致。
    as_of : str, optional
        ISO 日期；只纳入 ``data_end <= as_of`` 的实验。
    audit : dict, optional
        R3 ``AuditVerdict`` 形状（``{"ok","findings","unknowns","checked_at"}``）。
        传入 ⇒ 追加 ``audit_*`` 计数 fact；⛔ 本函数不重新判定。

    Returns
    -------
    dict
        ``{"facts": [...], "meta": {...}}``；每个 fact:
        ``{"fact_id","label","value","unit","source","as_of"}``。
        ⛔ ``value`` 只来自代码读数（台账/指标/覆盖率/family_trial_count）。

    Raises
    ------
    ValueError
        ``experiment_id`` 不存在 / 与 ``protocol_id`` 不符 / 台账 JSON 非法 /
        ``audit`` 形状非法。
    """
    if conn is None:
        raise ValueError("build_fact_bundle 需要 sqlite3 连接")
    as_of_iso = coerce_date(as_of, "as_of").isoformat() if as_of is not None else None
    rows = _load_rows(conn, protocol_id, experiment_id, as_of_iso)

    facts: list[dict] = []
    selected: dict | None = None
    meta: dict[str, Any] = {
        "generated_at": _now_iso(),
        "as_of": as_of_iso,
        "protocol_id": protocol_id,
        "experiment_id": experiment_id,
        "n_experiments": len(rows),
        "n_facts": 0,
        "audit_included": False,
        "sources": [],
    }
    if not rows:
        # 空台账 ⇒ 空 bundle（render_memo 会返回 no_facts，⛔ 不调用 LLM）。
        return {"facts": facts, "meta": meta}

    selected = rows[-1]
    meta["experiment_id"] = selected["experiment_id"]
    meta["protocol_id"] = selected["protocol_id"]
    agg_as_of = as_of_iso
    if agg_as_of is None:
        agg_as_of = max((r["data_end"] or "") for r in rows) or None

    # 1) 台账聚合（代码计数，⛔ 不由 LLM 提供）
    _push(facts, label="experiment_count", value=len(rows), unit="count",
          source="research_experiments", as_of=agg_as_of)
    _push(facts, label="protocol_count",
          value=len({r["protocol_id"] for r in rows}), unit="count",
          source="research_experiments", as_of=agg_as_of)
    _push(facts, label="family_count",
          value=len({r["mechanism_family"] for r in rows}), unit="count",
          source="research_experiments", as_of=agg_as_of)
    for verdict in _VERDICTS:
        _push(facts, label=f"verdict_{verdict.lower()}_count",
              value=sum(1 for r in rows if r["verdict"] == verdict), unit="count",
              source="research_experiments.verdict", as_of=agg_as_of)

    row_as_of = selected["data_end"] or agg_as_of
    family = selected["mechanism_family"]
    if isinstance(family, str) and family:
        n_trials = int(ledger_mod.family_trial_count(conn, family))
        _push(facts, label="family_trial_count", value=n_trials, unit="count",
              source="ledger.family_trial_count", as_of=agg_as_of)

    # 2) 被选实验的指标（metrics_json）
    metrics = _parse_mapping(selected["metrics_json"], "metrics_json")
    src = "research_experiments.metrics_json"
    for key, unit in _METRIC_UNITS:
        raw = metrics.get(key)
        if key == "n_trials" and raw is None:
            raw = metrics.get("family_trial_count")  # R2b 旧键名
        value = _finite_number(raw)
        if value is None:
            continue
        _push(facts, label=key, value=value, unit=unit,
              source=f"{src}.{key}", as_of=row_as_of)

    # 容量：台账单位是元；显示成亿元，⛔ 不改台账里的值。
    capacity = _finite_number(metrics.get("capacity"))
    if capacity is not None:
        _push(facts, label="capacity", value=capacity / 1e8, unit="yi",
              source=f"{src}.capacity", as_of=row_as_of)

    coverage = metrics.get("term_coverage")
    if coverage is not None:
        if not isinstance(coverage, dict):
            raise ValueError(
                f"metrics.term_coverage 须为 dict，得到 {type(coverage)!r}")
        for name in sorted(coverage):
            value = _finite_number(coverage[name])
            if value is None:
                continue
            _push(facts, label=f"coverage.{name}", value=value, unit="pct",
                  source=f"{src}.term_coverage.{name}", as_of=row_as_of)

    # 3) 逐闸余量（gate_margins_json；⛔ 不含 threshold —— D4 不让 LLM 看见阈值）
    gates = _parse_mapping(selected["gate_margins_json"], "gate_margins_json")
    for gate in sorted(gates):
        margin = _margin_of(gates[gate])
        if margin is None:
            continue
        _push(facts, label=f"margin.{gate}", value=margin, unit="ratio4",
              source=f"research_experiments.gate_margins_json.{gate}.margin",
              as_of=row_as_of)

    # 4) R3 审计结果（只数，⛔ 不重判）
    if audit is not None:
        if not isinstance(audit, dict):
            raise ValueError(f"audit 须为 dict，得到 {type(audit)!r}")
        _check_audit_binding(audit, selected)
        _audit_facts(facts, audit, agg_as_of,
                     f"audit.{selected['experiment_id']}")
        meta["audit_included"] = True

    meta["n_facts"] = len(facts)
    meta["sources"] = sorted({f["source"].split(".")[0] for f in facts})
    return {"facts": facts, "meta": meta}


# ── 数字审计 ────────────────────────────────────────────────────────────────
def memo_number_audit(text: str, bundle: dict) -> dict:
    """抽出正文所有数字 token；每个都必须命中 fact 显示值（容差 = 显示精度）。

    Returns
    -------
    dict
        ``{"ok": bool, "violations": [{"token", "context", "kind"}]}``。
        ``kind`` = ``"number"`` | ``"oath"``。``context`` 是原句（整行，原样）。
    """
    if not isinstance(text, str):
        raise TypeError(f"text 须为 str，得到 {type(text)!r}")
    if not isinstance(bundle, dict):
        raise ValueError(f"bundle 须为 dict，得到 {type(bundle)!r}")
    raw_facts = bundle.get("facts") or []
    if not isinstance(raw_facts, list):
        raise ValueError(f"bundle.facts 须为 list，得到 {type(raw_facts)!r}")
    facts: list[dict] = []
    for i, fact in enumerate(raw_facts):
        if not isinstance(fact, dict):
            raise ValueError(f"bundle.facts[{i}] 须为 dict，得到 {type(fact)!r}")
        facts.append(fact)

    violations: list[tuple[int, dict]] = []
    seen: set[tuple[str, str, int]] = set()

    def _add(pos: int, token: str, line_start: int, kind: str) -> None:
        key = (kind, token, line_start)
        if key in seen:
            return
        seen.add(key)
        violations.append((pos, {
            "token": token,
            "context": _line_context(text, pos),
            "kind": kind,
        }))

    # 引用的 fact_id 必须真的在 bundle 里；⛔ 伪造 id（F042）是一条 violation，
    # 不能靠「F### 一律掩码」把它放过去。
    known_ids = {
        str(fact.get("fact_id")).upper()
        for fact in facts
        if isinstance(fact.get("fact_id"), str)
    }
    for match in _FACT_ID_RE.finditer(text):
        token = match.group(0)
        if token.upper() in known_ids:
            continue
        line_start = text.rfind("\n", 0, match.start()) + 1
        _add(match.start(), token, line_start, "fact_id")

    masked = _mask_exempt(text)
    for match in _TOKEN_RE.finditer(masked):
        token = match.group(0)
        number_text = match.group("num")
        suffix = (match.group("suffix") or "").strip()
        if not number_text:
            continue
        value = float(number_text.replace(",", ""))
        if value < 0 and match.start() > 0:
            # 区间写法 ``2.0%-3.0%``：``-`` 紧跟在数字/百分号/右括号后 ⇒ 是分隔符，
            # ⛔ 不是负号。CJK/空白/``=`` 之后的 ``-`` 仍按负号处理。
            if masked[match.start() - 1] in "0123456789%％)）]":
                value = -value
        token_class = _SUFFIX_CLASS.get(suffix)
        if token_class is None:
            # 无后缀：纯整数若紧邻 ASCII 标识符字符（q5 / q5_q1）⇒ 不是数量。
            if "." not in number_text and "," not in number_text:
                prev = masked[match.start() - 1] if match.start() > 0 else ""
                nxt = masked[match.end()] if match.end() < len(masked) else ""
                if _is_ascii_word_char(prev) or _is_ascii_word_char(nxt):
                    continue
            token_class = "plain"
        if _fact_matches(value, token_class, facts):
            continue
        line_start = text.rfind("\n", 0, match.start()) + 1
        _add(match.start(), token, line_start, "number")

    for match in _OATH_RE.finditer(text):
        line_start = text.rfind("\n", 0, match.start()) + 1
        _add(match.start(), match.group(0), line_start, "oath")

    violations.sort(key=lambda item: (item[0], item[1]["kind"], item[1]["token"]))
    return {"ok": not violations, "violations": [v for _, v in violations]}


# ── 备忘录渲染 ──────────────────────────────────────────────────────────────
def _validate_facts(facts: list) -> None:
    seen_ids: set[str] = set()
    for i, fact in enumerate(facts):
        if not isinstance(fact, dict):
            raise ValueError(f"facts[{i}] 须为 dict，得到 {type(fact)!r}")
        fid = fact.get("fact_id")
        if not isinstance(fid, str) or not fid.strip():
            raise ValueError(f"facts[{i}].fact_id 须为非空 str")
        if fid in seen_ids:
            raise ValueError(f"fact_id={fid!r} 重复")
        seen_ids.add(fid)
        label = fact.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError(f"facts[{i}].label 须为非空 str")
        if _finite_number(fact.get("value")) is None:
            raise ValueError(
                f"facts[{i}].value 须为有限数值，得到 {fact.get('value')!r}")
        unit = fact.get("unit")
        if not isinstance(unit, str) or not unit:
            raise ValueError(f"facts[{i}].unit 须为非空 str")
        _fact_spec(fact)  # unit 未知 ⇒ ValueError


def _build_prompt(bundle: dict, facts: list[dict]) -> str:
    """提示词**只含** fact bundle 与写作要求（⛔ 不含阈值 / 外部数据）。"""
    lines = [
        "你是研究备忘录撰写助手。你只能写叙述文字；所有数字必须逐字来自下面的 FACTS。",
        "",
        "硬规则：",
        "1. 叙述里出现的每一个数字都必须与某条 FACT 的「显示值」一致；"
        "⛔ 不得自行计算、换算、求和、求差、取平均，或用「两倍/翻倍/约为」推导新数字。",
        "2. 引用事实时写出对应的 fact_id（形如 F001）。",
        "3. ⛔ 不得出现「保证」「必然」「一定盈利」等承诺性表述。",
        "4. 不要写与 FACT 无关的编号、版本号或日期；需要日期时只写 FACT 的 as_of 原值。",
        "5. 只输出一个 JSON object（不要代码块）："
        '{"title": str, "sections": [{"heading": str, "body": str}]}。',
        "6. 事实不足以支持某个结论时，直接说明「数据未提供」；⛔ 不得补充任何外部数字。",
        "",
        "FACTS：",
        "| fact_id | 指标 | 显示值 | 单位 | as_of |",
        "|---|---|---|---|---|",
    ]
    for fact in facts:
        as_of = fact.get("as_of")
        lines.append(
            f"| {fact['fact_id']} | {fact['label']} | {display_fact_value(fact)} "
            f"| {fact['unit']} | {as_of if isinstance(as_of, str) else ''} |")
    meta = bundle.get("meta")
    if isinstance(meta, dict) and isinstance(meta.get("as_of"), str):
        lines.append("")
        lines.append(f"数据截止（as_of）：{meta['as_of']}")
    return "\n".join(lines)


def _validate_llm_output(out: Any) -> dict | None:
    if not isinstance(out, dict):
        return None
    title = out.get("title")
    sections = out.get("sections")
    if not isinstance(title, str) or not title.strip():
        return None
    if not isinstance(sections, list):
        return None
    clean: list[dict] = []
    for section in sections:
        if not isinstance(section, dict):
            return None
        heading = section.get("heading")
        body = section.get("body")
        if not isinstance(heading, str) or not heading.strip():
            return None
        if not isinstance(body, str):
            return None
        clean.append({"heading": heading.strip(), "body": body.strip()})
    return {"title": title.strip(), "sections": clean}


def _assemble_markdown(title: str, sections: list[dict],
                       facts: list[dict]) -> str:
    parts = [f"# {title}", ""]
    for section in sections:
        parts.extend([f"## {section['heading']}", "", section["body"], ""])
    # 代码生成的附注：显示值与审计用同一个函数 ⇒ 附录里的数字必然可接受。
    parts.extend(["## 数据事实", "",
                  "| fact_id | 指标 | 显示值 | as_of |",
                  "|---|---|---|---|"])
    for fact in facts:
        as_of = fact.get("as_of")
        parts.append(
            f"| {fact['fact_id']} | {fact['label']} | {display_fact_value(fact)} "
            f"| {as_of if isinstance(as_of, str) else ''} |")
    return "\n".join(parts).rstrip() + "\n"


def render_memo(bundle: dict, llm_fn: Callable[[str, list[dict]], Any]) -> dict:
    """代码给事实、LLM 写叙述；数字审计不过 ⇒ ``ok=False`` 并带回违例句。

    Returns
    -------
    dict
        正常：``{"text", "ok", "audit", "bundle"}``。
        空 bundle：``{"text": "", "ok": False, "reason": "no_facts"}``
        （⚠ **不调用** ``llm_fn``）。
        LLM 输出形状非法：``{"text": "", "ok": False,
        "reason": "invalid_llm_output", "audit", "bundle"}``。
        数字/承诺词审计失败：``ok=False``，``audit.violations`` 原样带回；
        调用方 ⛔ 不得落盘该文本。
    """
    if not isinstance(bundle, dict):
        raise ValueError(f"bundle 须为 dict，得到 {type(bundle)!r}")
    facts = bundle.get("facts")
    if not facts:
        return {"text": "", "ok": False, "reason": "no_facts"}
    if not isinstance(facts, list):
        raise ValueError(f"bundle.facts 须为 list，得到 {type(facts)!r}")
    if not callable(llm_fn):
        raise ValueError("llm_fn 须可调用")
    _validate_facts(facts)

    prompt = _build_prompt(bundle, facts)
    payload = _validate_llm_output(llm_fn(prompt, facts))
    if payload is None:
        return {
            "text": "",
            "ok": False,
            "reason": "invalid_llm_output",
            "audit": {"ok": False, "violations": []},
            "bundle": bundle,
        }

    text = _assemble_markdown(payload["title"], payload["sections"], facts)
    audit = memo_number_audit(text, bundle)
    result: dict[str, Any] = {
        "text": text,
        "ok": bool(audit["ok"]),
        "audit": audit,
        "bundle": bundle,
    }
    if not audit["ok"]:
        result["reason"] = "memo_audit_failed"
    return result
