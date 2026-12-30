# -*- coding: utf-8 -*-
"""研究翼 R1 — **不可变实验台账**（SQLite + 镜像 JSONL）。

## 为什么两处写（以及为什么不是原子的）

- SQLite 表 ``research_experiments`` 是 R3 审计 / 族计数 / 闸普查的查询面；
- ``logs/research/experiments.jsonl`` 是 append-only 的**可 diff 历史**（⛔ 从不重写）。

SQLite 事务与文件追加**无法原子合并**：先 commit 表再 append 文件，崩在中间 ⇒
表有行、JSONL 缺行。因此本模块提供三层修复：

1. **幂等分支补写**：同 ``experiment_id`` 重试时（``inserted=False``）按 id 检查
   JSONL，缺则补写（用**表里存的那一行**，⛔ 不用本次调用的新值）；
2. :func:`reconcile_jsonl`：从表重建所有缺失行（返回补写条数），崩溃后人工跑一次；
3. **非语义字段不参与冲突比对**：``duration_s / rss_peak_mb / created_at`` 是执行
   环境的读数，不是实验内容 —— 重试耗时不同不应变成 ``ExperimentConflict``。

内容不一致（语义列不同）仍 ⇒ :class:`ExperimentConflict`，且不落任何一边。

## 不可变语义（仿 ``src.agent.artifacts``）

``experiment_id`` 缺省 = ``sha256(protocol_id|spec_hash|data_start|data_end|git_sha)[:16]``。
⚠ 这个默认公式**只用于首跑**：重跑必须显式给 ``experiment_id``（含 run 标识，
如 ``f"{base}-r2-{run_id[:8]}"``），否则会与首跑同 id、被当成同一次实验。
写后**读回整行**逐字段比对：``INSERT OR IGNORE`` 会吞掉 NOT NULL 违约，
所以 rowcount=0 不能当成「写成功」。

## 族计数口径（重跑不烧 trial）

``family_trial_count`` 只数 ``PASS / WEAK_PASS / FAIL``；``INVALID`` 是基础设施失败，
不是一个假设检验 ⇒ 不烧 trial。计数单位是**互不相同的实验条件**
``(protocol_id, spec_hash, data_start, data_end, git_sha)`` —— 这正是默认
``experiment_id`` 的输入。显式 id 的重跑若条件完全相同（同代码、同数据窗、同 spec），
表里多一行但 trial 数不变；改了 ``git_sha`` 或数据窗的重跑是**新条件**，会计数。

⚠ 口径必须与 R2b 的 ``iteration_budget`` 一致，否则「预算用尽」会被基础设施故障或
免费重试提前触发。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.research.protocol import coerce_date, research_dir

__all__ = [
    "ExperimentConflict",
    "COLUMNS",
    "COUNTED_VERDICTS",
    "VERDICTS",
    "count_experiments",
    "family_trial_count",
    "gate_census",
    "init_schema",
    "reconcile_jsonl",
    "record",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_experiments (
  experiment_id TEXT PRIMARY KEY,
  protocol_id TEXT NOT NULL,
  spec_hash TEXT NOT NULL,
  git_sha TEXT NOT NULL,
  data_start TEXT NOT NULL, data_end TEXT NOT NULL,
  mechanism_family TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  gate_margins_json TEXT NOT NULL,
  verdict TEXT NOT NULL CHECK(verdict IN ('PASS','WEAK_PASS','FAIL','INVALID')),
  duration_s REAL NOT NULL,
  rss_peak_mb REAL,
  created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_research_experiments_family
  ON research_experiments(mechanism_family);
"""

VERDICTS = ("PASS", "WEAK_PASS", "FAIL", "INVALID")
COUNTED_VERDICTS = ("PASS", "WEAK_PASS", "FAIL")

#: 表列（顺序即 SELECT 顺序）。``experiment_id`` 可省略，其余必填。
COLUMNS = (
    "experiment_id", "protocol_id", "spec_hash", "git_sha",
    "data_start", "data_end", "mechanism_family",
    "metrics_json", "gate_margins_json", "verdict",
    "duration_s", "rss_peak_mb", "created_at",
)
_REQUIRED = tuple(c for c in COLUMNS if c not in ("experiment_id", "rss_peak_mb", "created_at"))
#: 冲突比对列 = **语义内容**列。⛔ 不含执行环境读数
#: （duration_s / rss_peak_mb / created_at）：同一次实验重试的耗时/内存/时刻
#: 可以不同，但内容必须相同。
_NON_SEMANTIC = frozenset({"duration_s", "rss_peak_mb", "created_at"})
_COMPARE = tuple(c for c in COLUMNS if c not in _NON_SEMANTIC)


class ExperimentConflict(RuntimeError):
    """同一 ``experiment_id`` 已存在且内容不同 ⇒ 拒绝改写（不可变语义）。"""


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _normalize_json_field(value: Any, name: str) -> str:
    """接受 dict/list 或已是 JSON 文本；统一成规范化紧凑 JSON（便于幂等比对）。"""
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as e:
            raise ValueError(f"{name} 不是合法 JSON 文本：{e}") from e
    else:
        parsed = value
    if not isinstance(parsed, (dict, list)):
        raise ValueError(f"{name} 须为 JSON object/array（得到 {type(parsed)!r}）")
    return _canonical_json(parsed)


def _normalize_row(row: dict) -> dict:
    if not isinstance(row, dict):
        raise ValueError(f"row 须为 dict，得到 {type(row)!r}")
    unknown = set(row) - set(COLUMNS)
    if unknown:
        raise ValueError(f"row 含未知字段 {sorted(unknown)}；⛔ 不许静默忽略")
    missing = [c for c in _REQUIRED if c not in row or row[c] in (None, "")]
    if missing:
        raise ValueError(f"row 缺必填字段 {missing}")

    out: dict[str, Any] = {}
    for c in ("protocol_id", "spec_hash", "git_sha", "mechanism_family"):
        if not isinstance(row[c], str):
            raise ValueError(f"{c} 须为 str，得到 {type(row[c])!r}")
        out[c] = row[c]

    verdict = row["verdict"]
    if verdict not in VERDICTS:
        raise ValueError(f"verdict={verdict!r} 非法；允许 {VERDICTS}")
    out["verdict"] = verdict

    # 日期统一成 ISO（YYYY-MM-DD）；同时挡住 ''/'2024-13-01' 这类会污染 experiment_id 的值。
    out["data_start"] = coerce_date(row["data_start"], "data_start").isoformat()
    out["data_end"] = coerce_date(row["data_end"], "data_end").isoformat()
    if out["data_end"] < out["data_start"]:
        raise ValueError(
            f"data_end={out['data_end']} 早于 data_start={out['data_start']}")

    out["metrics_json"] = _normalize_json_field(row["metrics_json"], "metrics_json")
    out["gate_margins_json"] = _normalize_json_field(
        row["gate_margins_json"], "gate_margins_json")

    dur = row["duration_s"]
    if isinstance(dur, bool) or not isinstance(dur, (int, float)) or dur < 0:
        raise ValueError(f"duration_s 须为 >=0 的数值，得到 {dur!r}")
    out["duration_s"] = float(dur)

    rss = row.get("rss_peak_mb")
    if rss is not None:
        if isinstance(rss, bool) or not isinstance(rss, (int, float)) or rss < 0:
            raise ValueError(f"rss_peak_mb 须为 >=0 的数值或 None，得到 {rss!r}")
        rss = float(rss)
    out["rss_peak_mb"] = rss

    created = row.get("created_at")
    out["created_at"] = created if created else _now()

    eid = row.get("experiment_id")
    if eid:
        if not isinstance(eid, str):
            raise ValueError(f"experiment_id 须为 str，得到 {type(eid)!r}")
        out["experiment_id"] = eid
    else:
        out["experiment_id"] = _derive_experiment_id(out)
    return out


def _derive_experiment_id(row: dict) -> str:
    raw = "|".join(str(row[k]) for k in (
        "protocol_id", "spec_hash", "data_start", "data_end", "git_sha"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _default_jsonl_path() -> Path:
    return research_dir() / "experiments.jsonl"


def _append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = _canonical_json({c: row[c] for c in COLUMNS})
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


def _jsonl_ids(path: Path) -> set[str]:
    """JSONL 里已有的 ``experiment_id`` 集合（⛔ 不静默跳过坏行）。"""
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError as e:
            # append-only 文件出现坏行 ⇒ 审计历史不可信；⛔ 不许当成「没有这一行」补写
            raise ValueError(f"experiments.jsonl 含非 JSON 行（{path}）：{s[:80]}... {e}") from e
        if not isinstance(obj, dict) or not isinstance(obj.get("experiment_id"), str):
            raise ValueError(f"experiments.jsonl 行缺 experiment_id（{path}）：{s[:80]}...")
        ids.add(obj["experiment_id"])
    return ids


def _stored_row(conn: sqlite3.Connection, experiment_id: str) -> dict | None:
    row = conn.execute(
        f"SELECT {','.join(COLUMNS)} FROM research_experiments WHERE experiment_id=?",
        (experiment_id,)).fetchone()
    return dict(zip(COLUMNS, row)) if row is not None else None


def record(conn: sqlite3.Connection, row: dict, *,
           jsonl_path: str | Path | None = None) -> str:
    """写入一行实验；返回 ``experiment_id``。

    JSONL 用**表里存的那一行**（不是本次调用的新值）追加：同 id 重试时
    即使 ``duration_s`` 不同，JSONL 与表也保持逐字段一致。

    Raises
    ------
    ValueError
        未知字段 / 缺必填 / verdict 非法 / JSON 字段非法。
    ExperimentConflict
        同 id 已存在且**语义列**不同（文件是权威，⛔ 不改写）。
    RuntimeError
        ``INSERT OR IGNORE`` 静默吞掉后读不到行（NOT NULL 违约等）。
    """
    init_schema(conn)
    norm = _normalize_row(row)
    values = tuple(norm[c] for c in COLUMNS)
    placeholders = ",".join("?" for _ in COLUMNS)
    cur = conn.execute(
        f"INSERT OR IGNORE INTO research_experiments ({','.join(COLUMNS)}) "
        f"VALUES ({placeholders})", values)
    inserted = cur.rowcount == 1
    conn.commit()

    got = conn.execute(
        f"SELECT {','.join(_COMPARE)} FROM research_experiments WHERE experiment_id=?",
        (norm["experiment_id"],)).fetchone()
    if got is None:
        # INSERT OR IGNORE 也吞 NOT NULL 违约；0 行不能被报告成写成功。
        raise RuntimeError(
            f"实验 {norm['experiment_id']} 写入后读不到行（INSERT OR IGNORE 吞掉了错误）")
    expected = tuple(norm[c] for c in _COMPARE)
    if tuple(got) != expected:
        raise ExperimentConflict(
            f"experiment_id={norm['experiment_id']} 已存在且内容不同；"
            "⛔ 台账不可变（同 id 只能有一种内容）")

    stored = _stored_row(conn, norm["experiment_id"])
    assert stored is not None  # 上面刚读到
    path = Path(jsonl_path) if jsonl_path is not None else _default_jsonl_path()
    # 新插入必补；同 id 重试也可能补上「表已 commit、JSONL 还缺」的崩溃残局。
    if inserted or norm["experiment_id"] not in _jsonl_ids(path):
        _append_jsonl(path, stored)
    return norm["experiment_id"]


def reconcile_jsonl(conn: sqlite3.Connection, *,
                    jsonl_path: str | Path | None = None) -> int:
    """从表重建 JSONL 里缺失的行；返回补写条数（幂等，已经是全量则返回 0）。

    用于 ``record`` 在「表 commit 之后、文件 append 之前」崩溃的残局。
    ⛔ 只追加、不重写、不删除；坏行 ⇒ ValueError（审计历史不可信，不静默修补）。
    """
    init_schema(conn)
    path = Path(jsonl_path) if jsonl_path is not None else _default_jsonl_path()
    known = _jsonl_ids(path)
    missing: list[dict] = []
    for values in conn.execute(
            f"SELECT {','.join(COLUMNS)} FROM research_experiments"
            " ORDER BY created_at, experiment_id"):
        row = dict(zip(COLUMNS, values))
        if row["experiment_id"] not in known:
            missing.append(row)
    for row in missing:
        _append_jsonl(path, row)
    return len(missing)


def count_experiments(conn: sqlite3.Connection, protocol_id: str) -> int:
    """该协议已烧掉的 trial 数（R6b 夜间队列的 ``iteration_budget`` 口径）。

    与 :func:`family_trial_count` 同一条规则，只是按 ``protocol_id`` 而不是
    ``mechanism_family`` 聚合：只数 ``PASS / WEAK_PASS / FAIL``，单位是互不相同的
    实验条件 ``(protocol_id, spec_hash, data_start, data_end, git_sha)``。
    ``INVALID`` 是基础设施失败，不烧 ``iteration_budget``。
    """
    if not isinstance(protocol_id, str) or not protocol_id:
        raise ValueError("protocol_id 须为非空 str")
    init_schema(conn)
    q = ("SELECT COUNT(*) FROM (SELECT DISTINCT protocol_id, spec_hash, data_start,"
         " data_end, git_sha FROM research_experiments WHERE protocol_id=?"
         f" AND verdict IN ({','.join('?' for _ in COUNTED_VERDICTS)}))")
    return int(conn.execute(q, (protocol_id, *COUNTED_VERDICTS)).fetchone()[0])


def family_trial_count(conn: sqlite3.Connection, mechanism_family: str) -> int:
    """该机制族已烧掉的 trial 数。

    只数 ``PASS/WEAK_PASS/FAIL``（INVALID 不计），单位是**互不相同的实验条件**
    ``(protocol_id, spec_hash, data_start, data_end, git_sha)`` —— 显式 id 的重跑
    若条件完全相同，不额外烧 trial（见模块 docstring）。
    """
    if not isinstance(mechanism_family, str) or not mechanism_family:
        raise ValueError("mechanism_family 须为非空 str")
    init_schema(conn)
    q = ("SELECT COUNT(*) FROM (SELECT DISTINCT protocol_id, spec_hash, data_start,"
         " data_end, git_sha FROM research_experiments WHERE mechanism_family=?"
         f" AND verdict IN ({','.join('?' for _ in COUNTED_VERDICTS)}))")
    return int(conn.execute(q, (mechanism_family, *COUNTED_VERDICTS)).fetchone()[0])


def _margin_of(value: Any) -> float | None:
    """兼容两种 gate_margins 形状：``{gate: 0.1}`` 与 R2b 的
    ``{gate: {"value":..., "threshold":..., "margin": 0.1, ...}}``。"""
    if isinstance(value, dict):
        value = value.get("margin")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def gate_census(conn: sqlite3.Connection) -> dict:
    """按 verdict 计数 + 每个闸的 margin 中位数（给 R3.3 用）。"""
    init_schema(conn)
    verdict_counts = {v: 0 for v in VERDICTS}
    per_gate: dict[str, list[float]] = {}
    for verdict, margins_json in conn.execute(
            "SELECT verdict, gate_margins_json FROM research_experiments"):
        if verdict in verdict_counts:
            verdict_counts[verdict] += 1
        try:
            margins = json.loads(margins_json)
        except (TypeError, json.JSONDecodeError):
            continue
        if not isinstance(margins, dict):
            continue
        for gate, raw in margins.items():
            m = _margin_of(raw)
            if m is not None:
                per_gate.setdefault(gate, []).append(m)
    return {
        "verdict_counts": verdict_counts,
        "margin_median_by_gate": {
            gate: float(statistics.median(vals)) for gate, vals in sorted(per_gate.items())
        },
    }
