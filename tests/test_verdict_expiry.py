# -*- coding: utf-8 -*-
"""G-6 守卫：判决 12 个月有效期 —— 写入侧 + 扫描件。

用户 2026-10-18 批准逐字：「所有因子判决加 12 个月有效期，到期重判」。

## 为什么分两个方向喂
· 只测「会过期」⇒ 一条**永远报过期**的实现也能全绿；
· 只测「不会过期」⇒ 一条**永远不报**的实现也能全绿。
⇒ 本文件两头都钉：边界日（当天= DUE_SOON，⛔ 不是 EXPIRED）+ 明显未来的 = ACTIVE。

## ⚠ 生产零写
`record_expiry` 默认写 `docs/verdict-expiry.jsonl` ⇒ 所有用例都把路径指到 tmp。
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.agent import factor_registry as fr

# `scripts/` 不是包 ⇒ 按路径加载（⚠ 用模块自己的 `run/load/classify`，⛔ 不复制一份逻辑）
import importlib.util as _ilu
_p = Path(__file__).resolve().parent.parent / "scripts" / "verdict_expiry_scan.py"
_spec = _ilu.spec_from_file_location("verdict_expiry_scan", _p)
sc = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(sc)


# ── 日历月加法（⛔ 不用 365 天近似）────────────────────────────────────────
def test_expiry_is_calendar_months_not_365_days():
    assert fr._expiry_of(date(2026, 10, 18)) == date(2027, 10, 18)
    # 闰年 2/29 —— 365 天近似会给 2029-02-28，日历月 + 夹逼也给 2029-02-28；
    # 关键是**它不抛异常、且落在 2 月末**（用 365 天会得 2029-03-01）
    assert fr._expiry_of(date(2028, 2, 29)) == date(2029, 2, 28)


def test_month_end_is_clamped_not_overflowed():
    """1/31 + 1 个月必须是 2/28（或闰年 2/29），⛔ 不是 3/3。"""
    assert fr._expiry_of(date(2026, 1, 31), months=1) == date(2026, 2, 28)
    assert fr._expiry_of(date(2028, 1, 31), months=1) == date(2028, 2, 29)


# ── 写入侧 ────────────────────────────────────────────────────────────────
def test_record_expiry_writes_one_line_and_is_idempotent_per_day(tmp_path):
    log = tmp_path / "exp.jsonl"
    r1 = fr.record_expiry("probe_g6", "PASS", "observing", "pytest", log_path=str(log))
    assert r1["ok"] is True and "expires_at" in r1
    r2 = fr.record_expiry("probe_g6", "PASS", "observing", "pytest", log_path=str(log))
    assert r2["ok"] is True and r2.get("skipped"), "同日同判决重复调用应当是 no-op"
    lines = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, f"重复调用堆出了 {len(lines)} 行"
    rec = json.loads(lines[0])
    assert rec["factor"] == "probe_g6" and rec["verdict"] == "PASS"
    assert rec["expires_at"] == fr._expiry_of(date.today()).isoformat()


def test_record_expiry_failure_is_reported_not_swallowed(tmp_path):
    """路径不可写 ⇒ `ok=False` + 理由（⛔ 静默成功）。"""
    bad = tmp_path / "as_dir"
    bad.mkdir()
    r = fr.record_expiry("probe_g6_bad", "FAIL", "dead", "pytest", log_path=str(bad))
    assert r["ok"] is False and r["reason"], r


def test_record_verdict_records_expiry_for_all_three_verdicts(tmp_path, monkeypatch):
    """**所有**判决都带有效期（裁决原文「所有因子判决」）—— 含 FAIL。"""
    monkeypatch.setattr(fr, "DB", str(tmp_path / "reg.db"))
    fr._init_db().close()
    log = tmp_path / "exp.jsonl"
    monkeypatch.setattr(fr, "EXPIRY_LOG", str(log))
    # G-7 的观察层桥不在这里测 ⇒ 关掉它，避免写生产 config
    from src.agent import factor_pnl_tracker as fpt
    monkeypatch.setattr(fpt, "CONFIG", str(tmp_path / "obs.json"))
    (tmp_path / "obs.json").write_text(json.dumps({"horizon": 5, "factors": []}),
                                       encoding="utf-8")
    got = {}
    for vd in (fr.VERDICT_PASS, fr.VERDICT_NARROW, fr.VERDICT_FAIL):
        r = fr.record_verdict(f"probe_g6_{vd}", vd, "pytest", "probe")
        assert r["expiry"]["ok"] is True, r["expiry"]
        got[vd] = r["expiry"]["expires_at"]
    on_disk = [json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert {x["verdict"] for x in on_disk} == {fr.VERDICT_PASS, fr.VERDICT_NARROW, fr.VERDICT_FAIL}
    assert len(on_disk) == 3 and len(set(got.values())) == 1


# ── 扫描件：分类边界 ──────────────────────────────────────────────────────
def test_scan_classify_boundaries():
    asof = date(2026, 10, 18)
    assert sc.classify(asof, asof - timedelta(days=1)) == "EXPIRED"
    assert sc.classify(asof, asof) == "DUE_SOON"              # ⚠ 当天到期 ⛔ 不是 EXPIRED
    assert sc.classify(asof, asof + timedelta(days=90)) == "DUE_SOON"
    assert sc.classify(asof, asof + timedelta(days=91)) == "ACTIVE"


def test_scan_separates_no_record_from_expired(tmp_path, monkeypatch, capsys):
    """`NO_RECORD`（老判决，机制生效前落的）⛔ 不许混进 EXPIRED 那个数。"""
    log = tmp_path / "exp.jsonl"
    log.write_text(json.dumps({
        "factor": "old_one", "verdict": "FAIL", "state": "dead", "who": "t",
        "judged_on": "2025-01-01", "expires_at": "2026-10-17", "months": 12,
    }, ensure_ascii=False) + "\n", encoding="utf-8")
    monkeypatch.setattr(fr, "states", lambda: {"old_one": {}, "never_judged": {}})
    rc = sc.run(date(2026, 10, 18), log, strict=True)
    out = capsys.readouterr().out
    assert "EXPIRED 1" in out, out
    assert "NO_RECORD 1" in out, out
    assert rc == 1, "strict 下有 EXPIRED 必须 rc=1"


def test_scan_missing_log_is_empty_not_crash(tmp_path):
    latest, bad = sc.load(tmp_path / "nope.jsonl")
    assert latest == {} and bad == 0
