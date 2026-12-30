# -*- coding: utf-8 -*-
"""E1 仪器自检：零模型 / 符号翻转 / 截断面板 / 合成正控 / 已知坏样本 / 边界。

纪律：
- 合成正控 = oracle 信号（用前向收益构造 + 噪声），只证明「仪器能检出真信号」，
  ⛔ 不是策略、不进入任何 alpha 结论。
- 已知坏样本必须红；边界输入必须明确报错或 ok=False。
- 本件只读数据，不训练、不调 API、不改生产库。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

ROOT = r"C:/Users/<USER>\finagent"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + r"\scripts")

from _mc4_fwd_eval import CORE, DB, eval_score, prepare  # noqa: E402
from src.agent.factor_library import compute_factor  # noqa: E402
from src.research.panel import load_panel  # noqa: E402

CONTRACT_HASH = "2bea312d74e72e0503ab51608d1266fc151dd402a7af1b3a7a8b2affbad61f2b"


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _safe(x, default=0.0):
    return default if x is None else x


def _norm_panel(p: pd.DataFrame) -> pd.DataFrame:
    p = p.copy()
    if "code" not in p.columns and "symbol" in p.columns:
        p = p.rename(columns={"symbol": "code"})
    p["code"] = p["code"].astype(str).str.zfill(6)
    p["date"] = pd.to_datetime(p["date"]).dt.normalize()
    p = p.drop_duplicates(["code", "date"], keep="last")
    return p.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)


def build_oracle_score(prep, noise_sd: float, seed: int = 7) -> np.ndarray:
    """合成正控：score = 当日前向收益的横截面秩 + noise_sd * N(0,1)。

    ⚠ 用了前向收益 ⇒ 这是 oracle，只用于证明仪器能检出已知关系。
    """
    rng = np.random.default_rng(seed)
    scores = np.full(len(prep.work), np.nan, dtype=float)
    codes_all = prep.work["code"].to_numpy()
    for d in prep.dates:
        pos = prep.pos_by_date[d]
        codes = codes_all[pos]
        rec = prep.fwd[d]
        rets = np.array([rec[c]["ret"] if c in rec and rec[c]["ret"] is not None
                         else np.nan for c in codes], dtype=float)
        ok = np.isfinite(rets)
        if ok.sum() < 20:
            continue
        order = np.argsort(rets[ok], kind="mergesort")
        r = np.empty(int(ok.sum()), dtype=float)
        r[order] = np.arange(int(ok.sum()), dtype=float)
        ranks = np.full(len(codes), np.nan, dtype=float)
        ranks[ok] = r / max(1, int(ok.sum()) - 1) - 0.5
        scores[pos] = ranks + noise_sd * rng.standard_normal(len(codes))
    return scores


def quick_top_excess(prep, score: np.ndarray, dates, top_pct: float = 0.10,
                     top_n_min: int = 20) -> float:
    """轻量 top-decile 毛超额，用于标定合成信号的强度。"""
    ex = []
    for d in dates:
        base = prep.day_base[d]
        mask = base["mask"].to_numpy()
        if mask.sum() == 0 or prep.uni_mean[d] is None:
            continue
        s = np.asarray(score[prep.pos_by_date[d]], dtype=float)[mask]
        u = base.loc[mask].copy()
        u["_s"] = s
        u = u[np.isfinite(u["_s"])]
        if len(u) < 50:
            continue
        k = max(top_n_min, int(round(top_pct * len(u))))
        top = u.sort_values("_s", ascending=False).head(k)
        rec = prep.fwd[d]
        rets = [rec[c]["ret"] for c in top["code"]
                if c in rec and rec[c]["ret"] is not None]
        if len(rets) < top_n_min // 2:
            continue
        ex.append(float(np.mean(rets)) - prep.uni_mean[d])
    return float(np.mean(ex)) if ex else float("nan")


def check_zero_model(prep) -> dict:
    out = []
    ok = True
    for seed in (7, 8, 9):
        rng = np.random.default_rng(seed)
        score = rng.standard_normal(len(prep.work))
        res = eval_score(prep, score, n_trials=1)
        if not res.get("ok"):
            ok = False
            out.append({"seed": seed, "ok": False, "reason": res.get("reason")})
            continue
        gross_t = float(_safe(res.get("t_excess")))
        net = float(_safe(res.get("mean_excess_net")))
        net_t = float(_safe(res.get("t_net")))
        this_ok = (abs(gross_t) < 2.5) and (net < 0.0) and (net_t < 0.0)
        ok = ok and this_ok
        out.append({"seed": seed, "ok": this_ok,
                    "mean_excess": res.get("mean_excess"),
                    "t_excess": res.get("t_excess"),
                    "mean_excess_net": net, "t_net": net_t})
    return {"name": "zero_model", "pass": ok,
            "detail": "随机分：毛 t∈[-2.5,2.5]，净超额<0，净 t<0", "runs": out}


def check_sign_flip(prep) -> dict:
    score = compute_factor(prep.work, "ret", {"days": 20}).to_numpy(dtype=float)
    rp = eval_score(prep, score, direction=1.0, n_trials=1)
    rn = eval_score(prep, score, direction=-1.0, n_trials=1)
    ic_p, ic_n = rp.get("mean_ic"), rn.get("mean_ic")
    ok = (ic_p is not None and ic_n is not None
          and abs(float(ic_p) + float(ic_n)) <= 2e-5)
    return {"name": "sign_flip", "pass": bool(ok),
            "detail": "ret(days=20) 正/负权重：mean_ic 应镜像",
            "ic_pos": ic_p, "ic_neg": ic_n,
            "sum": None if (ic_p is None or ic_n is None) else ic_p + ic_n}


def check_truncation(prep) -> dict:
    d = prep.dates[len(prep.dates) // 2]
    cols = list(dict.fromkeys(CORE + ["change_pct"]))
    lo, hi_full = d - timedelta(days=120), d + timedelta(days=60)
    full = _norm_panel(load_panel(lo, hi_full, cols, universe="all", db_path=DB))
    trunc = _norm_panel(load_panel(lo, d, cols, universe="all", db_path=DB))
    out, ok = [], True
    for name, params in (("ret", {"days": 20}), ("idio_vol", {})):
        a = full.copy()
        b = trunc.copy()
        a["_f"] = compute_factor(a, name, params)
        b["_f"] = compute_factor(b, name, params)
        ts = pd.Timestamp(d)
        aa = a.loc[a["date"] == ts, ["code", "_f"]]
        bb = b.loc[b["date"] == ts, ["code", "_f"]]
        m = aa.merge(bb, on="code", suffixes=("_full", "_trunc"))
        diff = (m["_f_full"] - m["_f_trunc"]).abs()
        mx = float(diff.max()) if len(diff) else float("nan")
        this_ok = bool(len(diff) > 0 and np.isfinite(mx) and mx <= 1e-9)
        ok = ok and this_ok
        out.append({"factor": name, "n": int(len(diff)),
                    "max_abs_diff": None if not np.isfinite(mx) else mx,
                    "ok": this_ok})
    return {"name": "truncation", "pass": bool(ok),
            "detail": "截断面板 vs 全样本：d 日因子分数 max|Δ|≤1e-9",
            "date": d.isoformat(), "factors": out}


def check_synthetic_positive(prep) -> dict:
    target = 0.005  # 目标：约 0.5%/10 日
    grid = (0.5, 1.0, 1.5, 2.0, 3.0, 5.0)
    cal_dates = prep.dates[::2]
    best = None
    for ns in grid:
        s = build_oracle_score(prep, ns, seed=7)
        ex = quick_top_excess(prep, s, cal_dates)
        if best is None or abs(ex - target) < abs(best[1] - target):
            best = (ns, ex, s)
    ns, cal_ex, score = best
    res = eval_score(prep, score, n_trials=1)
    ok = bool(res.get("ok")) and float(_safe(res.get("mean_excess_net"), -1)) > 0 \
        and float(_safe(res.get("t_net"))) >= 3.0 \
        and float(_safe(res.get("dsr"))) >= 0.95
    out = {"name": "synthetic_positive_control", "pass": ok,
           "detail": "oracle 信号：净超额>0、t_net≥3、DSR≥0.95；⛔ 不是策略",
           "kind": "oracle_positive_control_not_a_strategy",
           "chosen_noise_sd": ns, "calibration_top_excess": cal_ex,
           "mean_excess": res.get("mean_excess"),
           "mean_excess_net": res.get("mean_excess_net"),
           "t_net": res.get("t_net"), "dsr": res.get("dsr"),
           "n_dates": res.get("n_dates")}
    if not ok:
        # 强正控兜底：更强的 oracle 信号；仍失败则仪器确实检不出真信号。
        strong = build_oracle_score(prep, 0.3, seed=7)
        rs = eval_score(prep, strong, n_trials=1)
        sok = bool(rs.get("ok")) and float(_safe(rs.get("mean_excess_net"), -1)) > 0 \
            and float(_safe(rs.get("t_net"))) >= 3.0 \
            and float(_safe(rs.get("dsr"))) >= 0.95
        out["strong_fallback"] = {
            "noise_sd": 0.3, "pass": sok,
            "mean_excess": rs.get("mean_excess"),
            "mean_excess_net": rs.get("mean_excess_net"),
            "t_net": rs.get("t_net"), "dsr": rs.get("dsr"),
        }
        out["pass"] = bool(sok)
    return out


def check_known_bad(prep) -> dict:
    out, ok = [], True

    # 1) 常数分数：没有横截面区分度 ⇒ 不得报强信号
    const = np.zeros(len(prep.work), dtype=float)
    rc = eval_score(prep, const, n_trials=1)
    ic = rc.get("mean_ic")
    this_ok = (not rc.get("ok")) or (
        (ic is None or abs(float(ic)) < 1e-9)
        and abs(float(_safe(rc.get("mean_ls")))) < 1e-9)
    ok = ok and this_ok
    out.append({"case": "constant_score", "ok": bool(this_ok),
                "ok_flag": rc.get("ok"), "mean_ic": ic,
                "mean_ls": rc.get("mean_ls"),
                "t_excess": rc.get("t_excess")})

    # 2) 全 NaN：必须 ok=False
    nan = np.full(len(prep.work), np.nan, dtype=float)
    rn = eval_score(prep, nan, n_trials=1)
    this_ok = not rn.get("ok")
    ok = ok and this_ok
    out.append({"case": "all_nan", "ok": bool(this_ok),
                "ok_flag": rn.get("ok"), "reason": rn.get("reason")})

    # 3) 错长度：必须显式失败
    try:
        eval_score(prep, np.zeros(1, dtype=float), n_trials=1)
        this_ok = False
        detail = "no_exception"
    except Exception as e:  # noqa: BLE001
        this_ok = True
        detail = type(e).__name__
    ok = ok and this_ok
    out.append({"case": "wrong_length", "ok": bool(this_ok),
                "detail": detail})

    # 4) 空面板：prepare 必须显式报错（⛔ 不是静默返回）
    try:
        prepare(_d("1990-01-01"), _d("1990-01-31"), freq="M", h=10)
        this_ok = False
        detail = "no_exception"
    except BaseException as e:  # noqa: BLE001
        this_ok = True
        detail = f"{type(e).__name__}: {str(e)[:120]}"
    ok = ok and this_ok
    out.append({"case": "empty_panel", "ok": bool(this_ok), "detail": detail})

    return {"name": "known_bad", "pass": bool(ok),
            "detail": "已知坏样本/边界必须红或明确报错", "cases": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--freq", choices=["M", "W"], default="M")
    ap.add_argument("--h", type=int, default=10)
    ap.add_argument("--json", default="logs/tmp/_mc4/_instrument_selftest_20261213.json")
    a = ap.parse_args()

    prep = prepare(_d(a.start), _d(a.end), freq=a.freq, h=a.h)
    checks = [
        check_zero_model(prep),
        check_sign_flip(prep),
        check_truncation(prep),
        check_synthetic_positive(prep),
        check_known_bad(prep),
    ]
    overall = all(bool(c.get("pass")) for c in checks)
    out = {
        "ok": overall,
        "contract_hash": CONTRACT_HASH,
        "experiment": "E1_instrument_selftest",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "interpreter": sys.executable,
        "python_version": sys.version.split()[0],
        "pandas_version": pd.__version__,
        "data": {"start": a.start, "end": a.end, "freq": a.freq, "h": a.h,
                 "n_dates": len(prep.dates)},
        "checks": checks,
    }
    import pathlib
    path = pathlib.Path(a.json)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": overall, "json": str(path),
                      "checks": [{"name": c["name"], "pass": c["pass"]}
                                 for c in checks]}, ensure_ascii=False))
    return 0 if overall else 2


if __name__ == "__main__":
    raise SystemExit(main())
