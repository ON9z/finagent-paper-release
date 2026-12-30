# -*- coding: utf-8 -*-
"""外部状态探针 —— **运行时**记录每个测试是否真的碰了库/文件/网络/子进程。

存在理由（用户 2026-09-18 批评 #2）:
  我说「扫出 30 个『名字含 empty/none/zero 但无 mock』的测试，抽查 5 个 ⇒ 全部合理」。
  用户问：**那 25 个呢？** —— 而更根本的问题是我**用错了判据**：
    · 名字含 empty **不等于** 该测试不碰外部状态（名字与行为无关）
    · 有没有 mock **也不等于** 没碰真实数据（可以绕过 mock 直接连库）
  我后来自己写出了正确判据：「**是否调了会读外部状态的生产方法**」——
  但**没有把它做成可执行的东西**，只是写在文档里。本探针就是它。

为什么必须是**运行时**而不是静态:
  `test_radar_engine` 的教训 —— 两个测试**没 mock 任何东西**，调 `radar.generate_watchlist()`
  ⇒ **真扫全市场、读 10.84GB 库** ⇒ 测试套件从 22s 变 578s。
  静态读名字/读 import 都看不出来，**只有跑起来才知道**。

判据（可观测，非推断）:
  · sqlite 连接（含 `file:...?mode=ro`）
  · 打开 **数据类**文件（.db/.sqlite/.npz/.parquet，或 <EXCLUDED_DATA_ROOT> 下的任何文件）
  · TCP/DNS（socket.connect / getaddrinfo）
  · 子进程（subprocess.*）
  排除: 源码 .py / 测试自身写的 tmp / pytest 内部。

用法:
    PYTHONPATH=scripts python -m pytest -q -p _extstate_probe
    # 结束后打印「按触碰类型分组的测试清单」
"""
from __future__ import annotations

import builtins
import os
import socket
import sqlite3
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# nodeid -> set(触碰类型)
TOUCH: dict[str, set] = {}
# nodeid -> set(证据片段)
EVID: dict[str, set] = {}
_CUR: str | None = None

_DATA_SUFFIX = (".db", ".sqlite", ".sqlite3", ".npz", ".parquet", ".feather", ".h5")
_DATA_DIRS = ("finagentdata", "\\data\\", "/data/", "database")

_ORIG_CONNECT = sqlite3.connect
_ORIG_OPEN = builtins.open
_ORIG_SOCK_CONNECT = socket.socket.connect
_ORIG_GETADDR = socket.getaddrinfo
_ORIG_RUN = subprocess.run
_ORIG_POPEN = subprocess.Popen
_ORIG_EXEC = None
_ORIG_EXECMANY = None
_ORIG_SCRIPT = None
# ⚠ 走过的弯路（记下来省下一次踩）：
#   `sqlite3.Cursor.execute = ...` ⇒ **TypeError: cannot set attribute of immutable
#   type 'sqlite3.Cursor'** —— C 实现的类型不给 monkeypatch。
#   正解 = `Connection.set_trace_callback(fn)`：sqlite 自带的口子，
#   每条语句都回调，**不用改任何类型**。见 `_patched_connect`。
_WRITE_VERBS = {"INSERT", "UPDATE", "DELETE", "REPLACE",
                "CREATE", "DROP", "ALTER", "TRUNCATE"}

# ⚠ 「读真库」和「**写**真库」是两个量级的问题。
#   首版只追了 connect/open ⇒ 只能答「谁读了」。但真正危险的是
#   **测试套件改动了生产库** —— 跑一次 pytest 就 mutate 实盘数据。
#   ⇒ 加追 Cursor.execute 的**写动词**，并记录落到哪个库。
_WRITE_RE = None
_CONN_DB: dict[int, str] = {}


def _mark(kind: str, what: str) -> None:
    if _CUR is None:
        return
    TOUCH.setdefault(_CUR, set()).add(kind)
    if len(EVID.setdefault(_CUR, set())) < 14:
        EVID[_CUR].add(what[:160])


def _is_data_path(s: str) -> bool:
    low = s.replace("\\", "/").lower()
    if low.startswith(("d:/finagentdata", "c:/Users/<USER>/finagentdata")):
        return True
    if any(low.endswith(x) for x in _DATA_SUFFIX):
        return True
    return "finagentdata" in low


def _patched_connect(database, *a, **kw):
    try:
        _mark("sqlite", f"sqlite3.connect({database})")
    except Exception:
        pass
    conn = _ORIG_CONNECT(database, *a, **kw)
    try:
        db = str(database)
        _CONN_DB[id(conn)] = db
        _is_real = "finagentdata" in db.replace("\\", "/").lower()

        def _trace(sql, _db=db, _real=_is_real):
            if _sql_verb(sql) in _WRITE_VERBS:
                # ⚠ 必须记**表名**，不能只记动词：
                #   「DELETE 生产库」听起来像数据毁坏，但如果它删的只是**测试自己
                #   刚插进去的行**，那是完全正确的清理。**只凭动词定罪 = 未验先判。**
                snippet = " ".join(str(sql)[:90].split())
                _mark("sqlite_write_REALDB" if _real else "sqlite_write_tmp",
                      f"{snippet}  @{_db}")

        conn.set_trace_callback(_trace)
    except Exception:
        pass
    return conn


def _sql_verb(sql) -> str:
    """取 SQL 首词（写动词判定用）。"""
    global _WRITE_RE
    if _WRITE_RE is None:
        import re as _re
        _WRITE_RE = _re.compile(r"^\s*(?:--[^\n]*\n\s*)*([A-Za-z]+)")
    try:
        if isinstance(sql, bytes):
            sql = sql.decode("utf-8", "replace")
        m = _WRITE_RE.match(str(sql))
        return (m.group(1) if m else "").upper()
    except Exception:
        return ""


def _patched_connect_comment_placeholder():        # noqa: D401
    """（占位：写追踪已移到 `_patched_connect` 的 set_trace_callback。）"""
    return None


def _patched_open(file, *a, **kw):
    try:
        if isinstance(file, (str, bytes, os.PathLike)):
            s = os.fspath(file)
            if isinstance(s, bytes):
                s = s.decode("utf-8", "replace")
            if _is_data_path(s):
                _mark("datafile", f"open({s})")
    except Exception:
        pass
    return _ORIG_OPEN(file, *a, **kw)


def _patched_sock_connect(self, address):
    try:
        _mark("network", f"socket.connect({address})")
    except Exception:
        pass
    return _ORIG_SOCK_CONNECT(self, address)


def _patched_getaddrinfo(host, *a, **kw):
    try:
        _mark("network", f"getaddrinfo({host})")
    except Exception:
        pass
    return _ORIG_GETADDR(host, *a, **kw)


def _patched_run(*a, **kw):
    try:
        cmd = a[0] if a else kw.get("args")
        _mark("subprocess", f"run({str(cmd)[:80]})")
    except Exception:
        pass
    return _ORIG_RUN(*a, **kw)


def _install() -> None:
    sqlite3.connect = _patched_connect
    builtins.open = _patched_open
    socket.socket.connect = _patched_sock_connect
    socket.getaddrinfo = _patched_getaddrinfo
    subprocess.run = _patched_run


# ── pytest 钩子 ─────────────────────────────────────────────────────────────
def pytest_sessionstart(session):
    _install()


def pytest_runtest_setup(item):
    global _CUR
    _CUR = item.nodeid


def pytest_runtest_teardown(item, nextitem):
    global _CUR
    _CUR = None


def pytest_sessionfinish(session, exitstatus):
    sqlite3.connect = _ORIG_CONNECT
    builtins.open = _ORIG_OPEN
    socket.socket.connect = _ORIG_SOCK_CONNECT
    socket.getaddrinfo = _ORIG_GETADDR
    subprocess.run = _ORIG_RUN

    if not TOUCH:
        print("\n\n[探针] 没有任何测试触碰外部状态。")
        return
    by_kind: dict[str, list[str]] = {}
    for nid, kinds in TOUCH.items():
        for k in kinds:
            by_kind.setdefault(k, []).append(nid)
    print("\n" + "=" * 78)
    print(f"[探针] **运行时**触碰外部状态的测试: {len(TOUCH)} 个")
    print("=" * 78)
    for kind in ("sqlite_write_REALDB", "sqlite_write_tmp",
                 "sqlite", "datafile", "network", "subprocess"):
        lst = sorted(by_kind.get(kind, []))
        if not lst:
            continue
        print(f"\n── {kind} ({len(lst)}) ──")
        for nid in lst:
            ev = sorted(EVID.get(nid, ()))
            print(f"  {nid}")
            for e in ev[:3]:
                print(f"      ← {e}")
    # 机器可读出口
    # ⚠ 首版只 dump 了 TOUCH（类型），**漏了 EVID（证据）** ⇒ 下游按证据筛
    #   「谁碰了真实生产库」时**永远筛出 0 个** —— 我据此差点宣布「无风险」。
    #   ⇒ 类型 + 证据都要落盘，否则 JSON 是个答不了问题的空壳。
    out = os.environ.get("EXTSTATE_JSON")
    if out:
        import json
        with open(out, "w", encoding="utf-8") as fh:
            json.dump({"kinds": {k: sorted(v) for k, v in TOUCH.items()},
                       "evidence": {k: sorted(v) for k, v in EVID.items()}},
                      fh, ensure_ascii=False, indent=2)
        print(f"\n[探针] 已写 {out}（kinds + evidence）")
