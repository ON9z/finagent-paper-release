# -*- coding: utf-8 -*-
"""``scripts/run_strategy_backtest.py`` 的端到端判据（R2b）。

- 临时市场库 + 小面板 ⇒ 跑通 CLI，stdout / ``--out`` 的 verdict 与 rc 逐条对应；
- 台账真的落了一行（``research_experiments``）；
- 协议登记的 ``implemented_by.hash`` 与 spec 的 ``canonical_hash`` 不一致 ⇒ rc 2，
  且**不写台账**（拦在打开研究库之前）。

⚠ 封存锁：800 天市场的 80% 分位 ≈ 第 641 个交易日；spec.end 取第 561 个
⇒ ``end <= lock`` ⇒ 训练段不需要租约（封存段只由 R3 的 ``run_research_audit --holdout`` 读）。
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.research import ledger as ledger_mod
from src.research import protocol as protocol_mod
from src.research.spec import canonical_hash, validate_spec

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_strategy_backtest.py"
_spec = importlib.util.spec_from_file_location("run_strategy_backtest", _SCRIPT)
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)

_DATES = pd.bdate_range("2019-01-02", periods=800)
_SYMS = [f"{i:06d}" for i in range(1, 31)]


def _spec_doc(start: str, end: str, *, days: int = 5) -> dict:
    return {
        "spec_version": 1,
        "universe": "all",
        "start": start,
        "end": end,
        "score": {"terms": [{"factor": "ret", "params": {"days": days},
                             "weight": 1.0, "transform": "z"}],
                  "winsor": [0.01, 0.99], "nan_policy": "drop"},
        "portfolio": {"top_k": 5, "weighting": "equal", "rebalance_days": 5,
                      "max_weight": 1.0, "industry_cap": 1.0},
        "regime": None,
        "risk": {"stop_loss_pct": None, "trailing_pct": None,
                 "time_stop_days": None, "cash_floor": 0.0},
        "execution": {"signal_lag_days": 1, "fill": "next_close", "lot": 100},
        "benchmark": "000300",
    }


def _draft(spec_hash: str, *, family: str | None = None) -> dict:
    draft = {
        "hypothesis": "短周期动量在样本外仍保持正的截面排序预测力",
        "mechanism": ("价格动量在信息缓慢扩散的市场里会延续：投资者对前期涨幅反应不足，"
                      "导致赢家在随后若干交易日继续跑赢输家。"),
        "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">=",
                                "threshold": 0.0, "where": "train"},
        "universe": "all",
        # ⚠ 必须与 spec 的 benchmark 一致（CLI 现在核对预注册漂移，不一致 ⇒ rc 2）
        "benchmark": "000300",
        "label_horizon": 1,
        "folds": {"train_days": 200, "test_days": 100, "step_days": 100,
                  "min_test_folds": 3},
        "iteration_budget": 12,
        "stop_when": "族内 12 次试验用尽或连续 3 次低于 WEAK_PASS 即停止",
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002,
                       "source": "simulation.backtester defaults"},
        "implemented_by": {"kind": "spec", "hash": spec_hash},
    }
    if family is not None:
        draft["family"] = family
    return draft


def _mk_market_db(path: Path) -> Path:
    rng = np.random.RandomState(5)
    ret = 0.0002 + rng.randn(len(_DATES), len(_SYMS)) * 0.01
    close = 100.0 * np.cumprod(1.0 + ret, axis=0)
    con = sqlite3.connect(path)
    try:
        con.execute(
            "CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, close REAL,"
            " open REAL, amount REAL)")
        con.execute(
            "CREATE TABLE stocks (code TEXT, name TEXT, industry_sw_l1 TEXT,"
            " list_date TEXT, delist_date TEXT)")
        qfq = []
        for i, d in enumerate(_DATES):
            ds = d.strftime("%Y-%m-%d")
            for j, s in enumerate(_SYMS):
                qfq.append((s, ds, float(close[i, j]), float(close[i, j]), 1e8))
        con.executemany("INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?)", qfq)
        con.executemany(
            "INSERT INTO stocks VALUES (?,?,?,?,?)",
            [(s, "测试股", "银行", "2000-01-01", None) for s in _SYMS])
        con.commit()
    finally:
        con.close()
    return path


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "research"
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    market_db = _mk_market_db(tmp_path / "market.db")
    start, end = _DATES[0].strftime("%Y-%m-%d"), _DATES[560].strftime("%Y-%m-%d")
    spec = _spec_doc(start, end)
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(spec)), out_dir=root, db_path=market_db,
        today=date(2026, 12, 6))
    return {
        "root": root, "market_db": market_db, "spec_path": spec_path,
        "spec": spec, "protocol": proto, "tmp": tmp_path,
    }


def _run(env, extra: list[str] | None = None) -> int:
    argv = ["--protocol", env["protocol"]["protocol_id"],
            "--spec", str(env["spec_path"]), "--db", str(env["market_db"])]
    return cli.main(argv + list(extra or []))


def test_cli_verdict_matches_rc(env, capsys):
    out_path = env["tmp"] / "result.json"
    rc = _run(env, ["--out", str(out_path)])
    payload = json.loads(capsys.readouterr().out)
    verdict = payload["verdict"]
    assert verdict in cli.RC_BY_VERDICT
    assert rc == cli.RC_BY_VERDICT[verdict]
    assert rc in (0, 1, 3)
    assert payload["gate_margins"]["pbo"]["threshold"] == pytest.approx(0.30)
    # --out 与 stdout 是同一份
    assert json.loads(out_path.read_text(encoding="utf-8"))["verdict"] == verdict

    con = sqlite3.connect(str(env["root"] / "ledger.db"))
    try:
        rows = con.execute(
            "SELECT verdict FROM research_experiments WHERE protocol_id=?",
            (env["protocol"]["protocol_id"],)).fetchall()
    finally:
        con.close()
    assert rows == [(verdict,)]

    # 策略库是台账的只读投影：一次真实运行后必须出现一版，状态由台账派生
    lib_path = env["root"] / "library" / "strategies.jsonl"
    assert lib_path.is_file()
    entries = [json.loads(line) for line in
               lib_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(entries) == 1
    assert entries[0]["spec_hash"] == canonical_hash(env["spec"])
    from src.research import strategy_library as lib
    st = lib.status(entries[0]["name"], entries[0]["version"], root=env["root"],
                    db_path=env["root"] / "ledger.db")
    assert st["state"] == ("validated" if verdict in ("PASS", "WEAK_PASS")
                           else "rejected")


def test_cli_rejects_spec_hash_mismatch(env, capsys, tmp_path, monkeypatch):
    # 协议登记的是「days=10」那份 spec 的哈希，但拿 days=5 的 spec 来跑
    other = _spec_doc(env["spec"]["start"], env["spec"]["end"], days=10)
    root2 = tmp_path / "research2"
    proto2 = protocol_mod.register(
        _draft(canonical_hash(other)), out_dir=root2,
        db_path=env["market_db"], today=date(2026, 12, 6))
    assert proto2["implemented_by"]["hash"] == canonical_hash(other)
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root2))
    rc = cli.main(["--protocol", proto2["protocol_id"],
                   "--spec", str(env["spec_path"]),
                   "--db", str(env["market_db"])])
    captured = capsys.readouterr()
    assert rc == 2
    assert "canonical_hash" in captured.err
    # 拦在打开研究库之前 ⇒ 不写台账（库可能根本没建）
    ledger_db = root2 / "ledger.db"
    if ledger_db.exists():
        con = sqlite3.connect(str(ledger_db))
        try:
            assert con.execute(
                "SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 0
        finally:
            con.close()


def test_cli_denies_holdout_beyond_lock(env, capsys, tmp_path):
    beyond = _spec_doc(_DATES[0].strftime("%Y-%m-%d"),
                       _DATES[700].strftime("%Y-%m-%d"))
    spec_path = tmp_path / "spec_beyond.json"
    spec_path.write_text(json.dumps(beyond, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(beyond)), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--spec", str(spec_path), "--db", str(env["market_db"])])
    assert rc == 2
    assert "HoldoutDenied" in capsys.readouterr().err
    con = sqlite3.connect(str(env["root"] / "ledger.db"))
    try:
        denied = con.execute(
            "SELECT COUNT(*) FROM research_holdout_access"
            " WHERE protocol_id=? AND event='denied'",
            (proto["protocol_id"],)).fetchone()[0]
    finally:
        con.close()
    assert denied == 1          # 拒绝事件必须落库（⛔ 不是静默 rc 2）


def test_cli_unknown_protocol_is_rc2(env, capsys):
    rc = cli.main(["--protocol", "b" * 12, "--spec", str(env["spec_path"]),
                   "--db", str(env["market_db"])])
    assert rc == 2
    assert "ProtocolNotFound" in capsys.readouterr().err


def test_protocol_family_defaults_to_protocol_id_and_is_frozen(env, tmp_path):
    # 省略 family ⇒ 登记时冻结成 protocol_id（一协议一族）
    assert env["protocol"]["family"] == env["protocol"]["protocol_id"]

    spec = _spec_doc(env["spec"]["start"], env["spec"]["end"], days=9)
    proto = protocol_mod.register(
        _draft(canonical_hash(spec), family="fam-x"), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    assert proto["family"] == "fam-x"
    reloaded = protocol_mod.load(proto["protocol_id"])
    assert reloaded["family"] == "fam-x"


def _register_and_run(env, tmp_path, capsys, *, days: int,
                      family: str | None, name: str) -> dict:
    spec = _spec_doc(env["spec"]["start"], env["spec"]["end"], days=days)
    spec_path = tmp_path / f"spec_{name}.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(spec), family=family), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--spec", str(spec_path), "--db", str(env["market_db"])])
    assert rc in (0, 1, 3)
    return json.loads(capsys.readouterr().out)


def test_family_trial_count_accumulates_and_isolates(env, capsys, tmp_path):
    """同 family 的 3 个不同 spec/协议 ⇒ 计数 3；第 4 次 n_trials=4；异族不互计。"""
    fam = "momentum-family"
    first_three = [
        _register_and_run(env, tmp_path, capsys, days=days, family=fam,
                          name=f"a{days}")
        for days in (3, 4, 5)
    ]
    assert [p["metrics"]["n_trials"] for p in first_three] == [1, 2, 3]
    assert all("family_trial_count" not in p["metrics"] for p in first_three)

    fourth = _register_and_run(env, tmp_path, capsys, days=6, family=fam,
                               name="a6")
    assert fourth["metrics"]["n_trials"] == 4

    other = _register_and_run(env, tmp_path, capsys, days=7,
                              family="other-family", name="b7")
    assert other["metrics"]["n_trials"] == 1

    con = sqlite3.connect(str(env["root"] / "ledger.db"))
    try:
        assert ledger_mod.family_trial_count(con, fam) == 4
        assert ledger_mod.family_trial_count(con, "other-family") == 1
        counts = dict(con.execute(
            "SELECT mechanism_family, COUNT(*) FROM research_experiments"
            " GROUP BY mechanism_family").fetchall())
    finally:
        con.close()
    assert counts.get(fam) == 4
    assert counts.get("other-family") == 1


def test_cli_rejects_prereg_drift(env, capsys, tmp_path):
    """spec.universe / benchmark 与协议同名字段不一致 ⇒ rc 2，且不写台账。"""
    spec = _spec_doc(env["spec"]["start"], env["spec"]["end"])
    spec_path = tmp_path / "spec_drift.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    spec_hash = canonical_hash(spec)

    for field, bad in (("universe", "main"), ("benchmark", "equal_weight_all")):
        draft = _draft(spec_hash)
        draft[field] = bad
        proto = protocol_mod.register(
            draft, out_dir=env["root"], db_path=env["market_db"],
            today=date(2026, 12, 6))
        rc = cli.main(["--protocol", proto["protocol_id"],
                       "--spec", str(spec_path), "--db", str(env["market_db"])])
        err = capsys.readouterr().err
        assert rc == 2
        assert "预注册漂移" in err
        assert field in err
        # 漂移拦在打开研究库之前 ⇒ 台账没有这一行（库甚至不该被建出来）
        ledger_db = env["root"] / "ledger.db"
        if ledger_db.exists():
            con = sqlite3.connect(str(ledger_db))
            try:
                assert con.execute(
                    "SELECT COUNT(*) FROM research_experiments WHERE protocol_id=?",
                    (proto["protocol_id"],)).fetchone()[0] == 0
            finally:
                con.close()


def test_ledger_failure_is_rc2_not_fail(env, capsys, monkeypatch):
    """rc 1 专留给 verdict==FAIL；台账/SQLite 异常 ⇒ rc 2（⛔ 不冒充 FAIL）。"""
    def boom(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(cli.ledger, "record", boom)
    rc = cli.main(["--protocol", env["protocol"]["protocol_id"],
                   "--spec", str(env["spec_path"]),
                   "--db", str(env["market_db"])])
    assert rc == 2
    assert "OperationalError" in capsys.readouterr().err


# ── 默认族自指（family 省略 ⇒ n_trials 不跨协议累计）──────────────────────
def test_default_family_warns_and_is_flagged(env, capsys):
    rc = _run(env)                       # env 协议无 family、iteration_budget=12
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert rc in (0, 1, 3)
    assert payload["metrics"]["family_defaulted"] is True
    assert "WARNING" in captured.err
    assert "family" in captured.err


def test_explicit_family_has_no_warning(env, capsys, tmp_path):
    spec = _spec_doc(env["spec"]["start"], env["spec"]["end"], days=11)
    spec_path = tmp_path / "spec_explicit.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(spec), family="explicit-family"), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--spec", str(spec_path), "--db", str(env["market_db"])])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert rc in (0, 1, 3)
    assert payload["metrics"]["family_defaulted"] is False
    assert "WARNING" not in captured.err


# ── INVALID 不烧 trial：metrics.n_trials 必须等于台账族计数 ────────────────
def test_invalid_run_does_not_burn_a_trial(env, capsys, tmp_path):
    fam = "invalid-family"
    first = _register_and_run(env, tmp_path, capsys, days=5, family=fam,
                              name="ok")
    assert first["metrics"]["n_trials"] == 1

    # 短窗口 ⇒ 0 个折 ⇒ INVALID
    short = _spec_doc(env["spec"]["start"],
                      _DATES[300].strftime("%Y-%m-%d"), days=5)
    short_path = tmp_path / "spec_short.json"
    short_path.write_text(json.dumps(short, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(short), family=fam), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--spec", str(short_path), "--db", str(env["market_db"])])
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "INVALID"
    assert rc == cli.RC_BY_VERDICT["INVALID"]
    assert payload["metrics"]["n_trials"] == 1      # prior：不烧 trial

    con = sqlite3.connect(str(env["root"] / "ledger.db"))
    try:
        assert ledger_mod.family_trial_count(con, fam) == 1
        verdicts = [r[0] for r in con.execute(
            "SELECT verdict FROM research_experiments"
            " WHERE mechanism_family=? ORDER BY verdict", (fam,))]
        invalid_metrics = con.execute(
            "SELECT metrics_json FROM research_experiments"
            " WHERE verdict='INVALID' AND protocol_id=?",
            (proto["protocol_id"],)).fetchone()[0]
    finally:
        con.close()
    assert sorted(verdicts) == sorted([first["verdict"], "INVALID"])
    # 审计口径：INVALID 行落盘的 n_trials 必须与台账族计数一致（不烧 trial）
    assert json.loads(invalid_metrics)["n_trials"] == 1


# ── 文件系统错误 ⇒ rc 2（⛔ 不冒充 FAIL）───────────────────────────────────
def test_spec_read_oserror_is_rc2(env, capsys, tmp_path):
    spec_dir = tmp_path / "spec_is_a_dir"
    spec_dir.mkdir()
    rc = cli.main(["--protocol", env["protocol"]["protocol_id"],
                   "--spec", str(spec_dir), "--db", str(env["market_db"])])
    assert rc == 2
    assert "ERROR" in capsys.readouterr().err


def test_out_path_oserror_is_rc2(env, capsys, tmp_path):
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    rc = cli.main(["--protocol", env["protocol"]["protocol_id"],
                   "--spec", str(env["spec_path"]), "--db", str(env["market_db"]),
                   "--out", str(blocker / "nested" / "result.json")])
    assert rc == 2
    assert "ERROR" in capsys.readouterr().err


def test_ledger_dir_oserror_is_rc2(env, capsys, monkeypatch, tmp_path):
    blocker = tmp_path / "ledger_parent_is_a_file"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(cli, "_research_ledger_path",
                        lambda: blocker / "ledger.db")
    rc = cli.main(["--protocol", env["protocol"]["protocol_id"],
                   "--spec", str(env["spec_path"]), "--db", str(env["market_db"])])
    assert rc == 2
    assert "ERROR" in capsys.readouterr().err


# ── 审计无人值守入口：specs/<hash>.json ────────────────────────────────────
def test_cli_persists_normalized_spec_for_audit(env, capsys):
    spec_hash = canonical_hash(env["spec"])
    path = env["root"] / "specs" / f"{spec_hash}.json"
    assert not path.exists()

    rc = _run(env)
    capsys.readouterr()
    assert rc in (0, 1, 3)
    assert path.exists()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded == validate_spec(env["spec"])
    assert canonical_hash(loaded) == spec_hash


def test_spec_is_persisted_even_when_verdict_is_invalid(env, capsys, tmp_path):
    short = _spec_doc(env["spec"]["start"],
                      _DATES[300].strftime("%Y-%m-%d"), days=5)
    short_path = tmp_path / "spec_short_persist.json"
    short_path.write_text(json.dumps(short, ensure_ascii=False), encoding="utf-8")
    proto = protocol_mod.register(
        _draft(canonical_hash(short)), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--spec", str(short_path), "--db", str(env["market_db"])])
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "INVALID"
    assert rc == cli.RC_BY_VERDICT["INVALID"]
    path = env["root"] / "specs" / f"{canonical_hash(short)}.json"
    assert path.exists()
    assert canonical_hash(json.loads(path.read_text(encoding="utf-8"))) == \
        canonical_hash(short)


def test_spec_persist_failure_is_rc2(env, capsys, monkeypatch):
    def boom(self, *args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "write_text", boom)
    rc = _run(env)
    assert rc == 2
    assert "PermissionError" in capsys.readouterr().err
    # 写失败拦在 evaluate/台账之前 ⇒ 不落实验行
    ledger_db = env["root"] / "ledger.db"
    if ledger_db.exists():
        con = sqlite3.connect(str(ledger_db))
        try:
            assert con.execute(
                "SELECT COUNT(*) FROM research_experiments").fetchone()[0] == 0
        finally:
            con.close()
