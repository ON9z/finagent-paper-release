# -*- coding: utf-8 -*-
"""跨策略纸面账户的资金分配（shadow only，绝不下单）。

只对 ``strategy_paper_*`` 账户；资格 = 至少 ``min_days`` 个快照、NAV/日收益可读。
权重先 inverse-vol，再按 20 日收益做有上限的 tilt；单策略/总敞口有上限。
无合格策略 ⇒ ``no_eligible`` 并逐条写原因，⛔ 不伪造分配。
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

__all__ = ["build_allocation"]

PREFIX = "strategy_paper_"


def _ro(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _persist(report: dict, out_dir, as_of: str) -> None:
    root = Path(out_dir) if out_dir else None
    if root is None:
        return
    root.mkdir(parents=True, exist_ok=True)
    (root / f"{as_of}.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    panel = root.parent / "panel"
    panel.mkdir(parents=True, exist_ok=True)
    (panel / "strategy_allocation.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")


def _library_accounts(root: Path) -> dict[str, dict]:
    """``account -> {name, version, entry}`` using the library's own slug rule."""
    from src.research import strategy_library as lib
    from src.research.strategy_paper import account_for
    out: dict[str, dict] = {}
    path = root / "library" / "strategies.jsonl"
    names = set()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                names.add(str(json.loads(line)["name"]))
    except (OSError, ValueError, KeyError):
        return out
    for name in sorted(names):
        try:
            entry = lib.latest(name, root=root)
            if entry is None:
                continue
            account = account_for(name, int(entry["version"]))
        except Exception:
            continue
        if account in out:
            out[account] = {"ambiguous": True}
        else:
            out[account] = {"name": name, "version": int(entry["version"]),
                            "entry": entry}
    return out


def _verdict_evidence(entry: dict, ledger_db: Path) -> dict:
    """Exact 5-tuple row -> verdict/metrics/gates; never guess on missing."""
    conn = None
    try:
        conn = sqlite3.connect(f"file:{ledger_db}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT experiment_id, verdict, metrics_json, gate_margins_json"
            " FROM research_experiments WHERE protocol_id=? AND spec_hash=?"
            " AND data_start=? AND data_end=? AND git_sha=?"
            " ORDER BY created_at DESC",
            (entry.get("protocol_id"), entry.get("spec_hash"),
             entry.get("data_start"), entry.get("data_end"),
             entry.get("git_sha"))).fetchall()
    except sqlite3.Error:
        return {"ok": False, "reason": "ledger_unreadable"}
    finally:
        try:
            conn.close()
        except Exception:
            pass
    if not rows:
        return {"ok": False, "reason": "no_ledger_match"}
    if len(rows) > 1 and len({r["verdict"] for r in rows}) > 1:
        return {"ok": False, "reason": "ambiguous_condition",
                "verdicts": sorted({r["verdict"] for r in rows})}
    row = rows[0]
    try:
        metrics = json.loads(row["metrics_json"] or "{}")
        margins = json.loads(row["gate_margins_json"] or "{}")
    except ValueError:
        return {"ok": False, "reason": "metrics_unreadable",
                "verdict": row["verdict"]}
    failed = [k for k, v in margins.items()
              if isinstance(v, dict) and v.get("passed") is not True]
    return {"ok": True, "experiment_id": row["experiment_id"],
            "verdict": row["verdict"],
            "weak": row["verdict"] == "WEAK_PASS",
            "metrics_complete": isinstance(metrics, dict)
            and metrics.get("dsr") is not None and metrics.get("pbo") is not None,
            "dsr": metrics.get("dsr"), "pbo": metrics.get("pbo"),
            "dsr_n_trials": metrics.get("dsr_n_trials"),
            "failed_gates": failed}


def _account_stats(conn: sqlite3.Connection, name: str,
                   pid: int, min_days: int) -> dict:
    rows = conn.execute(
        "SELECT date, total_value, daily_return FROM sim_daily_snapshots"
        " WHERE portfolio_id=? ORDER BY date", (pid,)).fetchall()
    n = len(rows)
    if n < min_days:
        return {"name": name, "eligible": False,
                "reason": f"insufficient_history:{n}<{min_days}"}
    vals = [float(r["total_value"] or 0.0) for r in rows if r["total_value"]]
    if len(vals) < 2 or vals[-1] <= 0:
        return {"name": name, "eligible": False, "reason": "bad_nav"}
    rets = [float(r["daily_return"]) for r in rows
            if r["daily_return"] is not None]
    if len(rets) < 2:
        rets = [(vals[i] / vals[i - 1] - 1.0) for i in range(1, len(vals))]
    rets = [x for x in rets if math.isfinite(x)]
    if len(rets) < 2:
        return {"name": name, "eligible": False, "reason": "bad_returns"}
    vol = (sum((x - sum(rets) / len(rets)) ** 2 for x in rets)
           / (len(rets) - 1)) ** 0.5 * math.sqrt(252.0)
    peak = vals[0]
    max_dd = 0.0
    for v in vals:
        peak = max(peak, v)
        if peak > 0:
            max_dd = min(max_dd, v / peak - 1.0)
    window = vals[-21:] if len(vals) >= 21 else vals
    ret20 = window[-1] / window[0] - 1.0 if window[0] > 0 else None
    return {"name": name, "eligible": True, "n_snapshots": n,
            "latest_nav": vals[-1], "vol_annual": vol,
            "return_20d": ret20, "max_drawdown": max_dd}


def build_allocation(market_db: str, *, as_of: str,
                     min_days: int = 20, max_single: float = 0.40,
                     max_total: float = 1.0,
                     out_dir: str | Path | None = None,
                     research_root: str | Path | None = None,
                     ledger_db: str | Path | None = None,
                     require_verdict: bool = True,
                     allow_weak_pass: bool = False,
                     weak_cap: float = 0.20) -> dict:
    conn = _ro(market_db)
    try:
        accounts = conn.execute(
            "SELECT id, name FROM sim_portfolios ORDER BY name").fetchall()
        rows = []
        for a in accounts:
            name = str(a["name"])
            if not name.startswith(PREFIX):
                continue
            rows.append(_account_stats(conn, name, int(a["id"]), min_days))
    finally:
        conn.close()

    acct_map = {}
    ledger_path = None
    if require_verdict and rows:
        base = (Path(research_root) if research_root
                else Path(__file__).resolve().parents[2] / "logs" / "research")
        ledger_path = Path(ledger_db) if ledger_db else base / "ledger.db"
        acct_map = _library_accounts(base)
        from src.research import strategy_library as _lib
        for r in rows:
            if not r.get("eligible"):
                continue
            meta = acct_map.get(r["name"])
            if not meta or meta.get("ambiguous"):
                r.update({"eligible": False,
                          "reason": "ambiguous_account_mapping"
                          if meta else "no_library_entry"})
                continue
            try:
                st = _lib.status(meta["name"], meta["version"], root=base,
                                 db_path=ledger_path)
            except Exception as exc:  # noqa: BLE001
                r.update({"eligible": False,
                          "reason": f"library_status_error:{type(exc).__name__}"})
                continue
            if st.get("state") != "validated":
                r.update({"eligible": False,
                          "reason": f"library_{st.get('state')}"})
                continue
            ev = _verdict_evidence(meta["entry"], ledger_path)
            r["evidence"] = ev
            if not ev.get("ok"):
                r.update({"eligible": False, "reason": ev.get("reason")})
                continue
            r["ledger_verdict"] = ev.get("verdict")
            r["dsr"] = ev.get("dsr")
            r["pbo"] = ev.get("pbo")
            r["failed_gates"] = ev.get("failed_gates")
            if ev.get("verdict") == "WEAK_PASS":
                r["weak_pass"] = True
                if not allow_weak_pass:
                    r.update({"eligible": False, "reason": "weak_pass",
                              "promotion": "weak_pass_observe_only"})
                    continue
                r["promotion"] = "weak_pass_observe_only"
                r["effective_max_single"] = min(float(max_single),
                                                float(weak_cap))
            elif ev.get("verdict") == "PASS":
                if not ev.get("metrics_complete") or ev.get("failed_gates"):
                    r.update({"eligible": False, "reason": "missing_metrics"})
                    continue
                r["weak_pass"] = False
                r["promotion"] = "pass"
                r["effective_max_single"] = float(max_single)
            else:
                r.update({"eligible": False, "reason": "unknown_verdict"})
                continue

    eligible = [r for r in rows if r.get("eligible")]
    rejected = [r for r in rows if not r.get("eligible")]
    report = {"as_of": as_of, "status": "no_eligible", "method": "shadow",
              "eligible": eligible, "rejected": rejected, "weights": {},
              "constraints": {"min_days": min_days, "max_single": max_single,
                              "max_total": max_total},
              "note": "shadow only; no orders, no capital moves"}
    if not eligible:
        if not rows:
            report["reason"] = "no_strategy_accounts"
            report["rejected"] = [{"name": "(none)",
                                   "reason": "no_strategy_accounts"}]
        else:
            report["reason"] = "no_eligible"
        _persist(report, out_dir, as_of)
        return report

    inv = {}
    for r in eligible:
        vol = float(r.get("vol_annual") or 0.0)
        inv[r["name"]] = (1.0 / vol) if vol > 0 else 1.0
    total_inv = sum(inv.values())
    weights = {name: w / total_inv for name, w in inv.items()}

    # 20d return tilt: rank among eligible, bounded to +/-20%.
    order = sorted(eligible, key=lambda r: (r.get("return_20d") is not None,
                                            r.get("return_20d") or 0.0))
    rank = {r["name"]: (i / max(len(order) - 1, 1)) for i, r in enumerate(order)}
    for name in weights:
        weights[name] *= 0.8 + 0.4 * rank.get(name, 0.5)
    total = sum(weights.values())
    weights = {k: v / total * min(max_total, 1.0) for k, v in weights.items()}
    caps = {r["name"]: float(r.get("effective_max_single", max_single))
            for r in eligible}
    for _ in range(20):
        capped = {k: min(v, caps.get(k, float(max_single)))
                  for k, v in weights.items()}
        total = sum(capped.values())
        if total <= 0:
            weights = {}
            break
        new = {k: v / total * min(max_total, total) for k, v in capped.items()}
        weights = new
        if all(v <= caps.get(k, float(max_single)) + 1e-12
               for k, v in weights.items()):
            break
    weak_names = [r["name"] for r in eligible if r.get("weak_pass")]
    status = "weak_only" if (eligible and len(weak_names) == len(eligible)) else "ok"
    report.update({"status": status, "weights": weights,
                   "weak_pass": weak_names,
                   "promotion": ("weak_pass_observe_only" if weak_names else "pass")})
    _persist(report, out_dir, as_of)
    return report
