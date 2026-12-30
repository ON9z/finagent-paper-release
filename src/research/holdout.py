# -*- coding: utf-8 -*-
"""研究翼 R1 — **封存期租约**（一次性、可审计、⛔ 不自动回收）。

## 状态机（逐字来自任务书）

    issued ──consume(run_id)──> in_progress ──finish(run_id, result_hash)──> consumed
       │                              │
       └──────expire(by="human:…")────┴──────────────> expired

- ``require_allowed`` 只认 ``in_progress`` **且** ``run_id`` 与 DB 记录**一致**。
  ⛔ 仅 ``issued`` 不够：签发 ≠ 开封。换一个 ``run_id`` 读同一租约 ⇒ 拒
  （防同一次开封被第二次运行复用）。
- 崩溃遗留的 ``in_progress`` **不会自动过期**：它继续阻止新租约，必须人工
  ``expire`` 后才能再发。重跑要烧掉一次 trial，⛔ 不许当免费重试。
- ``expire`` 也允许作用于 ``issued``（被签发后永远没开封的租约否则无路可清）；
  ``consumed`` 是终态，⛔ 不可过期（一次已完成的封存检验不能被抹掉）。

## 封存边界从哪来

``holdout_lock_date`` **只从协议文件读**（``protocol.load`` 已校验哈希与
preregistry 链）。本模块⛔不重算锁日期、⛔不读市场库的交易日历 ——
锁日期在登记那一刻冻结，之后数据增长不得移动边界。

## 审计

``research_holdout_access`` 记录 **issued / opened / consumed / expired / denied**。
被拒事件也写（``denied`` + ``detail`` JSON 里的 reason），所以「有人试过读封存段」
不会因为被拒而消失。denied 事件用一个占位 lease_id ``"-"``（该租约根本没有被创建）。

## 与 ``load_panel`` 的接线

``load_panel(..., assert_end=lambda d: holdout.require_allowed(
        conn, d, protocol_id=pid, lease_id=lid, run_id=run))
`` —— 检查在打开 DB **之前**执行（见 ``src.research.panel`` 的契约）。

⚠ **`require_allowed` 需要可写连接**：被拒事件必须落 ``research_holdout_access``，
所以它在拒绝路径上 INSERT + commit（⛔ 会隐式提交调用方事务）。它**不建表**：
schema 由 :func:`init_schema` 或首次 :func:`issue_lease` 创建。训练段
（``end <= lock``）在读完协议文件后直接返回，**不碰 DB**。
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.research import protocol as protocol_mod
from src.research.protocol import coerce_date

__all__ = [
    "HoldoutDenied",
    "LeaseDenied",
    "consume",
    "expire",
    "finish",
    "init_schema",
    "issue_lease",
    "lock_date",
    "require_allowed",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_holdout_leases (
  lease_id TEXT PRIMARY KEY,
  protocol_id TEXT NOT NULL,
  spec_hash TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('issued','in_progress','consumed','expired')),
  issued_at TEXT NOT NULL, opened_at TEXT, consumed_at TEXT,
  run_id TEXT, result_hash TEXT);
CREATE INDEX IF NOT EXISTS idx_research_holdout_leases_protocol
  ON research_holdout_leases(protocol_id, status);
CREATE TABLE IF NOT EXISTS research_holdout_access (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lease_id TEXT NOT NULL, protocol_id TEXT NOT NULL,
  event TEXT NOT NULL,
  at TEXT NOT NULL, detail TEXT);
CREATE INDEX IF NOT EXISTS idx_research_holdout_access_protocol
  ON research_holdout_access(protocol_id, event);
"""

_EVENTS = ("issued", "opened", "consumed", "expired", "denied")


class LeaseDenied(RuntimeError):
    """租约状态机拒绝（重复签发 / 状态不对 / run_id 不符 …）。``reason`` 是机器可读原因。"""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


class HoldoutDenied(RuntimeError):
    """封存期访问被拒（缺租约 / 伪租约 / 协议或 spec 不匹配 / run_id 不符）。"""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _begin_immediate(conn: sqlite3.Connection) -> None:
    """``BEGIN IMMEDIATE``；调用方若已开事务则沿用（⛔ 不嵌套 BEGIN）。"""
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")


def _detail(**kw: Any) -> str:
    return json.dumps(kw, ensure_ascii=False, sort_keys=True)


def _log(conn: sqlite3.Connection, lease_id: str, protocol_id: str,
         event: str, detail: str | None = None) -> None:
    if event not in _EVENTS:
        raise ValueError(f"未知 access event {event!r}")
    conn.execute(
        "INSERT INTO research_holdout_access(lease_id,protocol_id,event,at,detail)"
        " VALUES(?,?,?,?,?)", (lease_id, protocol_id, event, _now(), detail))


_LEASE_COLS = ("lease_id", "protocol_id", "spec_hash", "status", "run_id", "result_hash")


def _lease_row(conn: sqlite3.Connection, lease_id: str) -> dict | None:
    row = conn.execute(
        f"SELECT {','.join(_LEASE_COLS)} FROM research_holdout_leases WHERE lease_id=?",
        (lease_id,)).fetchone()
    return dict(zip(_LEASE_COLS, row)) if row is not None else None


def _load_protocol_or_reason(protocol_id: str, dir: str | Path | None):
    """读协议（含哈希 + preregistry 链校验）。

    Returns ``(proto, None)`` 或 ``(None, reason)`` —— reason 区分
    ``unknown_protocol``（读不到）与 ``protocol_tampered``（读到了但校验失败），
    两者在审计日志里是不同的病（⛔ 不合并成一句话）。
    """
    try:
        return protocol_mod.load(protocol_id, dir=dir), None
    except protocol_mod.ProtocolNotFound:
        return None, "unknown_protocol"
    except protocol_mod.ProtocolTampered:
        return None, "protocol_tampered"


def lock_date(protocol_id: str, *, dir: str | Path | None = None):
    """协议冻结的封存锁日期（``datetime.date``）。"""
    proto, reason = _load_protocol_or_reason(protocol_id, dir)
    if proto is None:
        raise HoldoutDenied(reason, f"协议 {protocol_id!r} 读不到或校验失败（⛔ fail-closed）")
    return coerce_date(proto["holdout_lock_date"], "holdout_lock_date")


# ── 签发 / 开封 / 完成 / 过期 ────────────────────────────────────────────────
def issue_lease(conn: sqlite3.Connection, protocol_id: str, spec_hash: str, *,
                run_id: str, dir: str | Path | None = None) -> str:
    """签发一张租约（``issued``）。协议必须已登记且链完整。

    Raises
    ------
    LeaseDenied
        ``unknown_protocol`` / ``protocol_tampered`` / ``already_consumed`` /
        ``outstanding``（已有 issued 或 in_progress，⛔ 不自动回收）。
    """
    init_schema(conn)
    if not isinstance(protocol_id, str) or not protocol_id:
        raise ValueError("protocol_id 须为非空 str")
    if not isinstance(spec_hash, str) or not spec_hash:
        raise ValueError("spec_hash 须为非空 str")
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id 须为非空 str")

    proto, reason = _load_protocol_or_reason(protocol_id, dir)
    if proto is None:
        _log(conn, "-", protocol_id, "denied",
             _detail(reason=reason, run_id=run_id))
        conn.commit()
        raise LeaseDenied(reason,
                          f"协议 {protocol_id!r} 读不到或校验失败 ⇒ 拒绝签发")

    try:
        _begin_immediate(conn)
        done = conn.execute(
            "SELECT lease_id FROM research_holdout_leases"
            " WHERE protocol_id=? AND status='consumed' LIMIT 1",
            (protocol_id,)).fetchone()
        if done is not None:
            _log(conn, "-", protocol_id, "denied",
                 _detail(reason="already_consumed", existing=done[0], run_id=run_id))
            conn.commit()
            raise LeaseDenied("already_consumed",
                              f"协议 {protocol_id!r} 的封存段已被 {done[0]} 消费过")
        open_row = conn.execute(
            "SELECT lease_id, status FROM research_holdout_leases"
            " WHERE protocol_id=? AND status IN ('issued','in_progress') LIMIT 1",
            (protocol_id,)).fetchone()
        if open_row is not None:
            _log(conn, open_row[0], protocol_id, "denied",
                 _detail(reason="outstanding", status=open_row[1], run_id=run_id))
            conn.commit()
            raise LeaseDenied(
                "outstanding",
                f"协议 {protocol_id!r} 已有未了结租约 {open_row[0]}"
                f"（status={open_row[1]}）；⛔ 不自动回收，需人工 expire")

        lease_id = "lease-" + uuid.uuid4().hex[:16]
        conn.execute(
            "INSERT INTO research_holdout_leases"
            "(lease_id,protocol_id,spec_hash,status,issued_at,run_id)"
            " VALUES(?,?,?,'issued',?,NULL)",
            (lease_id, protocol_id, spec_hash, _now()))
        _log(conn, lease_id, protocol_id, "issued", _detail(run_id=run_id))
        conn.commit()
        return lease_id
    except LeaseDenied:
        raise
    except Exception:
        conn.rollback()
        raise


def consume(conn: sqlite3.Connection, lease_id: str, *, run_id: str) -> None:
    """``issued -> in_progress`` 并写入 ``run_id``（同一个 ``BEGIN IMMEDIATE``）。"""
    init_schema(conn)
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id 须为非空 str")
    try:
        _begin_immediate(conn)
        row = _lease_row(conn, lease_id)
        if row is None:
            _log(conn, lease_id, "-", "denied", _detail(reason="unknown_lease", run_id=run_id))
            conn.commit()
            raise LeaseDenied("unknown_lease", f"租约 {lease_id!r} 不存在")
        if row["status"] != "issued":
            _log(conn, lease_id, row["protocol_id"], "denied",
                 _detail(reason="bad_status", status=row["status"], run_id=run_id))
            conn.commit()
            raise LeaseDenied("bad_status",
                              f"租约 {lease_id!r} 状态为 {row['status']}，只有 issued 可 consume")
        cur = conn.execute(
            "UPDATE research_holdout_leases"
            " SET status='in_progress', run_id=?, opened_at=?"
            " WHERE lease_id=? AND status='issued'",
            (run_id, _now(), lease_id))
        if cur.rowcount != 1:
            conn.rollback()
            raise LeaseDenied("state_changed", f"租约 {lease_id!r} 的 UPDATE 未命中 1 行")
        _log(conn, lease_id, row["protocol_id"], "opened", _detail(run_id=run_id))
        conn.commit()
    except LeaseDenied:
        raise
    except Exception:
        conn.rollback()
        raise


def finish(conn: sqlite3.Connection, lease_id: str, *, run_id: str,
           result_hash: str) -> None:
    """``in_progress -> consumed``；``run_id`` 必须与 consume 时一致。"""
    init_schema(conn)
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("run_id 须为非空 str")
    if not isinstance(result_hash, str) or not result_hash.strip():
        raise ValueError("result_hash 须为非空 str")
    try:
        _begin_immediate(conn)
        row = _lease_row(conn, lease_id)
        if row is None:
            _log(conn, lease_id, "-", "denied",
                 _detail(reason="unknown_lease", run_id=run_id))
            conn.commit()
            raise LeaseDenied("unknown_lease", f"租约 {lease_id!r} 不存在")
        if row["status"] != "in_progress":
            _log(conn, lease_id, row["protocol_id"], "denied",
                 _detail(reason="bad_status", status=row["status"], run_id=run_id))
            conn.commit()
            raise LeaseDenied("bad_status",
                              f"租约 {lease_id!r} 状态为 {row['status']}，只有 in_progress 可 finish")
        if row["run_id"] != run_id:
            _log(conn, lease_id, row["protocol_id"], "denied",
                 _detail(reason="run_mismatch", run_id=run_id))
            conn.commit()
            raise LeaseDenied("run_mismatch",
                              f"租约 {lease_id!r} 由 run_id={row['run_id']!r} 开封，"
                              f"⛔ 不能由 {run_id!r} 完成")
        cur = conn.execute(
            "UPDATE research_holdout_leases"
            " SET status='consumed', consumed_at=?, result_hash=?"
            " WHERE lease_id=? AND status='in_progress' AND run_id=?",
            (_now(), result_hash, lease_id, run_id))
        if cur.rowcount != 1:
            conn.rollback()
            raise LeaseDenied("state_changed", f"租约 {lease_id!r} 的 UPDATE 未命中 1 行")
        _log(conn, lease_id, row["protocol_id"], "consumed",
             _detail(run_id=run_id, result_hash=result_hash))
        conn.commit()
    except LeaseDenied:
        raise
    except Exception:
        conn.rollback()
        raise


def expire(conn: sqlite3.Connection, lease_id: str, *, by: str) -> None:
    """**人工**显式过期 ``issued``/``in_progress``；``consumed`` 是终态不可过期。

    ⛔ 本模块**不提供**自动过期 / 超时回收：崩溃遗留的 ``in_progress`` 必须有人
    显式调用这里（并留下 ``by``），否则它永久阻止新租约 —— 这是有意的摩擦。
    """
    init_schema(conn)
    if not isinstance(by, str) or not by.strip():
        raise ValueError("by 须为非空 str（人工身份，如 'human:test'）")
    try:
        _begin_immediate(conn)
        row = _lease_row(conn, lease_id)
        if row is None:
            _log(conn, lease_id, "-", "denied", _detail(reason="unknown_lease", by=by))
            conn.commit()
            raise LeaseDenied("unknown_lease", f"租约 {lease_id!r} 不存在")
        if row["status"] not in ("issued", "in_progress"):
            _log(conn, lease_id, row["protocol_id"], "denied",
                 _detail(reason="bad_status", status=row["status"], by=by))
            conn.commit()
            raise LeaseDenied(
                "bad_status",
                f"租约 {lease_id!r} 状态为 {row['status']}；只能人工过期 issued/in_progress")
        cur = conn.execute(
            "UPDATE research_holdout_leases SET status='expired'"
            " WHERE lease_id=? AND status=?",
            (lease_id, row["status"]))
        if cur.rowcount != 1:
            conn.rollback()
            raise LeaseDenied("state_changed", f"租约 {lease_id!r} 的 UPDATE 未命中 1 行")
        _log(conn, lease_id, row["protocol_id"], "expired",
             _detail(by=by, previous=row["status"], run_id=row["run_id"]))
        conn.commit()
    except LeaseDenied:
        raise
    except Exception:
        conn.rollback()
        raise


# ── 封存期访问闸 ────────────────────────────────────────────────────────────
def protocol_impl_hash(proto: dict) -> str:
    impl = proto.get("implemented_by")
    return impl.get("hash") if isinstance(impl, dict) else ""


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,)).fetchone() is not None


def _require_audit_schema(conn: sqlite3.Connection) -> None:
    """封存判定/审计前断言表已建；缺表 ⇒ ``HoldoutDenied(schema_missing)``。

    ⛔ 这不是自动建表的替代：表都不在时连 denied 事件都无处落，所以这次拒绝
    **没有审计记录** —— 唯一诚实的处理是 fail-closed 并点名原因。
    """
    missing = [t for t in ("research_holdout_leases", "research_holdout_access")
               if not _table_exists(conn, t)]
    if missing:
        raise HoldoutDenied(
            "schema_missing",
            f"holdout schema 未初始化（缺 {missing}）⇒ 拒绝封存判定；"
            "调用前必须先 init_schema(conn) 或 issue_lease(...)")


def require_allowed(conn: sqlite3.Connection, end, *, protocol_id: str,
                    lease_id: str | None = None,
                    run_id: str | None = None,
                    dir: str | Path | None = None) -> None:
    """``load_panel(assert_end=...)`` 的注入点。放行返回 ``None``，否则 :class:`HoldoutDenied`。

    - ``end <= lock_date`` ⇒ 放行（训练段，不需要租约，⛔ 不碰 DB）；
    - ``end >  lock_date`` 且无 ``lease_id`` ⇒ 拒；
    - 有租约：必须存在、protocol 匹配、``status == 'in_progress'``、
      ``run_id`` 与 DB 记录一致、``spec_hash == protocol['implemented_by']['hash']``。
      仅 ``issued`` ⇒ 拒；换 ``run_id`` ⇒ 拒；``consumed`` ⇒ 拒（封存段是一次性的）。

    ⚠ 需要**可写**连接（被拒事件要落库）；⛔ 不建表 —— schema 由
    :func:`init_schema` / :func:`issue_lease` 创建。拒绝分支会 commit（显式事件日志），
    调用方不应把本次判定包在自己的长事务里。

    ⚠ **schema 未初始化**时（封存侧或协议读不到），本函数抛
    ``HoldoutDenied("schema_missing")``，⛔ 不是 ``sqlite3.OperationalError``：
    表都不在时连 denied 事件都无处落，这次拒绝因此**没有审计记录**，但仍然是
    一个可被 ``except HoldoutDenied`` 捕获的 fail-closed 判定。训练段
    （``end <= lock``）不查 schema，也不需要表。
    """
    end_d = coerce_date(end, "end")

    proto, reason = _load_protocol_or_reason(protocol_id, dir)
    if proto is None:
        _require_audit_schema(conn)  # 缺表 ⇒ schema_missing（同一条 fail-closed 契约）
        _log(conn, lease_id or "-", protocol_id, "denied",
             _detail(reason=reason, end=end_d.isoformat()))
        conn.commit()
        raise HoldoutDenied(
            reason,
            f"协议 {protocol_id!r} 读不到或校验失败 ⇒ 无法判定封存边界（⛔ fail-closed）")

    lock = coerce_date(proto["holdout_lock_date"], "holdout_lock_date")
    if end_d <= lock:
        return

    _require_audit_schema(conn)  # 下面要读写 leases + 落 denied 日志

    def deny(reason: str, extra: dict | None = None) -> None:
        _log(conn, lease_id or "-", protocol_id, "denied",
             _detail(reason=reason, end=end_d.isoformat(), lock=lock.isoformat(),
                     run_id=run_id, **(extra or {})))
        conn.commit()
        raise HoldoutDenied(
            reason,
            f"end={end_d} 晚于封存锁 {lock}：{reason}")

    if not lease_id:
        deny("missing_lease")

    row = _lease_row(conn, lease_id)
    if row is None:
        deny("unknown_lease")
    if row["protocol_id"] != protocol_id:
        deny("protocol_mismatch", {"lease_protocol": row["protocol_id"]})
    if row["status"] != "in_progress":
        # 含 issued：签发 ≠ 开封；也含 consumed/expired。
        deny("lease_status", {"status": row["status"]})
    if not run_id or row["run_id"] != run_id:
        deny("run_mismatch", {"lease_run_id": row["run_id"]})
    expected = protocol_impl_hash(proto)
    if row["spec_hash"] != expected:
        deny("spec_hash_mismatch",
             {"lease_spec_hash": row["spec_hash"], "protocol_spec_hash": expected})
