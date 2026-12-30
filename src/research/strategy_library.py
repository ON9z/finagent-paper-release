# -*- coding: utf-8 -*-
"""策略库：给研究翼的 spec 加「命名版本 / 血缘 / 回滚」的只读事实层。

研究翼本来就有内容寻址的 ``specs/<sha256>.json``、协议与实验台账；缺的是把
「同一个策略的第 N 版」串起来的东西。本模块**只追加不可变事实**：

- 每条记录 = ``(name, version, spec_hash, protocol_id, data_start, data_end,
  git_sha, parent, author, created_at, note)`` + 哈希链（``prev_entry_hash``、
  ``entry_hash``）。
- **不存 status**。``validated`` 在读取时从 ``research_experiments`` 精确匹配
  ``(protocol_id, spec_hash, data_start, data_end, git_sha)`` 派生 —— 物化状态会
  与台账漂移，最后变成一句没人敢信的标签。
- ``validated`` 只认 ``PASS`` / ``WEAK_PASS``；``FAIL`` / ``INVALID`` 是
  ``rejected``。同 spec 但换了协议/窗口/git_sha 的 PASS **不算**这一版的证据。
- ``rollback`` 追加一个指向旧 ``spec_hash`` 的**新版本**，⛔ 不改历史。

存储：``<research_root>/library/strategies.jsonl``，仅追加；写时用内核锁 +
``fsync``。spec 正文仍只存在 ``specs/<hash>.json``（⛔ 不建第二份 spec 库）。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from src.research import ledger, protocol
from src.research.code_spec import spec_artifact_path, write_spec_artifact
from src.research.spec import canonical_hash, validate_spec
from src.utils.resource_lock import resource_lock

__all__ = [
    "LibraryError",
    "LibraryTampered",
    "append_from_experiment",
    "create",
    "diff",
    "get",
    "latest",
    "ledger_detail",
    "library_path",
    "load_spec",
    "names",
    "rollback",
    "status",
    "versions",
]

SCHEMA_VERSION = 1
AUTHORS = ("human", "ai", "auto")
STATES = ("validated", "rejected", "unvalidated", "orphan")
_FIELDS = (
    "schema_version", "name", "version", "spec_hash", "protocol_id",
    "data_start", "data_end", "git_sha", "parent", "author", "created_at",
    "note", "prev_entry_hash", "entry_hash",
)


class LibraryError(RuntimeError):
    """非法请求（重复版本、未知名字、缺证据等）。"""


class LibraryTampered(RuntimeError):
    """哈希链断裂 / 记录被改写。"""


def library_path(root: str | Path | None = None) -> Path:
    base = Path(root) if root is not None else protocol.research_dir()
    return base / "library" / "strategies.jsonl"


def _lock_path(root: str | Path | None = None) -> str:
    return str(library_path(root).with_suffix(".lock"))


def _canonical(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _iso_date(value: Any, field: str) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip()[:10], "%Y-%m-%d").date().isoformat()
        except ValueError:
            pass
    raise LibraryError(f"{field} 须为 YYYY-MM-DD，得到 {value!r}")


def _payload(entry: dict) -> dict:
    return {k: entry.get(k) for k in _FIELDS
            if k not in ("prev_entry_hash", "entry_hash")}


def _entry_hash(prev: str | None, payload: dict) -> str:
    raw = f"{prev or ''}|{_canonical(payload)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _read(root: str | Path | None = None) -> list[dict]:
    path = library_path(root)
    if not path.exists():
        return []
    entries: list[dict] = []
    prev = None
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as exc:
                raise LibraryTampered(f"line {lineno}: 非法 JSON ({exc})") from exc
            missing = [k for k in _FIELDS if k not in entry]
            if missing:
                raise LibraryTampered(f"line {lineno}: 缺字段 {missing}")
            if entry["prev_entry_hash"] != prev:
                raise LibraryTampered(
                    f"line {lineno}: prev_entry_hash 与上一条不连续")
            expect = _entry_hash(prev, _payload(entry))
            if expect != entry["entry_hash"]:
                raise LibraryTampered(
                    f"line {lineno}: entry_hash 不符（记录被改写）")
            entries.append(entry)
            prev = entry["entry_hash"]
    return entries


def _append(entry: dict, root: str | Path | None = None) -> dict:
    path = library_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = _canonical(entry) + "\n"
    with resource_lock(_lock_path(root), timeout_s=10.0,
                       on_unavailable="deny") as got:
        if not got:
            raise LibraryError("library 正被另一个进程写入（锁未取得）")
        # 锁内重读：版本号与 prev hash 必须基于最新状态
        entries = _read(root)
        prev = entries[-1]["entry_hash"] if entries else None
        entry["prev_entry_hash"] = prev
        entry["entry_hash"] = _entry_hash(prev, _payload(entry))
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(_canonical(entry) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return entry


def _by_name(entries: list[dict], name: str) -> list[dict]:
    return [e for e in entries if e["name"] == name]


def names(*, root: str | Path | None = None) -> list[str]:
    """全部策略名（排序去重）；只读哈希链。"""
    return sorted({str(e["name"]) for e in _read(root)})


def versions(name: str, *, root: str | Path | None = None) -> list[dict]:
    if not isinstance(name, str) or not name.strip():
        raise LibraryError("name 须为非空 str")
    return _by_name(_read(root), name.strip())


def latest(name: str, *, root: str | Path | None = None) -> dict | None:
    found = versions(name, root=root)
    return found[-1] if found else None


def get(name: str, version: int, *, root: str | Path | None = None) -> dict:
    if not isinstance(version, int) or isinstance(version, bool):
        raise LibraryError(f"version 须为 int，得到 {version!r}")
    for entry in versions(name, root=root):
        if entry["version"] == version:
            return entry
    raise LibraryError(f"策略 {name!r} 没有版本 {version}")


def _check_name(name: str) -> str:
    if not isinstance(name, str) or not name.strip():
        raise LibraryError("name 须为非空 str")
    name = name.strip()
    if len(name) > 64 or any(ch.isspace() for ch in name):
        raise LibraryError("name 须 ≤64 字符且不含空白")
    return name


def _check_author(author: str) -> str:
    if author not in AUTHORS:
        raise LibraryError(f"author 须为 {AUTHORS}，得到 {author!r}")
    return author


def create(name: str, spec: dict, *, protocol_id: str, data_start: Any,
           data_end: Any, git_sha: str, author: str, parent: int | None = None,
           note: str = "", root: str | Path | None = None) -> dict:
    """追加一版策略；版本号 = 同名现有最大版本 + 1。

    ``spec`` 先经 :func:`validate_spec` 规范化并落 ``specs/<hash>.json``；
    ``protocol_id`` 非空、``data_start <= data_end``、``git_sha`` 非空。
    """
    name = _check_name(name)
    author = _check_author(author)
    if not isinstance(protocol_id, str) or not protocol_id.strip():
        raise LibraryError("protocol_id 须为非空 str")
    if not isinstance(git_sha, str) or not git_sha.strip():
        raise LibraryError("git_sha 须为非空 str（否则证据条件无法固定）")
    start = _iso_date(data_start, "data_start")
    end = _iso_date(data_end, "data_end")
    if end < start:
        raise LibraryError(f"data_end={end} 早于 data_start={start}")

    norm = validate_spec(spec)
    spec_hash = canonical_hash(norm)
    existing = versions(name, root=root)
    if parent is None and existing:
        parent = existing[-1]["version"]
    if parent is not None:
        get(name, int(parent), root=root)  # 不存在 ⇒ LibraryError
    version = existing[-1]["version"] + 1 if existing else 1
    if any(e["version"] == version for e in existing):
        raise LibraryError(f"版本 {version} 已存在（并发写？）")

    # 复用既有内容寻址存储：spec 正文只有这一份
    if not spec_artifact_path(spec_hash, root=root).exists():
        write_spec_artifact(norm, root=root)

    entry = {
        "schema_version": SCHEMA_VERSION,
        "name": name,
        "version": version,
        "spec_hash": spec_hash,
        "protocol_id": protocol_id.strip(),
        "data_start": start,
        "data_end": end,
        "git_sha": git_sha.strip(),
        "parent": parent,
        "author": author,
        "created_at": _now(),
        "note": str(note or ""),
        "prev_entry_hash": None,
        "entry_hash": None,
    }
    return _append(entry, root=root)


def _ledger_row(entry: dict, *, db_path: str | Path | None = None) -> dict | None:
    """精确匹配 5 元条件的实验行；不存在/表不存在 ⇒ ``None``。"""
    path = Path(db_path) if db_path is not None else (
        Path(protocol.research_dir()) / "ledger.db")
    if not path.exists():
        return None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        return None
    try:
        row = conn.execute(
            "SELECT experiment_id, verdict, created_at FROM research_experiments"
            " WHERE protocol_id=? AND spec_hash=? AND data_start=? AND data_end=?"
            " AND git_sha=?", (entry["protocol_id"], entry["spec_hash"],
                              entry["data_start"], entry["data_end"],
                              entry["git_sha"])).fetchone()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return dict(row) if row is not None else None


def ledger_detail(entry: dict, *,
                  db_path: str | Path | None = None) -> dict | None:
    """精确匹配 5 元条件的**完整**实验行；只读，不建表、不写库。"""
    path = Path(db_path) if db_path is not None else (
        Path(protocol.research_dir()) / "ledger.db")
    if not path.exists():
        return None
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        return None
    try:
        row = conn.execute(
            "SELECT experiment_id, protocol_id, spec_hash, git_sha,"
            " data_start, data_end, mechanism_family, metrics_json,"
            " gate_margins_json, verdict, duration_s, rss_peak_mb, created_at"
            " FROM research_experiments"
            " WHERE protocol_id=? AND spec_hash=? AND data_start=? AND data_end=?"
            " AND git_sha=?", (entry["protocol_id"], entry["spec_hash"],
                              entry["data_start"], entry["data_end"],
                              entry["git_sha"])).fetchone()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return dict(row) if row is not None else None


def status(name: str, version: int | None = None, *,
           root: str | Path | None = None,
           db_path: str | Path | None = None) -> dict:
    """读取时派生状态；``validated`` 只来自精确匹配的 PASS/WEAK_PASS 行。"""
    entry = (latest(name, root=root) if version is None
             else get(name, int(version), root=root))
    if entry is None:
        raise LibraryError(f"策略 {name!r} 还没有任何版本")
    spec_present = spec_artifact_path(entry["spec_hash"], root=root).exists()
    row = _ledger_row(entry, db_path=db_path)
    if not spec_present:
        state, reason = "orphan", "spec_artifact_missing"
    elif row is None:
        state, reason = "unvalidated", "no_matching_experiment"
    elif row["verdict"] in ("PASS", "WEAK_PASS"):
        state, reason = "validated", "experiment_passed"
    else:
        state, reason = "rejected", f"experiment_{row['verdict'].lower()}"
    return {
        "name": entry["name"], "version": entry["version"],
        "spec_hash": entry["spec_hash"], "protocol_id": entry["protocol_id"],
        "data_start": entry["data_start"], "data_end": entry["data_end"],
        "git_sha": entry["git_sha"], "state": state, "reason": reason,
        "spec_present": spec_present,
        "experiment": row,
        "ledger_rows": 1 if row is not None else 0,
    }


def load_spec(name: str, version: int, *,
              root: str | Path | None = None) -> dict:
    """读回某版本的**规范化** spec；正文缺失/哈希不符 ⇒ 抛错。"""
    return _load_spec(get(name, version, root=root), root=root)


def _load_spec(entry: dict, root: str | Path | None = None) -> dict:
    path = spec_artifact_path(entry["spec_hash"], root=root)
    if not path.exists():
        raise LibraryError(
            f"v{entry['version']} 的 spec 正文不在 {path}（orphan）")
    spec = json.loads(path.read_text(encoding="utf-8"))
    if canonical_hash(validate_spec(spec)) != entry["spec_hash"]:
        raise LibraryTampered(
            f"v{entry['version']} 的 spec 文件与登记哈希不符")
    return spec


def _flatten(obj: Any, prefix: str, out: dict[str, Any]) -> None:
    if isinstance(obj, dict):
        for key in sorted(obj):
            _flatten(obj[key], f"{prefix}.{key}" if prefix else key, out)
    elif isinstance(obj, list):
        out[prefix] = obj
    else:
        out[prefix] = obj


def diff(name: str, v1: int, v2: int, *,
         root: str | Path | None = None) -> dict:
    """规范化字段级差异；键序无关，⛔ 不做文本 diff。"""
    a = _load_spec(get(name, int(v1), root=root), root=root)
    b = _load_spec(get(name, int(v2), root=root), root=root)
    fa: dict[str, Any] = {}
    fb: dict[str, Any] = {}
    _flatten(a, "", fa)
    _flatten(b, "", fb)
    changes = [
        {"path": key, "a": fa.get(key, "<missing>"), "b": fb.get(key, "<missing>")}
        for key in sorted(set(fa) | set(fb))
        if fa.get(key, "<missing>") != fb.get(key, "<missing>")
    ]
    return {"name": name, "v1": int(v1), "v2": int(v2),
            "spec_hash_a": canonical_hash(a), "spec_hash_b": canonical_hash(b),
            "equal": not changes, "changes": changes[:200],
            "truncated": len(changes) > 200}


def rollback(name: str, version: int, *, author: str, note: str = "",
             root: str | Path | None = None) -> dict:
    """以旧版本为目标追加一个**新**版本；父版本 = 当前最新版。"""
    _check_author(author)
    target = get(name, int(version), root=root)
    spec = _load_spec(target, root=root)
    current = latest(name, root=root)
    return create(
        name, spec, protocol_id=target["protocol_id"],
        data_start=target["data_start"], data_end=target["data_end"],
        git_sha=target["git_sha"], author=author, parent=current["version"],
        note=(note or f"rollback to v{target['version']}"), root=root)


def append_from_experiment(row: dict, spec: dict, *, name: str | None = None,
                           author: str = "auto", note: str = "",
                           root: str | Path | None = None) -> dict | None:
    """把一次已入账的实验沉淀进库；同条件已存在 ⇒ 返回 ``None``。

    调用方必须是**刚写完 ledger** 的路径；本函数只追加事实，不改状态。
    """
    norm = validate_spec(spec)
    spec_hash = canonical_hash(norm)
    if spec_hash != row.get("spec_hash"):
        raise LibraryError(
            f"spec_hash 不符：入账 {row.get('spec_hash')} ≠ 本次 {spec_hash}")
    name = _check_name(name or str(row.get("mechanism_family") or
                                   f"protocol:{row.get('protocol_id')}"))
    same = [e for e in versions(name, root=root)
            if e["spec_hash"] == spec_hash
            and e["protocol_id"] == row.get("protocol_id")
            and e["data_start"] == row.get("data_start")
            and e["data_end"] == row.get("data_end")
            and e["git_sha"] == row.get("git_sha")]
    if same:
        return None
    return create(
        name, norm, protocol_id=str(row["protocol_id"]),
        data_start=row["data_start"], data_end=row["data_end"],
        git_sha=str(row["git_sha"]), author=author,
        note=note or f"experiment {row.get('experiment_id', '')}".strip(),
        root=root)
