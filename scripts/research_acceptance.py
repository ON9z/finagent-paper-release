# -*- coding: utf-8 -*-
"""研究翼 R9 — **端到端验收**（真实市场库；不注册计划任务、不调真实 LLM）。

    python -X utf8 scripts/research_acceptance.py [--keep] [--research-dir DIR] \
        [--db <EXCLUDED_DATA_ROOT>/database/market_data.db] [--json-out report.json]

覆盖 brief 的 B / C / D 三组（A / E 是 pytest 命令，见
``docs/research-acceptance-20261206.md``）：

B. 真实库 2022-01-01..2024-06-28、``universe="main"``：
   1. 构造动量 spec → ``protocol.register``（family="acceptance"）→
      ``run_strategy_backtest`` → 记录 verdict / rc / 台账行 / ``specs/<hash>.json``；
   2. 动量+估值（``pe_ttm``）第二个 spec → 同样跑一遍；
   3. ``run_research_audit`` → 记录 rc / findings / rerun_diff；
   4. 负控：spec 的 ``universe`` 与协议不一致 ⇒ CLI rc 2、台账无新行。
      （literal 负控撞 hash 闸；另有一条「漂移协议」负控，让 hash 闸放行后再撞
      universe 漂移闸 —— 两条都记。）

C. 封存演练（**临时 DB + 临时协议**，不碰真实库）：
   issue → consume → require_allowed 放行 → finish；二次签发 ⇒ already_consumed；
   consume 不 finish（崩溃）+ **新进程**签发 ⇒ outstanding，人工 expire 后可再发；
   无租约访问封存段 ⇒ HoldoutDenied，access 表有 denied。

D. 内存/锁演练：
   mem_guard 超限 ⇒ rc 75；持锁 + 第二实例 ⇒ rc 78；内存地板 ⇒ rc 79；
   环境不满足 ⇒ ResearchEnvError rc 80（含真实 Python 3.14 一条）。

设计约束
--------
- **研究根默认是临时目录**：不污染 ``logs/research`` 的未来夜间队列；
  ``--keep`` 保留，否则退出时删除。
- 真实回测 / 审计都经 ``src.utils.mem_guard --max-rss-mb 3000 --min-free-mb 0``。
- 所有 Python 子进程都带 ``-X utf8``，并继承 ``FINAGENT_RESEARCH_DIR`` /
  ``FINAGENT_MARKET_DB``。
- 判据只记录**真实读数**：INVALID / 非 0 rc 不是「脚本坏了」，照实写进报告。

⚠ brief 的 folds (250/125/125) 在 601 个交易日上只出 **2 折**，而默认
``min_test_folds=3`` ⇒ literal 配置的 verdict 是 INVALID。为了把判分主路径也跑通，
本脚本另跑一份 **extension** 协议（只把 ``min_test_folds`` 覆盖成 2，其余逐字不动），
两份都记 —— 不拿 extension 冒充 literal。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.research import holdout, ledger, protocol  # noqa: E402
from src.research.spec import canonical_hash as spec_canonical_hash  # noqa: E402

PY = sys.executable
REAL_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
REAL_PY314 = r"C:/Users/<USER>\AppData\Local\Python\pythoncore-3.14-64\python.exe"
WINDOW = ("2022-01-01", "2024-06-28")
MEMCAP_MB = 3000
DEFAULT_TIMEOUT_S = 2400


# ── 子进程 / 输出小工具 ──────────────────────────────────────────────────────
def _env(research_dir: Path, db: str) -> dict:
    env = dict(os.environ)
    env["FINAGENT_RESEARCH_DIR"] = str(research_dir)
    env["FINAGENT_MARKET_DB"] = db
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _tail(text: str | None, n: int = 4000) -> str:
    if not text:
        return ""
    text = text.strip()
    return text if len(text) <= n else "..." + text[-n:]


def _run(cmd: list[str], *, env: dict, timeout: int) -> dict:
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(_REPO_ROOT), env=env, timeout=timeout,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        return {"cmd": cmd, "rc": p.returncode, "stdout_tail": _tail(p.stdout),
                "stderr_tail": _tail(p.stderr), "elapsed_s": round(time.time() - t0, 1)}
    except subprocess.TimeoutExpired as e:
        return {"cmd": cmd, "rc": None, "timeout_s": timeout,
                "stdout_tail": _tail(e.stdout if isinstance(e.stdout, str) else ""),
                "stderr_tail": _tail(e.stderr if isinstance(e.stderr, str) else ""),
                "elapsed_s": round(time.time() - t0, 1)}


def _guarded(cmd: list[str]) -> list[str]:
    """把命令包进 mem_guard（形状与 guard.guarded_child_cmd 一致）。"""
    return [PY, "-X", "utf8", "-m", "src.utils.mem_guard",
            "--max-rss-mb", str(MEMCAP_MB), "--min-free-mb", "0", "--", *cmd]


def _py(script: str, *args: str) -> list[str]:
    return [PY, "-X", "utf8", script, *args]


# ── spec / 协议 ─────────────────────────────────────────────────────────────
def _spec(terms: list[dict], *, universe: str = "main") -> dict:
    return {
        "spec_version": 1,
        "universe": universe,
        "start": WINDOW[0],
        "end": WINDOW[1],
        "score": {"terms": terms},
        "portfolio": {
            "top_k": 50, "weighting": "equal", "rebalance_days": 5,
            "max_weight": 0.10, "industry_cap": 1.0,
        },
        "regime": None,
        "risk": {
            "stop_loss_pct": None, "trailing_pct": None,
            "time_stop_days": None, "cash_floor": 0.0,
        },
        "execution": {"signal_lag_days": 1, "fill": "next_open", "lot": 100},
        "benchmark": "000300",
    }


MOMENTUM_TERMS = [{"factor": "ret", "params": {"days": 20}, "weight": 1.0,
                   "transform": "z"}]
VALUE_TERMS = MOMENTUM_TERMS + [
    # 低估值（低 PE）正向 ⇒ 负权重；权重和必须非 0（+1 − 0.5 = 0.5）。
    {"factor": "pe_ttm", "params": {}, "weight": -0.5, "transform": "z"}]


def _draft(spec: dict, *, family: str, min_test_folds: int,
           impl_hash: str | None = None, universe: str | None = None,
           thresholds: dict | None = None) -> dict:
    draft = {
        "hypothesis": "20 日动量在 A 股主板上有正截面预测力（验收用）",
        "mechanism": ("短期动量来自信息扩散不足与趋势跟随资金的渐进建仓："
                      "过去 20 个交易日涨幅较高的股票，在接下来 5 个交易日内"
                      "仍跑赢低涨幅组（验收脚本的机制说明，≥40 字）。"),
        "mechanism_signature": {
            "metric": "rank_ic_next_day", "op": ">", "threshold": 0.0,
            "where": "train",
        },
        "universe": universe if universe is not None else spec["universe"],
        "benchmark": spec["benchmark"],
        "label_horizon": 5,
        "folds": {"train_days": 250, "test_days": 125, "step_days": 125,
                  "min_test_folds": min_test_folds},
        "iteration_budget": 3,
        "stop_when": ("同族试次用尽（iteration_budget）或连续 3 次审计出现 high "
                      "finding 时停止；不设完成条件。"),
        "cost_model": {
            "commission": 0.00025, "stamp_sell": 0.0005,
            "slippage": 0.0005, "source": "research_acceptance",
        },
        "implemented_by": {
            "kind": "spec",
            "hash": impl_hash if impl_hash is not None else spec_canonical_hash(spec),
        },
        "family": family,
    }
    if thresholds is not None:
        draft["thresholds"] = thresholds
    return draft


def _register(spec: dict, research_dir: Path, db: str, *,
              family: str, min_test_folds: int, impl_hash: str | None = None,
              universe: str | None = None,
              thresholds: dict | None = None) -> dict:
    draft = _draft(spec, family=family, min_test_folds=min_test_folds,
                   impl_hash=impl_hash, universe=universe, thresholds=thresholds)
    proto = protocol.register(draft, out_dir=research_dir, db_path=db)
    return proto


# ── 台账读取 ────────────────────────────────────────────────────────────────
def _ledger_rows(research_dir: Path) -> int:
    p = research_dir / "ledger.db"
    if not p.exists():
        return 0
    con = sqlite3.connect(str(p))
    try:
        try:
            return int(con.execute(
                "SELECT COUNT(*) FROM research_experiments").fetchone()[0])
        except sqlite3.OperationalError:
            return 0
    finally:
        con.close()


def _experiment_row(research_dir: Path, protocol_id: str,
                    spec_hash: str) -> dict | None:
    p = research_dir / "ledger.db"
    if not p.exists():
        return None
    con = sqlite3.connect(str(p))
    try:
        row = con.execute(
            "SELECT experiment_id, protocol_id, spec_hash, data_start, data_end,"
            " mechanism_family, verdict, duration_s, rss_peak_mb,"
            " metrics_json, gate_margins_json"
            " FROM research_experiments WHERE protocol_id=? AND spec_hash=?"
            " ORDER BY created_at DESC LIMIT 1",
            (protocol_id, spec_hash)).fetchone()
    except sqlite3.OperationalError:
        return None
    finally:
        con.close()
    if row is None:
        return None
    keys = ("experiment_id", "protocol_id", "spec_hash", "data_start", "data_end",
            "mechanism_family", "verdict", "duration_s", "rss_peak_mb",
            "metrics_json", "gate_margins_json")
    out = dict(zip(keys, row))
    out["metrics"] = json.loads(out.pop("metrics_json"))
    out["gate_margins"] = json.loads(out.pop("gate_margins_json"))
    return out


def _gate_summary(gates: dict) -> dict:
    return {
        name: {"value": g.get("value"), "threshold": g.get("threshold"),
               "margin": g.get("margin"), "passed": g.get("passed")}
        for name, g in sorted(gates.items())
        if isinstance(g, dict)
    }


def _write_spec_input(spec: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def _spec_roundtrip(research_dir: Path, spec_hash: str) -> dict:
    p = research_dir / "specs" / f"{spec_hash}.json"
    if not p.exists():
        return {"path": str(p), "exists": False}
    norm = json.loads(p.read_text(encoding="utf-8"))
    got = spec_canonical_hash(norm)
    return {"path": str(p), "exists": True, "hash_roundtrip": got,
            "hash_matches": got == spec_hash,
            "bytes": p.stat().st_size}


# ── B：一次「注册 + 回测（+ 可选审计）」────────────────────────────────────
def _run_backtest_case(name: str, spec: dict, *, research_dir: Path,
                       db: str, env: dict, family: str, min_test_folds: int,
                       impl_hash: str | None = None, universe: str | None = None,
                       thresholds: dict | None = None,
                       do_audit: bool = False, timeout: int) -> dict:
    spec_hash = spec_canonical_hash(spec)
    proto = _register(spec, research_dir, db, family=family,
                      min_test_folds=min_test_folds, impl_hash=impl_hash,
                      universe=universe, thresholds=thresholds)
    pid = proto["protocol_id"]
    spec_path = research_dir / "inputs" / f"{name}.json"
    _write_spec_input(spec, spec_path)

    before = _ledger_rows(research_dir)
    run = _run(_guarded(_py("scripts/run_strategy_backtest.py",
                            "--protocol", pid, "--spec", str(spec_path),
                            "--db", db)),
               env=env, timeout=timeout)
    after = _ledger_rows(research_dir)
    row = _experiment_row(research_dir, pid, spec_hash)

    out = {
        "case": name, "protocol_id": pid, "spec_hash": spec_hash,
        "folds": proto["folds"],
        "thresholds_min_test_folds": proto["thresholds"]["min_test_folds"],
        "holdout_lock_date": proto["holdout_lock_date"],
        "backtest": {"rc": run["rc"], "elapsed_s": run["elapsed_s"],
                     "stdout_tail": run["stdout_tail"],
                     "stderr_tail": run["stderr_tail"]},
        "ledger_rows_before": before, "ledger_rows_after": after,
        "ledger_row_written": bool(row and after == before + 1),
        "experiment": None,
        "spec_artifact": _spec_roundtrip(research_dir, spec_hash),
    }
    if row is not None:
        m = row["metrics"]
        out["experiment"] = {
            "experiment_id": row["experiment_id"],
            "verdict": row["verdict"],
            "metrics_excerpt": {
                k: m.get(k) for k in (
                    "verdict", "invalid_reason", "invalid_detail", "n_folds",
                    "test_days", "test_days_unique", "rank_ic", "icir",
                    "q5_q1_net_annual", "q5_q1_net_mean_daily", "ls_sharpe_net",
                    "pbo", "pbo_variant", "dsr", "degradation", "ci95_lower",
                    "capacity", "turnover_daily", "mechanism_value",
                    "mechanism_ok", "term_coverage", "n_trials",
                    "family_defaulted", "elapsed_s") if k in m
            },
            "gates": _gate_summary(row["gate_margins"]),
            "duration_s": row["duration_s"],
        }
    if do_audit and row is not None:
        out["audit"] = _run_audit(pid, row["experiment_id"], research_dir,
                                  db, env, timeout)
    return out


def _run_audit(protocol_id: str, experiment_id: str, research_dir: Path,
               db: str, env: dict, timeout: int) -> dict:
    audit_out = research_dir / "audit" / f"{experiment_id}.json"
    audit_out.parent.mkdir(parents=True, exist_ok=True)
    run = _run(_guarded(_py("scripts/run_research_audit.py",
                            "--protocol", protocol_id,
                            "--experiment", experiment_id,
                            "--db", db,
                            "--out", str(audit_out))),
               env=env, timeout=timeout)
    payload: dict | None = None
    if audit_out.exists():
        try:
            payload = json.loads(audit_out.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = None
    return {
        "rc": run["rc"], "elapsed_s": run["elapsed_s"],
        "stdout_tail": run["stdout_tail"], "stderr_tail": run["stderr_tail"],
        "ok": payload.get("ok") if payload else None,
        "n_findings": len(payload.get("findings") or []) if payload else None,
        "findings": (payload.get("findings") if payload else None),
        "unknowns": payload.get("unknowns") if payload else None,
        "rerun": (payload.get("rerun") if payload else None),
        "rerun_metrics_diff_count": (
            (payload.get("rerun") or {}).get("metrics_diff_count")
            if payload else None),
    }


# ── B4：负控 ────────────────────────────────────────────────────────────────
def _negative_controls(research_dir: Path, db: str, env: dict,
                       timeout: int) -> dict:
    base = _spec(MOMENTUM_TERMS)
    out: dict = {}

    # literal：同一协议 + universe 被改过的 spec（hash 闸先响）
    proto = _register(base, research_dir, db, family="acceptance",
                      min_test_folds=3)
    pid = proto["protocol_id"]
    drifted = _spec(MOMENTUM_TERMS, universe="all")
    p = research_dir / "inputs" / "negative-hash.json"
    _write_spec_input(drifted, p)
    before = _ledger_rows(research_dir)
    run = _run(_py("scripts/run_strategy_backtest.py",
                   "--protocol", pid, "--spec", str(p), "--db", db),
               env=env, timeout=timeout)
    after = _ledger_rows(research_dir)
    out["hash_mismatch"] = {
        "protocol_id": pid, "spec_universe": "all", "protocol_universe": "main",
        "rc": run["rc"], "stderr_tail": run["stderr_tail"],
        "ledger_rows_before": before, "ledger_rows_after": after,
        "ledger_unchanged": after == before,
        "expect_rc2": run["rc"] == 2,
    }

    # drift：协议 universe=main 但登记 hash 指向 universe=all 的 spec
    # ⇒ hash 闸放行，必须撞「预注册漂移」这条独立闸。
    drift_hash = spec_canonical_hash(drifted)
    proto2 = _register(base, research_dir, db, family="acceptance",
                       min_test_folds=3, impl_hash=drift_hash, universe="main")
    pid2 = proto2["protocol_id"]
    p2 = research_dir / "inputs" / "negative-drift.json"
    _write_spec_input(drifted, p2)
    before2 = _ledger_rows(research_dir)
    run2 = _run(_py("scripts/run_strategy_backtest.py",
                    "--protocol", pid2, "--spec", str(p2), "--db", db),
                env=env, timeout=timeout)
    after2 = _ledger_rows(research_dir)
    out["preregistration_drift"] = {
        "protocol_id": pid2, "spec_universe": "all", "protocol_universe": "main",
        "rc": run2["rc"], "stderr_tail": run2["stderr_tail"],
        "ledger_rows_before": before2, "ledger_rows_after": after2,
        "ledger_unchanged": after2 == before2,
        "expect_rc2": run2["rc"] == 2,
        "drift_message_seen": "预注册漂移" in (run2["stderr_tail"] or ""),
    }
    return out


# ── C：封存演练（临时 DB + 临时协议）───────────────────────────────────────
_DRILL_SPEC_HASH = {
    "a": hashlib.sha256(b"acceptance-drill-protocol-a").hexdigest(),
    "b": hashlib.sha256(b"acceptance-drill-protocol-b").hexdigest(),
    "c": hashlib.sha256(b"acceptance-drill-protocol-c").hexdigest(),
}


def _make_drill_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(str(path))
    try:
        con.execute("CREATE TABLE stock_daily_qfq (date TEXT, close REAL)")
        start = date(2020, 1, 1)
        rows = [((start + timedelta(days=i)).isoformat(), 1.0) for i in range(730)]
        con.executemany("INSERT INTO stock_daily_qfq(date, close) VALUES (?,?)", rows)
        con.commit()
    finally:
        con.close()


def _drill_issue_in_new_process(research_dir: Path, protocol_id: str,
                                spec_hash: str, run_id: str, timeout: int) -> dict:
    """隐藏模式：在**新进程**里对同一台账尝试 issue_lease（验证跨进程状态）。"""
    job = {
        "research_dir": str(research_dir),
        "protocol_id": protocol_id,
        "spec_hash": spec_hash,
        "run_id": run_id,
    }
    env = _env(research_dir, str(research_dir / "drill_market.db"))
    run = _run(_py("scripts/research_acceptance.py",
                   "--_drill-issue", json.dumps(job)),
               env=env, timeout=timeout)
    try:
        payload = json.loads(run["stdout_tail"].splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        payload = {"raw_stdout": run["stdout_tail"]}
    return {"rc": run["rc"], "payload": payload,
            "stderr_tail": run["stderr_tail"]}


def _holdout_drill(research_dir: Path, timeout: int) -> dict:
    drill_db = research_dir / "drill_market.db"
    _make_drill_db(drill_db)
    family = "acceptance-drill"

    proto_a = _register(_spec(MOMENTUM_TERMS), research_dir, str(drill_db),
                        family=family, min_test_folds=3,
                        impl_hash=_DRILL_SPEC_HASH["a"])
    pid_a = proto_a["protocol_id"]
    lock = date.fromisoformat(proto_a["holdout_lock_date"])
    sealed_end = lock + timedelta(days=1)

    ledger_path = research_dir / "drill_holdout.db"
    conn = sqlite3.connect(str(ledger_path))
    out: dict = {"lock_date": lock.isoformat(),
                 "sealed_end": sealed_end.isoformat(), "protocols": {}}
    try:
        # 1) issue → consume → require_allowed 放行 → finish
        lease = holdout.issue_lease(conn, pid_a, _DRILL_SPEC_HASH["a"],
                                    run_id="run-a", dir=str(research_dir))
        holdout.consume(conn, lease, run_id="run-a")
        allowed = holdout.require_allowed(
            conn, sealed_end, protocol_id=pid_a, lease_id=lease,
            run_id="run-a", dir=str(research_dir))
        holdout.finish(conn, lease, run_id="run-a",
                       result_hash=hashlib.sha256(b"drill-result").hexdigest())
        status = conn.execute(
            "SELECT status, result_hash FROM research_holdout_leases"
            " WHERE lease_id=?", (lease,)).fetchone()
        out["protocols"]["a"] = {
            "protocol_id": pid_a, "lease_id": lease,
            "allowed_returns_none": allowed is None,
            "final_status": status[0], "result_hash_set": bool(status[1]),
        }

        # 2) 同协议第二次 issue ⇒ already_consumed
        try:
            holdout.issue_lease(conn, pid_a, _DRILL_SPEC_HASH["a"],
                                run_id="run-a2", dir=str(research_dir))
            out["protocols"]["a"]["second_issue"] = {"denied": False}
        except holdout.LeaseDenied as e:
            out["protocols"]["a"]["second_issue"] = {
                "denied": True, "reason": e.reason,
                "expect_already_consumed": e.reason == "already_consumed"}

        # 3) 崩溃：consume 后不 finish；**新进程** issue ⇒ outstanding；
        #    人工 expire 后可再发
        proto_b = _register(_spec(MOMENTUM_TERMS), research_dir, str(drill_db),
                            family=family, min_test_folds=3,
                            impl_hash=_DRILL_SPEC_HASH["b"])
        pid_b = proto_b["protocol_id"]
        lease_b = holdout.issue_lease(conn, pid_b, _DRILL_SPEC_HASH["b"],
                                      run_id="run-b", dir=str(research_dir))
        holdout.consume(conn, lease_b, run_id="run-b")
        crashed = _drill_issue_in_new_process(
            research_dir, pid_b, _DRILL_SPEC_HASH["b"], "run-b2", timeout)
        holdout.expire(conn, lease_b, by="human:acceptance-drill")
        lease_b2 = holdout.issue_lease(conn, pid_b, _DRILL_SPEC_HASH["b"],
                                       run_id="run-b3", dir=str(research_dir))
        holdout.expire(conn, lease_b2, by="human:acceptance-drill")
        out["protocols"]["b"] = {
            "protocol_id": pid_b, "crashed_lease": lease_b,
            "new_process_issue": crashed,
            "reissue_after_expire": bool(lease_b2),
        }

        # 4) 无租约访问封存段 ⇒ HoldoutDenied + access 表有 denied
        proto_c = _register(_spec(MOMENTUM_TERMS), research_dir, str(drill_db),
                            family=family, min_test_folds=3,
                            impl_hash=_DRILL_SPEC_HASH["c"])
        pid_c = proto_c["protocol_id"]
        try:
            holdout.require_allowed(conn, sealed_end, protocol_id=pid_c,
                                    dir=str(research_dir))
            denied = None
        except holdout.HoldoutDenied as e:
            denied = e.reason
        access = conn.execute(
            "SELECT event, detail FROM research_holdout_access"
            " WHERE protocol_id=? ORDER BY id", (pid_c,)).fetchall()
        out["protocols"]["c"] = {
            "protocol_id": pid_c, "denied_reason": denied,
            "expect_missing_lease": denied == "missing_lease",
            "access_events": [r[0] for r in access],
            "denied_logged": any(r[0] == "denied" for r in access),
        }

        out["access_log"] = [
            {"event": r[0], "protocol_id": r[1]}
            for r in conn.execute(
                "SELECT event, protocol_id FROM research_holdout_access"
                " ORDER BY id").fetchall()]
    finally:
        conn.close()
    return out


# ── D：内存 / 锁 / 环境演练 ──────────────────────────────────────────────────
_D2_LOCK = r"""
import sys, tempfile
from src.research.guard import research_guard, ResearchGuardDenied
from src.utils.resource_lock import resource_lock, window_lock_path
d = tempfile.mkdtemp()
p = window_lock_path(d, "research", "drill")
with resource_lock(p, timeout_s=0) as got:
    if not got:
        print("SETUP_FAILED"); sys.exit(9)
    try:
        with research_guard("drill", wait_s=0, lock_dir=d, free_floor_mb=1):
            print("BODY_RAN"); sys.exit(0)
    except ResearchGuardDenied as e:
        print("DENIED rc=%d" % e.rc); sys.exit(e.rc)
"""

_D3_MEM = r"""
import sys, tempfile
from src.research.guard import research_guard, ResearchGuardDenied
d = tempfile.mkdtemp()
try:
    with research_guard("drill", wait_s=0, lock_dir=d, free_floor_mb=10**9):
        print("BODY_RAN"); sys.exit(0)
except ResearchGuardDenied as e:
    print("DENIED rc=%d" % e.rc); sys.exit(e.rc)
"""

_D4_PY = r"""
import sys
sys.version_info = (3, 14, 0, "final", 0)
from src.research.guard import assert_research_env, ResearchEnvError
try:
    assert_research_env()
    print("NO_ERROR"); sys.exit(0)
except ResearchEnvError as e:
    print("ENV_ERROR rc=%d %s" % (e.rc, e)); sys.exit(e.rc)
"""

_D4_PSUTIL = r"""
import sys
sys.modules["psutil"] = None
from src.research.guard import assert_research_env, ResearchEnvError
try:
    assert_research_env()
    print("NO_ERROR"); sys.exit(0)
except ResearchEnvError as e:
    print("ENV_ERROR rc=%d %s" % (e.rc, e)); sys.exit(e.rc)
"""

_D4_REAL314 = r"""
import sys
from src.research.guard import assert_research_env, ResearchEnvError
try:
    assert_research_env()
    print("NO_ERROR"); sys.exit(0)
except ResearchEnvError as e:
    print("ENV_ERROR rc=%d %s" % (e.rc, e)); sys.exit(e.rc)
"""


def _mem_lock_drills(env: dict, timeout: int) -> dict:
    out: dict = {}

    # D1 literal：brief 原文（300 MiB 分配 vs 500 MB 上限）
    cap = 500
    alloc = "300*1024*1024"
    literal = _run([PY, "-X", "utf8", "-m", "src.utils.mem_guard",
                    "--max-rss-mb", str(cap), "--",
                    PY, "-X", "utf8", "-c",
                    f"x=bytearray({alloc}); import time; time.sleep(2)"],
                   env=env, timeout=timeout)
    out["memcap_literal"] = {
        "cap_mb": cap, "allocation": "300 MiB",
        "rc": literal["rc"], "stderr_tail": literal["stderr_tail"],
        "expect_rc75": literal["rc"] == 75,
    }
    # D1 有效变体：分配超过 cap ⇒ 必须 75
    over = _run([PY, "-X", "utf8", "-m", "src.utils.mem_guard",
                 "--max-rss-mb", str(cap), "--",
                 PY, "-X", "utf8", "-c",
                 "x=bytearray(700*1024*1024); import time; time.sleep(2)"],
                env=env, timeout=timeout)
    out["memcap_over_cap"] = {
        "cap_mb": cap, "allocation": "700 MiB",
        "rc": over["rc"], "stderr_tail": over["stderr_tail"],
        "expect_rc75": over["rc"] == 75,
    }

    # D2：同进程持锁 + 第二实例 research_guard(wait_s=0) ⇒ 78
    d2 = _run([PY, "-X", "utf8", "-c", _D2_LOCK], env=env, timeout=timeout)
    out["lock_denied"] = {"rc": d2["rc"], "stdout_tail": d2["stdout_tail"],
                          "stderr_tail": d2["stderr_tail"],
                          "expect_rc78": d2["rc"] == 78}

    # D3：内存地板 10**9 MB ⇒ 79
    d3 = _run([PY, "-X", "utf8", "-c", _D3_MEM], env=env, timeout=timeout)
    out["memory_floor"] = {"rc": d3["rc"], "stdout_tail": d3["stdout_tail"],
                           "stderr_tail": d3["stderr_tail"],
                           "expect_rc79": d3["rc"] == 79}

    # D4：错误 Python / psutil 缺失 / 真实 3.14
    d4a = _run([PY, "-X", "utf8", "-c", _D4_PY], env=env, timeout=timeout)
    d4b = _run([PY, "-X", "utf8", "-c", _D4_PSUTIL], env=env, timeout=timeout)
    out["env_wrong_python"] = {"rc": d4a["rc"], "stdout_tail": d4a["stdout_tail"],
                               "expect_rc80": d4a["rc"] == 80}
    out["env_missing_psutil"] = {"rc": d4b["rc"], "stdout_tail": d4b["stdout_tail"],
                                 "expect_rc80": d4b["rc"] == 80}
    if Path(REAL_PY314).exists():
        d4c = _run([REAL_PY314, "-X", "utf8", "-c", _D4_REAL314],
                   env=env, timeout=timeout)
        out["env_real_python314"] = {
            "python": REAL_PY314, "rc": d4c["rc"],
            "stdout_tail": d4c["stdout_tail"],
            "expect_rc80": d4c["rc"] == 80,
        }
    else:
        out["env_real_python314"] = {"skipped": f"{REAL_PY314} 不存在"}
    return out


# ── 主流程 ──────────────────────────────────────────────────────────────────
def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--_drill-issue" in argv:
        return _drill_issue_cli(argv)

    ap = argparse.ArgumentParser(description="研究翼端到端验收（R9）")
    ap.add_argument("--research-dir", default=None,
                    help="研究根（默认新建临时目录）；⛔ 不要指向 logs/research")
    ap.add_argument("--db", default=REAL_DB, help="真实市场库")
    ap.add_argument("--keep", action="store_true", help="保留临时研究根")
    ap.add_argument("--json-out", default=None, help="把报告 JSON 另存到该路径")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S,
                    help="每个子进程的墙钟上限（秒）")
    args = ap.parse_args(argv)

    explicit_root = args.research_dir is not None
    research_dir = (Path(args.research_dir) if explicit_root
                    else Path(tempfile.mkdtemp(prefix="finagent-research-acceptance-")))
    research_dir.mkdir(parents=True, exist_ok=True)
    env = _env(research_dir, args.db)
    db = args.db
    t_start = time.time()

    report: dict = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "python": sys.version,
        "python_executable": sys.executable,
        "repo_root": str(_REPO_ROOT),
        "research_dir": str(research_dir),
        "market_db": db,
        "window": list(WINDOW),
        "universe": "main",
        "memguard_cap_mb": MEMCAP_MB,
        "A_tests": "见 docs/research-acceptance-20261206.md（pytest 命令）",
        "B": {}, "C": {}, "D": {},
    }

    # ── B ───────────────────────────────────────────────────────────────────
    spec1 = _spec(MOMENTUM_TERMS)
    spec2 = _spec(VALUE_TERMS)

    report["B"]["spec1_literal"] = _run_backtest_case(
        "spec1-momentum-literal", spec1, research_dir=research_dir, db=db,
        env=env, family="acceptance", min_test_folds=3, timeout=args.timeout)
    report["B"]["spec1_scored_extension"] = _run_backtest_case(
        "spec1-momentum-scored", spec1, research_dir=research_dir, db=db,
        env=env, family="acceptance", min_test_folds=2,
        thresholds={"min_test_folds": 2}, do_audit=True,
        timeout=args.timeout)
    report["B"]["spec2_literal"] = _run_backtest_case(
        "spec2-value-literal", spec2, research_dir=research_dir, db=db,
        env=env, family="acceptance", min_test_folds=3, timeout=args.timeout)
    report["B"]["spec2_scored_extension"] = _run_backtest_case(
        "spec2-value-scored", spec2, research_dir=research_dir, db=db,
        env=env, family="acceptance", min_test_folds=2,
        thresholds={"min_test_folds": 2}, do_audit=True,
        timeout=args.timeout)
    report["B"]["negative_controls"] = _negative_controls(
        research_dir, db, env, args.timeout)

    # ── C ───────────────────────────────────────────────────────────────────
    report["C"] = _holdout_drill(research_dir, args.timeout)

    # ── D ───────────────────────────────────────────────────────────────────
    report["D"] = _mem_lock_drills(env, args.timeout)

    report["elapsed_s"] = round(time.time() - t_start, 1)

    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.json_out:
        p = Path(args.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)

    if not explicit_root and not args.keep:
        shutil.rmtree(research_dir, ignore_errors=True)
    else:
        print(f"\n# research root kept: {research_dir}", file=sys.stderr)
    return 0


def _drill_issue_cli(argv: list[str]) -> int:
    """隐藏模式：新进程签发租约（C3 的跨进程证据）。"""
    i = argv.index("--_drill-issue")
    job = json.loads(argv[i + 1])
    research_dir = Path(job["research_dir"])
    conn = sqlite3.connect(str(research_dir / "drill_holdout.db"))
    try:
        try:
            lease = holdout.issue_lease(
                conn, job["protocol_id"], job["spec_hash"],
                run_id=job["run_id"], dir=str(research_dir))
            print(json.dumps({"ok": True, "lease_id": lease}, ensure_ascii=False))
            return 0
        except holdout.LeaseDenied as e:
            print(json.dumps({"ok": False, "reason": e.reason}, ensure_ascii=False))
            return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
