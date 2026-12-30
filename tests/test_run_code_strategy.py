# -*- coding: utf-8 -*-
"""``scripts/run_code_strategy.py`` 的端到端判据（R4）。

- 临时市场库 + 小面板 ⇒ 跑通 CLI，verdict 与 rc 逐条对应，台账真的落一行；
- **实现身份**：协议登记的 ``implemented_by.hash`` = ``canonical_hash(code_to_spec(...))``；
  换一份代码 ⇒ rc 2 且**不写台账**；
- ``--dry-run`` ⇒ rc 0、打印 ``dry_run: true``、``research_experiments`` 零行；
- 静态拒绝 / 新颖性拒绝 ⇒ rc 2（**不是 FAIL**），同样不写台账；
- 窗口太短 ⇒ ``INVALID`` ⇒ rc 3，且 ``metrics.n_trials`` 是运行前的族计数（不烧 trial）。

⚠ 封存锁：800 个交易日的 80% 分位 ≈ 第 641 个交易日。除 INVALID 用例外，``end`` 取
第 561 个 ⇒ ``end <= lock`` ⇒ 训练段不需要租约。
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

from src.research import code_spec
from src.research import protocol as protocol_mod
from src.research.spec import canonical_hash

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_code_strategy.py"
_spec = importlib.util.spec_from_file_location("run_code_strategy", _SCRIPT)
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)

_DATES = pd.bdate_range("2019-01-02", periods=800)
_SYMS = [f"{i:06d}" for i in range(1, 31)]

_CODE = 'def score(df):\n    return df["close"] / df["open"] - 1.0\n'
_CODE_OTHER = ('def score(df):\n'
               '    return df.groupby("code")["close"].pct_change(5)\n')


def _code_path(tmp: Path, name: str, code: str = _CODE) -> Path:
    p = tmp / name
    p.write_text(code, encoding="utf-8")
    return p


def _mk_market_db(path: Path) -> Path:
    """800 天 × 30 只；**完整的**市场库形状（缺失的家族用空表建模）。

    ⚠ 新颖性面板请求 61 因子的 inputs 并集 ⇒ 每个家族的源表都必须存在（panel 的
    ``_merge_*`` 不吞 ``no such table``）。空表 = 「源存在但本窗口没有事件」，
    对应的因子会如实落进 ``factors_skipped``（有效行不足），⛔ 不是「不算」。
    ``stock_daily_qfq`` 填满量价/估值列，让 17 个左右的因子真的可判。
    """
    rng = np.random.RandomState(5)
    ret = 0.0002 + rng.randn(len(_DATES), len(_SYMS)) * 0.01
    chg = rng.randn(len(_DATES), len(_SYMS)) * 1.5
    close = 100.0 * np.cumprod(1.0 + ret, axis=0)
    open_ = close * (1.0 + rng.randn(len(_DATES), len(_SYMS)) * 0.004)
    high = np.maximum(close, open_) * (1.0 + np.abs(rng.randn(len(_DATES), len(_SYMS))) * 0.004)
    low = np.minimum(close, open_) * (1.0 - np.abs(rng.randn(len(_DATES), len(_SYMS))) * 0.004)
    volume = (1e6 * (1.0 + rng.rand(len(_DATES), len(_SYMS)))).astype(float)
    turnover = rng.rand(len(_DATES), len(_SYMS))
    pe = 10.0 + 20.0 * rng.rand(len(_DATES), len(_SYMS))
    pb = 1.0 + 3.0 * rng.rand(len(_DATES), len(_SYMS))
    total_mv = 1e9 * (1.0 + rng.rand(len(_DATES), len(_SYMS)))
    con = sqlite3.connect(path)
    try:
        con.execute(
            "CREATE TABLE stock_daily_qfq (code TEXT, date TEXT, close REAL,"
            " open REAL, high REAL, low REAL, pre_close REAL, change_pct REAL,"
            " volume REAL, amount REAL, turnover REAL, pe_ttm REAL, pb REAL,"
            " total_mv REAL, circ_mv REAL)")
        con.execute(
            "CREATE TABLE stocks (code TEXT, name TEXT, industry_sw_l1 TEXT,"
            " list_date TEXT, delist_date TEXT)")
        # 其余家族：表在、窗口内无事件（空表）
        con.execute("CREATE TABLE stock_daily (code TEXT, date TEXT, close REAL)")
        con.execute(
            "CREATE TABLE valuation_baostock_hist (symbol TEXT, date TEXT,"
            " ps_ttm REAL, pcf_ncf REAL, pb REAL)")
        con.execute(
            "CREATE TABLE dragon_tiger_seat (date TEXT, code TEXT,"
            " net REAL, seat_type TEXT)")
        con.execute(
            "CREATE TABLE block_trades (date TEXT, code TEXT, deal_price REAL,"
            " premium_ratio REAL, deal_amt REAL, buyer_name TEXT, seller_name TEXT)")
        con.execute(
            "CREATE TABLE money_flow_daily (symbol TEXT, date TEXT,"
            " main_net REAL, super_large REAL, large REAL)")
        con.execute(
            "CREATE TABLE holder_number (code TEXT, ann_date TEXT,"
            " end_date TEXT, holder_num INTEGER)")
        con.execute(
            "CREATE TABLE analyst_rating (code TEXT, report_date TEXT,"
            " rating_score REAL, max_price REAL, rating_change TEXT)")
        con.execute(
            "CREATE TABLE fundamental_indicators (code TEXT, report_date TEXT,"
            " pub_date TEXT, roe_avg REAL, roa REAL, net_margin REAL,"
            " operating_margin REAL, revenue_growth REAL, profit_growth REAL,"
            " equity_growth REAL, asset_growth REAL, debt_to_asset REAL,"
            " current_ratio REAL, quick_ratio REAL, eps_diluted REAL,"
            " bvps REAL, ocfps REAL)")
        con.execute(
            "CREATE TABLE ths_income_statements (ticker TEXT,"
            " period_end_ms INTEGER, operating_profit REAL)")
        con.execute(
            "CREATE TABLE ths_balance_sheets (ticker TEXT, period_end_ms INTEGER,"
            " holder_equity_total REAL, total_debt REAL, cash REAL)")
        qfq = []
        for i, d in enumerate(_DATES):
            ds = d.strftime("%Y-%m-%d")
            for j, s in enumerate(_SYMS):
                prev = float(close[i - 1, j]) if i else float(close[i, j])
                qfq.append((s, ds, float(close[i, j]), float(open_[i, j]),
                            float(high[i, j]), float(low[i, j]), prev,
                            float(chg[i, j]), float(volume[i, j]), 1e8,
                            float(turnover[i, j]), float(pe[i, j]), float(pb[i, j]),
                            float(total_mv[i, j]), float(total_mv[i, j]) * 0.8))
        con.executemany(
            "INSERT INTO stock_daily_qfq VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", qfq)
        con.executemany(
            "INSERT INTO stocks VALUES (?,?,?,?,?)",
            [(s, "测试股", "银行", "2000-01-01", None) for s in _SYMS])
        con.commit()
    finally:
        con.close()
    return path


def _draft(spec_hash: str, *, family: str | None = None) -> dict:
    draft = {
        "hypothesis": "LLM 写的价格相对强弱在样本外仍保持正的截面排序预测力",
        "mechanism": ("同一交易日内相对开盘价的涨幅越高，说明当日买盘越主动；"
                      "这种主动性会延续到随后若干交易日（信息扩散不足）。"),
        "mechanism_signature": {"metric": "rank_ic_next_day", "op": ">=",
                                "threshold": 0.0, "where": "train"},
        "universe": "all",
        "benchmark": "000300",
        "label_horizon": 1,
        "folds": {"train_days": 200, "test_days": 100, "step_days": 100,
                  "min_test_folds": 3},
        "iteration_budget": 12,
        "stop_when": "族内 12 次试验用尽或连续 3 次低于 WEAK_PASS 即停止",
        "cost_model": {"commission": 0.00025, "stamp_sell": 0.0005,
                       "slippage": 0.002,
                       "source": "simulation.backtester defaults"},
        "implemented_by": {"kind": "code", "hash": spec_hash},
    }
    if family is not None:
        draft["family"] = family
    return draft


def _code_spec_hash(code: str, start: str, end: str, *, top_k: int = 5,
                    rebalance_days: int = 5, entry: str = "score") -> str:
    return canonical_hash(code_spec.code_to_spec(
        code, universe="all", start=start, end=end,
        top_k=top_k, rebalance_days=rebalance_days, entry=entry))


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "research"
    monkeypatch.setenv("FINAGENT_RESEARCH_DIR", str(root))
    market_db = _mk_market_db(tmp_path / "market.db")
    start = _DATES[0].strftime("%Y-%m-%d")
    end = _DATES[560].strftime("%Y-%m-%d")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(_CODE, start, end)), out_dir=root,
        db_path=market_db, today=date(2026, 12, 6))
    return {
        "root": root, "market_db": market_db, "start": start, "end": end,
        "protocol": proto, "tmp": tmp_path,
        "code_path": _code_path(tmp_path, "strategy.py"),
    }


def _argv(env, code_path: Path, extra: list[str] | None = None) -> list[str]:
    return ["--protocol", env["protocol"]["protocol_id"],
            "--code", str(code_path),
            "--start", env["start"], "--end", env["end"],
            "--top-k", "5", "--db", str(env["market_db"])] + list(extra or [])


def _holdout_denied(root: Path, protocol_id: str) -> int:
    db = root / "ledger.db"
    if not db.exists():
        return 0
    con = sqlite3.connect(str(db))
    try:
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "research_holdout_access" not in tables:
            return 0
        return con.execute(
            "SELECT COUNT(*) FROM research_holdout_access"
            " WHERE protocol_id=? AND event='denied'", (protocol_id,)).fetchone()[0]
    finally:
        con.close()


def _experiment_rows(root: Path) -> list[tuple]:
    db = root / "ledger.db"
    if not db.exists():
        return []
    con = sqlite3.connect(str(db))
    try:
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "research_experiments" not in tables:
            return []
        return con.execute(
            "SELECT verdict, spec_hash FROM research_experiments").fetchall()
    finally:
        con.close()


# ── 正常路径 ────────────────────────────────────────────────────────────────
def test_cli_verdict_matches_rc_and_records_ledger(env, capsys):
    out_path = env["tmp"] / "result.json"
    rc = cli.main(_argv(env, env["code_path"], ["--out", str(out_path)]))
    payload = json.loads(capsys.readouterr().out)
    verdict = payload["verdict"]
    assert verdict in cli.RC_BY_VERDICT
    assert rc == cli.RC_BY_VERDICT[verdict]
    assert rc in (0, 1, 3)
    # 同一套闸：pbo_variant 与 R2b 同口径
    assert payload["metrics"]["pbo_variant"] == "cpcv_single_series"
    assert payload["metrics"]["code_hash"] == code_spec.code_hash(_CODE)
    assert payload["metrics"]["implemented_by_kind"] == "code"
    assert payload["metrics"]["novelty"]["judged"] in (True, False)
    assert payload["metrics"]["n_trials"] >= 1
    # --out 与 stdout 是同一份
    assert json.loads(out_path.read_text(encoding="utf-8"))["verdict"] == verdict

    rows = _experiment_rows(env["root"])
    assert rows == [(verdict, payload["metrics"]["spec_hash"])]
    con = sqlite3.connect(str(env["root"] / "ledger.db"))
    try:
        fam = con.execute(
            "SELECT mechanism_family FROM research_experiments").fetchone()[0]
    finally:
        con.close()
    assert fam == env["protocol"]["family"]


def test_cli_dry_run_does_not_write_experiment(env, capsys):
    rc = cli.main(_argv(env, env["code_path"], ["--dry-run"]))
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["dry_run"] is True
    assert payload["code_hash"] == code_spec.code_hash(_CODE)
    assert payload["spec_hash"] == _code_spec_hash(_CODE, env["start"], env["end"])
    assert "novelty" in payload
    assert "verdict" not in payload
    assert _experiment_rows(env["root"]) == [], "dry-run 不得写实验台账"


# ── 实现身份 / 拒绝 / INVALID ───────────────────────────────────────────────
def test_cli_rejects_implementation_drift(env, capsys):
    other = _code_path(env["tmp"], "other.py", _CODE + "# different\n")
    rc = cli.main(_argv(env, other))
    captured = capsys.readouterr()
    assert rc == 2
    assert "implemented_by.hash" in captured.err
    assert "rebuilt hash" in captured.err
    assert _experiment_rows(env["root"]) == [], "拦在开跑之前 ⇒ 不写台账"


def test_cli_rejects_static_violation(env, capsys):
    bad = _code_path(env["tmp"], "bad.py", "import os\n" + _CODE)
    rc = cli.main(_argv(env, bad, ["--dry-run"]))
    captured = capsys.readouterr()
    assert rc == 2
    assert "code_rejected[static]" in captured.err
    assert "forbidden_import:os" in captured.err
    assert _experiment_rows(env["root"]) == []


def test_cli_rejects_novelty_clone(env, capsys):
    """恒等于 ``ret(days=5)`` 的代码 ⇒ 新颖性拒绝（rc 2，不是 FAIL）。"""
    code_path = env["tmp"] / "clone.py"
    code_path.write_text(_CODE_OTHER, encoding="utf-8")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(_CODE_OTHER, env["start"], env["end"])),
        out_dir=env["root"], db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"], "--code", str(code_path),
                   "--start", env["start"], "--end", env["end"],
                   "--top-k", "5", "--db", str(env["market_db"]), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "code_rejected[novelty]" in captured.err
    assert _experiment_rows(env["root"]) == []


def test_cli_short_window_is_invalid_rc3_and_does_not_burn_trial(env, capsys):
    end = _DATES[120].strftime("%Y-%m-%d")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(_CODE, env["start"], end)), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--code", str(env["code_path"]),
                   "--start", env["start"], "--end", end,
                   "--top-k", "5", "--db", str(env["market_db"])])
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "INVALID"
    assert rc == 3
    assert payload["metrics"]["n_trials"] == 0        # 运行前的族计数（不烧 trial）
    assert [r[0] for r in _experiment_rows(env["root"])] == ["INVALID"]


def test_cli_missing_start_is_rc2(env, capsys):
    rc = cli.main(["--protocol", env["protocol"]["protocol_id"],
                   "--code", str(env["code_path"]), "--db", str(env["market_db"])])
    captured = capsys.readouterr()
    assert rc == 2
    assert "--start" in captured.err
    assert _experiment_rows(env["root"]) == []


def test_cli_unknown_protocol_is_rc2(env, capsys):
    rc = cli.main(["--protocol", "b" * 12, "--code", str(env["code_path"]),
                   "--start", env["start"], "--db", str(env["market_db"])])
    assert rc == 2
    assert "ProtocolNotFound" in capsys.readouterr().err


# ── 新颖性面板：61 因子 inputs 并集（不是 base 列）────────────────────────────
def test_cli_novelty_panel_covers_many_factors(env, capsys):
    """新颖性必须请求 61 因子的 inputs 并集；judged 反映数据可用性而非列选择。"""
    rc = cli.main(_argv(env, env["code_path"], ["--dry-run"]))
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    novelty = payload["novelty"]
    checked, total = novelty["factors_checked"], novelty["factors_total"]
    assert total == 61
    assert novelty["judged_ratio"] == f"{checked}/{total}"
    # 修前只有 4/61（base 列）。这里要求**远多于** 4：量价/估值列都填了数据。
    assert checked >= 10, (
        f"新颖性只判了 {novelty['judged_ratio']} —— 面板仍被列选择截断？"
        f" skipped={list(novelty['factors_skipped'])[:5]}")
    # 新颖性面板的列必须严格多于判决面板（判决面板 = base + 代码引用）
    assert set(payload["columns"]) < set(payload["novelty_columns"])
    assert {"turnover", "volume", "pe_ttm", "pb"} <= set(payload["novelty_columns"])
    # 缺源/无数据的因子必须逐条列出，而不是从分母里消失
    assert novelty["factors_skipped"]
    assert novelty["judged_ratio"].endswith("/61")


def test_cli_rejects_clone_of_a_factor_outside_base_columns(env, capsys):
    """``turnover_avg`` 需要 ``turnover`` 列 —— 修前根本不加载它 ⇒ 克隆能过新颖性。"""
    code = ('def score(df):\n'
            '    return df.groupby("code")["turnover"].transform(\n'
            '        lambda s: s.rolling(5, min_periods=1).mean())\n')
    code_path = env["tmp"] / "turnover_clone.py"
    code_path.write_text(code, encoding="utf-8")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(code, env["start"], env["end"])),
        out_dir=env["root"], db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"], "--code", str(code_path),
                   "--start", env["start"], "--end", env["end"],
                   "--top-k", "5", "--db", str(env["market_db"]), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "code_rejected[novelty]" in captured.err
    assert "turnover_avg" in captured.err
    assert _experiment_rows(env["root"]) == []


def test_load_panel_sample_every_keeps_every_nth_date(env):
    """``panel.load_panel(sample_every=5)`` = R0b 的日期子集下推（SQL 层）。"""
    from src.research import panel as panel_mod

    def _cols(every: int) -> list[str]:
        df = panel_mod.load_panel(env["start"], env["end"], columns=["close"],
                                  universe="all", db_path=str(env["market_db"]),
                                  sample_every=every)
        assert df.attrs["sample_every"] == every
        return sorted(pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d").unique())

    full = _cols(1)
    sampled = _cols(5)
    assert sampled == full[::5]
    assert len(sampled) == len(full[::5]) < len(full)
    with pytest.raises(ValueError):
        panel_mod.load_panel(env["start"], env["end"], columns=["close"],
                             universe="all", db_path=str(env["market_db"]),
                             sample_every=0)


# ── 产物落盘：R3 审计复跑需要代码与 spec ─────────────────────────────────────
def test_cli_persists_code_and_spec_artifacts(env, capsys):
    rc = cli.main(_argv(env, env["code_path"]))
    payload = json.loads(capsys.readouterr().out)
    assert rc in (0, 1, 3)
    metrics = payload["metrics"]
    assert metrics["artifacts_written"] is True
    code_path = Path(metrics["code_path"])
    spec_path = Path(metrics["spec_path"])
    assert code_path.exists() and spec_path.exists()
    # 代码逐字回读（sha256 == 台账/指标里的 code_hash）
    text = code_path.read_text(encoding="utf-8")
    assert text == _CODE
    assert canonical_hash(json.loads(spec_path.read_text(encoding="utf-8"))) \
        == payload["metrics"]["spec_hash"]
    # 顶层 implemented_by 带 code_path（审计侧按它读）
    assert payload["implemented_by"]["kind"] == "code"
    assert payload["implemented_by"]["code_path"] == str(code_path)
    assert payload["implemented_by"]["hash"] == metrics["spec_hash"]


def test_cli_invalid_run_still_persists_artifacts(env, capsys):
    end = _DATES[120].strftime("%Y-%m-%d")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(_CODE, env["start"], end)), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--code", str(env["code_path"]),
                   "--start", env["start"], "--end", end,
                   "--top-k", "5", "--db", str(env["market_db"])])
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "INVALID" and rc == 3
    assert Path(payload["metrics"]["code_path"]).exists()
    assert Path(payload["metrics"]["spec_path"]).exists()


def test_cli_dry_run_writes_no_artifacts(env, capsys):
    rc = cli.main(_argv(env, env["code_path"], ["--dry-run"]))
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["artifacts_written"] is False
    assert payload["implemented_by"]["code_path"]
    assert not Path(payload["implemented_by"]["code_path"]).exists()
    assert _experiment_rows(env["root"]) == []


def test_cli_entry_is_part_of_the_registered_hash(env, capsys):
    """F3：同一份代码换 ``--entry`` 必须打回 rc 2（入口在 canonical_hash 里）。"""
    # ⚠ 同时定义 score 与 alpha：默认入口也能过**静态**检查 ⇒ 下面的 rc 2
    #   只可能来自「入口不在登记哈希里」，不是 missing_entry 把路堵了。
    code = ('def score(df):\n    return df["close"] * 0.0\n\n'
            'def alpha(df):\n    return df["close"] / df["open"] - 1.0\n')
    code_path = env["tmp"] / "alpha.py"
    code_path.write_text(code, encoding="utf-8")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(code, env["start"], env["end"], entry="alpha")),
        out_dir=env["root"], db_path=env["market_db"], today=date(2026, 12, 6))
    argv = ["--protocol", proto["protocol_id"], "--code", str(code_path),
            "--start", env["start"], "--end", env["end"],
            "--top-k", "5", "--db", str(env["market_db"])]
    rc = cli.main(argv + ["--entry", "alpha"])
    payload = json.loads(capsys.readouterr().out)
    assert rc in (0, 1, 3)
    assert payload["metrics"]["entry"] == "alpha"

    # 不传 --entry（默认 score）⇒ 重建的哈希不同 ⇒ rc 2，且不新增实验行
    rc2 = cli.main(argv)
    captured = capsys.readouterr()
    assert rc2 == 2
    assert "implemented_by.hash" in captured.err
    assert len(_experiment_rows(env["root"])) == 1


def test_cli_dry_run_beyond_lock_records_denied_and_no_experiment(env, capsys):
    """dry-run 仍走封存守卫：越锁 ⇒ rc 2 + denied 行；⛔ 不写 experiment 行。"""
    end = _DATES[700].strftime("%Y-%m-%d")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(_CODE, env["start"], end)), out_dir=env["root"],
        db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"],
                   "--code", str(env["code_path"]),
                   "--start", env["start"], "--end", end,
                   "--top-k", "5", "--db", str(env["market_db"]), "--dry-run"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "HoldoutDenied" in captured.err
    assert _experiment_rows(env["root"]) == []
    assert _holdout_denied(env["root"], proto["protocol_id"]) == 1


def test_cli_constant_score_is_unjudged_not_novel(env, capsys):
    """F8：常数 score ⇒ 新颖性未判（WARNING），⛔ 不是「通过了新颖性」。"""
    code = 'def score(df):\n    return pd.Series(np.ones(len(df)))\n'
    code_path = env["tmp"] / "const.py"
    code_path.write_text(code, encoding="utf-8")
    proto = protocol_mod.register(
        _draft(_code_spec_hash(code, env["start"], env["end"])),
        out_dir=env["root"], db_path=env["market_db"], today=date(2026, 12, 6))
    rc = cli.main(["--protocol", proto["protocol_id"], "--code", str(code_path),
                   "--start", env["start"], "--end", env["end"],
                   "--top-k", "5", "--db", str(env["market_db"]), "--dry-run"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert rc == 0
    assert payload["novelty"]["score_constant"] is True
    assert payload["novelty"]["judged"] is False
    assert payload["novelty"]["factors_checked"] == 0
    assert "常数" in captured.err and "不是「通过了新颖性」" in captured.err
    assert _experiment_rows(env["root"]) == []


def test_cli_artifact_write_failure_is_rc2(env, capsys, monkeypatch):
    def _boom(*_a, **_k):
        raise OSError("disk full (simulated)")

    monkeypatch.setattr(code_spec, "write_code_artifact", _boom)
    rc = cli.main(_argv(env, env["code_path"]))
    captured = capsys.readouterr()
    assert rc == 2
    assert "落盘失败" in captured.err
    assert _experiment_rows(env["root"]) == [], "落盘失败 ⇒ 不得留下实验行"
