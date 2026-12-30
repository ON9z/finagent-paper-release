# -*- coding: utf-8 -*-
"""喂靶：`empty_content=1` **不得**把「正常工具调用」算成空响应。

## 病（2026-10-20 实测，见 `docs/lifecycle-face-census-20261018.md` `§复核㉙`）

`finish_reason='tool_calls'` 时 `content` **本来就是 None**（载荷在 `message.tool_calls`、
`ok=1`）—— 而旧写法 `empty_content=1 if not content.strip() else 0` 把它记成 1。
读侧三处（`check_pending.check_llm_calls` / `post_deploy_verify._c_ann_reasoning_starved` /
`degenerate_llm_response_report`）把它当失败 ⇒ 每个有工具调用的交易日都报假红。

实测近 7 天：11 行 `empty_content=1` = **6 行 M1（length，真失败）+ 5 行 M2（tool_calls，
全生产 `portfolio_2`，成功）**。

## 本文件钉两向（⛔ 单向断言对「放松」方向失明）

· **收紧方向**：tool_calls + 空正文 ⇒ ⛔ 不计（写侧与三个读侧都测）
· **放松方向**：length + 空正文 ⇒ ✅ **必须计**（否则修法把真失败也一起放了）

⚠ 每个用例都跑**真**判据（真 DDL / 真 SQL 串 / 真 `main()`），⛔ 不重打一份判据。
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib
import sqlite3
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT))


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture()
def db(tmp_path, monkeypatch):
    """真 DDL（取自 `llm_client._CALLS_DDL`，⛔ 不手抄一份）+ 空库。"""
    from src.agent import llm_client

    p = tmp_path / "market_data.db"
    c = sqlite3.connect(str(p))
    c.execute(llm_client._CALLS_DDL)
    c.commit()
    c.close()
    return p


def _insert(p: pathlib.Path, ts: str, *, fr: str, empty: int, content_chars: int,
            ok: int = 1, account: str | None = None, usage: dict | None = None) -> None:
    c = sqlite3.connect(str(p))
    c.execute(
        "INSERT INTO llm_calls (ts,provider,model,ok,response_chars,finish_reason,"
        "empty_content,usage_json,account,origin) VALUES (?,?,?,?,?,?,?,?,?,'production')",
        (ts, "deepseek", "deepseek-flash", ok, content_chars, fr, empty,
         json.dumps(usage or {}), account))
    c.commit()
    c.close()


# ── ① 写侧：`_record_llm_call` 对 tool_calls 不再记 1 ─────────────────────────
class _Client:
    provider, model, task, account, origin = "deepseek", "deepseek-flash", None, "portfolio_2", "production"


def _body(finish_reason: str, content, tool_calls=None) -> dict:
    msg = {"role": "assistant", "content": content}
    if tool_calls is not None:
        msg["tool_calls"] = tool_calls
    return {"choices": [{"message": msg, "finish_reason": finish_reason}],
            "usage": {"completion_tokens": 10, "completion_tokens_details": {"reasoning_tokens": 0}}}


def test_writer_tool_calls_is_not_empty(db, monkeypatch):
    from src.agent import llm_client as lc
    monkeypatch.setattr(lc, "_CALLS_DB", str(db))
    monkeypatch.setattr(lc, "_calls_ready", False)
    monkeypatch.setattr(lc, "_calls_cols_ready", False)

    lc._record_llm_call(_Client(), {"messages": [{"role": "user", "content": "hi"}]},
                        ok=True, body=_body("tool_calls", None, [{"id": "c1", "type": "function"}]))
    lc._record_llm_call(_Client(), {"messages": [{"role": "user", "content": "hi"}]},
                        ok=True, body=_body("length", ""))

    got = list(sqlite3.connect(str(db)).execute(
        "SELECT finish_reason, empty_content, response_chars FROM llm_calls ORDER BY id"))
    assert got == [("tool_calls", 0, 0), ("length", 1, 0)], got


# ── ② 读侧 A：`check_pending.check_llm_calls` ────────────────────────────────
def _run_check_pending(db, capsys) -> str:
    cp = _load(_ROOT / "scripts" / "check_pending.py", "cp_ec")
    cp.check_llm_calls(db=str(db))
    return capsys.readouterr().out


# ⚠⚠ 2026-10-30 实伤：这两例原来写死 `"2026-10-20 17:20:30"`，而消费者
#   `check_pending.check_llm_calls` 的口径是 `WHERE ts >= date('now','-7 day')`
#   （`scripts/check_pending.py:169`）⇒ 到 2026-10-27 之后夹具就**掉到窗外**，
#   查询返回 0 行 ⇒ 该函数在 `:172` 早退、**一行都不打印** ⇒ 两条断言恒假。
#   实测 2026-10-30：`2 failed, 4 passed`，失败信息是 `assert '空响应 1' in ''`
#   —— 它读起来像「判据坏了」，实际是**这条回归锁自己过期了**。
#   ⇒ 夹具时刻必须**相对现在**取：锁的寿命不该由墙钟决定。
def _now_ts() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def test_check_pending_ignores_tool_calls(db, capsys):
    _insert(db, _now_ts(), fr="tool_calls", empty=1, content_chars=0,
            account="portfolio_2")
    out = _run_check_pending(db, capsys)
    assert "空响应 0" in out, out
    assert "空响应 1" not in out, out


def test_check_pending_still_counts_length(db, capsys):
    _insert(db, _now_ts(), fr="length", empty=1, content_chars=0)
    out = _run_check_pending(db, capsys)
    assert "空响应 1" in out, out


# ── ③ 读侧 B：`post_deploy_verify._c_ann_reasoning_starved` ──────────────────
def _run_post_deploy(pv, db, monkeypatch):
    """⚠ 不重打 SQL：把**真** `_q` 换成「对临时库执行同一串 SQL」。"""
    def fake_q(sql, args=()):
        try:
            c = sqlite3.connect(str(db))
            try:
                return c.execute(sql, args).fetchall()
            finally:
                c.close()
        except Exception:
            return None

    monkeypatch.setattr(pv, "_q", fake_q)
    monkeypatch.setattr(pv, "TARGET_DATE", "2026-10-20")
    return pv._c_ann_reasoning_starved()


def test_post_deploy_ignores_tool_calls(db, monkeypatch):
    pv = _load(_ROOT / "scripts" / "post_deploy_verify.py", "pdv_ec")
    _insert(db, "2026-10-20 17:20:30", fr="tool_calls", empty=1, content_chars=0)
    st, detail = _run_post_deploy(pv, db, monkeypatch)
    assert st == "ok", (st, detail)


def test_post_deploy_still_counts_length(db, monkeypatch):
    pv = _load(_ROOT / "scripts" / "post_deploy_verify.py", "pdv_ec2")
    _insert(db, "2026-10-20 17:20:30", fr="length", empty=1, content_chars=0)
    st, detail = _run_post_deploy(pv, db, monkeypatch)
    assert st == "bad", (st, detail)


# ── ④ 读侧 C：`degenerate_llm_response_report.main()` 端到端 ─────────────────
def test_degenerate_report_excludes_tool_calls(db, capsys, monkeypatch):
    dg = _load(_ROOT / "scripts" / "degenerate_llm_response_report.py", "dg_ec")
    _insert(db, "2026-10-20 17:20:30", fr="tool_calls", empty=1, content_chars=0)
    _insert(db, "2026-10-20 17:20:31", fr="length", empty=1, content_chars=0)
    monkeypatch.setattr(sys, "argv", ["x", "--db", str(db)])
    dg.main()
    out = capsys.readouterr().out
    assert "已**排除** `finish_reason='tool_calls'` 的 1 条" in out, out
    assert "`empty_content` 标记为真的 = **1**" in out, out
