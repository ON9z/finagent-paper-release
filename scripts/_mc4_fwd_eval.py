# -*- coding: utf-8 -*-
"""真正的测试件（内核）：决策日 × PIT 宇宙 × 信号 → 前向结果。

一次「测试件」= 一个有后果的决策，而不是一道问答：
  1. 决策日 d 收盘：在宇宙（当日有成交、上市≥60交易日、未退市、成交额≥5000万、
     价≤200、当日非涨停）上算因子分；
  2. 执行：d 之后第一个可成交日的开盘买入（涨停/停牌顺延，最多 3 日）；
  3. 结果：买入后第 h 个交易日收盘卖出（停牌顺延；**卖出日跌停也顺延**）；
  4. 判据：前向 RankIC、Top 组相对**同宇宙等权**的毛/净超额、命中率、换手；
  5. 基准：同一宇宙、同一执行规则的等权组合（不是市值指数）。

时点口径（必须显式）：
  - 宇宙 = stock_daily_qfq 当日有成交（含之后退市者），⛔ 不用当前 stocks 快照；
  - ST：仓里**没有 PIT 名称/ST 历史表**（2026-12-12 实测：stocks.is_st 全 0，
    无 name history 表）⇒ 默认 st_mode=none，**不用当前 ST 名单回填历史**
    （那会把「后来变 ST 的输家」提前剔掉 = 前视）。st_mode=current 只作敏感性对照；
  - 行业 = 当前快照（中性化时使用，标 limited_pit）。

成本：turnover × (2×base + mean(illiq))，illiq = clip(0.001×中位成交额/个股成交额,0,0.0075)。
多重检验：报 t 与 t≥3（Harvey/Liu/Zhu）、DSR（Bailey/LdP，T=试验数）。

用法：
  python scripts/_mc4_fwd_eval.py --start 2024-01-01 --end 2026-11-30 \
      --freq M --h 10 --top-pct 0.10 --factors 'ret|{"days":20}|1,idio_vol||-1'
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:/Users/<USER>\finagent")

from src.agent.factor_backtester import _deflated_sharpe  # noqa: E402
from src.agent.factor_library import FACTORS, compute_factor  # noqa: E402
from src.agent.pretrade import limit_pct  # noqa: E402
from src.research.panel import load_panel  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
CORE = ["open", "high", "low", "close", "pre_close", "volume", "amount",
        "change_pct", "turnover", "total_mv", "list_date", "delist_date", "is_st",
        "industry"]
MIN_AMOUNT = 5.0e7
MAX_PRICE = 200.0
MIN_LIST_TDAYS = 60
MIN_COVERAGE = 0.20
BASE_COST = 0.001          # 单边 10bp（仓里 factor_backtester 同口径）
ILLIQ_COEF = 0.001
COST_CAP = 0.0075


def _d(s: str) -> date:
    return date.fromisoformat(s)


def parse_factors(text: str) -> list[dict]:
    out = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        bits = part.split("|")
        name = bits[0].strip()
        params: dict = {}
        weight = 1.0
        if len(bits) >= 2 and bits[1].strip():
            raw = bits[1].strip()
            if raw.startswith("{"):
                params = json.loads(raw)
            elif "=" in raw:
                params = {k: int(v) for k, v in
                          (kv.split("=") for kv in raw.split("&"))}
            else:
                params = {"days": int(raw)}
        if len(bits) >= 3 and bits[2].strip():
            weight = float(bits[2])
        if name not in FACTORS:
            raise SystemExit(f"未知因子 {name}")
        out.append({"factor": name, "params": params, "weight": weight})
    return out


def month_ends(cal: list[date], start: date, end: date) -> list[date]:
    by_month: dict[tuple[int, int], date] = {}
    for d in cal:
        if start <= d <= end:
            by_month[(d.year, d.month)] = d
    return [by_month[k] for k in sorted(by_month)]


def week_ends(cal: list[date], start: date, end: date) -> list[date]:
    out = []
    for i, d in enumerate(cal[:-1]):
        if start <= d <= end and cal[i + 1].isocalendar()[1] != d.isocalendar()[1]:
            out.append(d)
    return out


@dataclass
class Prep:
    dates: list[date]
    work: pd.DataFrame
    pos_by_date: dict          # date -> 行位置数组
    day_base: dict             # date -> DataFrame(mask/字段)
    fwd: dict                  # date -> {code: ret}
    uni_mean: dict             # date -> 宇宙等权前向均值
    med_amount: dict           # date -> 宇宙成交额中位
    full_cal: list[date]
    st_codes: set
    st_mode: str
    limited_pit: list = field(default_factory=list)


def build_arrays(panel: pd.DataFrame) -> dict:
    out = {}
    panel = panel.sort_values(["code", "date"], kind="mergesort")
    for code, sub in panel.groupby("code", sort=False):
        dts = sub["date"].to_numpy(dtype="datetime64[ns]")
        out[str(code)] = (
            dts.astype("int64"),
            sub["open"].to_numpy(dtype="float64"),
            sub["close"].to_numpy(dtype="float64"),
            sub["pre_close"].to_numpy(dtype="float64"),
            sub["amount"].to_numpy(dtype="float64"),
        )
    return out


def forward_ret(arr, d_ns: int, h: int, code: str, entry_date: date,
                is_st: bool = False) -> dict:
    """入场：d 后首个可成交开盘（涨停/停牌顺延≤3日）；出场：h 日后收盘（停牌/跌停顺延≤5日）。"""
    if arr is None:
        return {"blocked": 0, "ret": None, "reason": "no_rows"}
    dts, op, cl, pre, amt = arr
    n = len(dts)
    i = int(np.searchsorted(dts, d_ns, side="right"))
    if i >= n:
        return {"blocked": 0, "ret": None, "reason": "after_end"}
    entry_i, blocked = None, 0
    for j in range(i, min(i + 3, n)):
        if not np.isfinite(amt[j]) or amt[j] <= 0:
            continue
        if not (np.isfinite(op[j]) and np.isfinite(pre[j]) and pre[j] > 0):
            continue
        pct = limit_pct(code, is_st, entry_date, None)
        if op[j] >= pre[j] * (1.0 + pct) * (1.0 - 1e-6):
            blocked += 1
            continue
        entry_i = j
        break
    if entry_i is None:
        return {"blocked": blocked, "ret": None, "reason": "entry_blocked"}
    exit_i = entry_i + h
    if exit_i >= n:
        return {"blocked": blocked, "ret": None, "reason": "short"}
    pct_x = limit_pct(code, is_st, entry_date, None)
    for k in range(exit_i, min(exit_i + 6, n)):
        if not (np.isfinite(cl[k]) and cl[k] > 0 and np.isfinite(amt[k]) and amt[k] > 0):
            continue
        down = (np.isfinite(pre[k]) and pre[k] > 0
                and cl[k] <= pre[k] * (1.0 - pct_x) * (1.0 + 1e-6))
        if down:
            continue  # 跌停卖不出，顺延
        exit_i = k
        break
    else:
        return {"blocked": blocked, "ret": None, "reason": "exit_blocked"}
    ep = op[entry_i]
    if not (np.isfinite(ep) and ep > 0):
        return {"blocked": blocked, "ret": None, "reason": "bad_entry"}
    return {"blocked": blocked, "ret": float(cl[exit_i] / ep - 1.0), "reason": "ok"}


def prepare(start: date, end: date, *, universe="all", freq="M", h=10,
            extra_cols=(), st_mode="none", panel=None,
            exclude_signal_limit_up: bool = False) -> Prep:
    lo, hi = start - timedelta(days=120), end + timedelta(days=60)
    cols = list(dict.fromkeys(CORE + list(extra_cols)))

    def _load():
        return load_panel(lo, hi, cols, universe=universe, db_path=DB,
                          assert_end=None)

    if panel is None:
        panel = _load()
    panel["date"] = pd.to_datetime(panel["date"]).dt.normalize()
    if "code" not in panel.columns and "symbol" in panel.columns:
        panel = panel.rename(columns={"symbol": "code"})
    panel["code"] = panel["code"].astype(str).str.zfill(6)
    panel = panel.drop_duplicates(["code", "date"], keep="last")
    panel = panel.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)
    if panel.empty:
        raise SystemExit("空面板")
    cal_all = sorted(pd.to_datetime(panel["date"]).dt.date.unique())
    dates = month_ends(cal_all, start, end) if freq == "M" \
        else week_ends(cal_all, start, end)

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    full_cal = [date.fromisoformat(r[0]) for r in con.execute(
        "SELECT DISTINCT date FROM stock_daily_qfq ORDER BY date")]
    st_codes = {str(r[0]).zfill(6) for r in con.execute(
        "SELECT code FROM stocks WHERE name LIKE 'ST%' OR name LIKE '*ST%' "
        "OR name LIKE 'S*ST%'")}
    con.close()

    work = panel.copy()
    work["date"] = pd.to_datetime(work["date"]).astype("datetime64[ns]")
    arrs = build_arrays(panel)
    date_np = work["date"].to_numpy()
    pos_by_date, day_base = {}, {}
    for d in dates:
        ts = np.datetime64(d, "ns")
        pos = np.where(date_np == ts)[0]
        if len(pos) == 0:
            continue
        day = work.iloc[pos]
        amount = pd.to_numeric(day["amount"], errors="coerce")
        close = pd.to_numeric(day["close"], errors="coerce")
        pre = pd.to_numeric(day["pre_close"], errors="coerce")
        deld = pd.to_datetime(day["delist_date"], errors="coerce")
        mask = (amount.fillna(-1) >= MIN_AMOUNT) & (close > 0) & (close <= MAX_PRICE)
        listd = pd.to_datetime(day["list_date"], errors="coerce")
        ok_age = np.zeros(len(day), dtype=bool)
        for i, ld in enumerate(listd):
            if pd.isna(ld):
                continue
            ldd = pd.Timestamp(ld).date()
            ok_age[i] = (bisect.bisect_right(full_cal, d)
                         - bisect.bisect_left(full_cal, ldd)) >= MIN_LIST_TDAYS
        mask &= ok_age
        mask &= ~(deld <= pd.Timestamp(d)).fillna(False).to_numpy()
        if st_mode == "current":
            mask &= ~day["code"].isin(st_codes).to_numpy()
        # 信号日涨停：默认**不剔除**。真实流程是 t 收盘出信号、t+1 开盘下单；
        # 信号日封板不阻止次日开盘买入（次日若仍封板，由入场检查拦截）。
        if exclude_signal_limit_up:
            limit_up = np.zeros(len(day), dtype=bool)
            for i, (code, c, p) in enumerate(zip(day["code"], close, pre)):
                if pd.notna(c) and pd.notna(p) and p > 0:
                    pct = limit_pct(code, False, d, None)
                    limit_up[i] = c >= p * (1.0 + pct) * (1.0 - 1e-6)
            mask &= ~limit_up
        day_base[d] = pd.DataFrame({
            "code": day["code"].to_numpy(),
            "amount": amount.to_numpy(dtype="float64"),
            "industry": day["industry"].to_numpy() if "industry" in day else None,
            "total_mv": pd.to_numeric(day["total_mv"], errors="coerce").to_numpy(dtype="float64"),
            "mask": mask,
        })
        pos_by_date[d] = pos

    # 前向缓存（与因子无关，只依赖宇宙）
    d_ns_map = {d: int(np.datetime64(d, "ns").astype("int64")) for d in dates}
    fwd, uni_mean, med_amount = {}, {}, {}
    for d in dates:
        base = day_base[d]
        codes = base.loc[base["mask"], "code"].tolist()
        amts = base.loc[base["mask"], "amount"].to_numpy(dtype="float64")
        med = float(np.nanmedian(amts)) if len(amts) else float("nan")
        med_amount[d] = med
        rec = {}
        for code in codes:
            rec[code] = forward_ret(arrs.get(code), d_ns_map[d], h, code, d,
                                    is_st=(st_mode == "current" and code in st_codes))
        fwd[d] = rec
        rets = [v["ret"] for v in rec.values() if v["ret"] is not None]
        uni_mean[d] = float(np.mean(rets)) if len(rets) >= 50 else None
    limited = ["ST=无 PIT 历史；st_mode=%s" % st_mode,
               "行业=当前快照（中性化用）",
               "universe=当日有成交+qfq 面板（含之后退市者）"]
    return Prep(dates=dates, work=work, pos_by_date=pos_by_date, day_base=day_base,
                fwd=fwd, uni_mean=uni_mean, med_amount=med_amount,
                full_cal=full_cal, st_codes=st_codes, st_mode=st_mode,
                limited_pit=limited)


def _neutralize(z: np.ndarray, base: pd.DataFrame, mode: str) -> np.ndarray:
    """对 z 做行业/规模中性化（逐日 OLS 残差）。mode ∈ {'sector','size'} 逗号分隔。"""
    cols = [np.ones(len(base))]
    if "sector" in mode and base["industry"].notna().any():
        dum = pd.get_dummies(base["industry"].astype(str), drop_first=True,
                             dtype=float)
        cols.extend([dum[c].to_numpy(dtype="float64") for c in dum.columns])
    if "size" in mode:
        # 市值字段 2026 断供（1,490/6,905）⇒ 用 log(成交额) 作规模/流动性代理，显式标注。
        tm = base["total_mv"].to_numpy(dtype="float64")
        if np.isfinite(tm).mean() >= 0.5:
            with np.errstate(divide="ignore", invalid="ignore"):
                cols.append(np.where(tm > 0, np.log(tm), np.nan))
        else:
            amt = base["amount"].to_numpy(dtype="float64")
            with np.errstate(divide="ignore", invalid="ignore"):
                cols.append(np.where(amt > 0, np.log(amt), np.nan))
    X = np.column_stack(cols)
    ok = np.isfinite(z) & np.isfinite(X).all(axis=1)
    if ok.sum() < X.shape[1] + 10:
        return z
    beta, *_ = np.linalg.lstsq(X[ok], z[ok], rcond=None)
    out = z.copy()
    out[ok] = z[ok] - X[ok] @ beta
    return out


def eval_score(prep: Prep, score_all: np.ndarray, *, direction: float = 1.0,
               top_pct: float = 0.10, top_n_min: int = 20, h: int = 10,
               neutralize: str = "", n_trials: int = 1, cost: bool = True,
               min_amount: float = MIN_AMOUNT,
               min_coverage: float = 0.50) -> dict:
    """给定与 work 等长的分数，跑全部决策日。返回与单跑/普查共用的 summary。"""
    rows, prev_top = [], None
    for d in prep.dates:
        base = prep.day_base[d]
        mask = base["mask"].to_numpy()
        if mask.sum() == 0 or prep.uni_mean[d] is None:
            rows.append({"date": d.isoformat(), "ok": False, "reason": "empty_universe"})
            continue
        s = score_all[prep.pos_by_date[d]] * direction
        u = base.loc[mask].copy()
        u["_score"] = s[mask]
        n_u = len(u)
        fin = np.isfinite(u["_score"].to_numpy(dtype="float64"))
        scored = u.loc[fin].copy()
        coverage = len(scored) / n_u
        if coverage < min_coverage:
            rows.append({"date": d.isoformat(), "ok": False,
                         "reason": "low_coverage", "universe_n": n_u,
                         "coverage": round(coverage, 4)})
            continue
        vals = scored["_score"].to_numpy(dtype="float64")
        lo_q, hi_q = np.nanquantile(vals, [0.01, 0.99])
        vals = np.clip(vals, lo_q, hi_q)
        sd = vals.std()
        z = (vals - vals.mean()) / sd if sd > 0 else vals * 0.0
        if neutralize:
            z = _neutralize(z, scored.reset_index(drop=True), neutralize)
            sd = z.std()
            z = (z - z.mean()) / sd if sd > 0 else z * 0.0
        scored["_z"] = z
        k = max(top_n_min, int(round(top_pct * len(scored))))
        top = scored.sort_values("_z", ascending=False).head(k)
        bottom = scored.sort_values("_z", ascending=True).head(k)
        top_codes = list(top["code"])
        fwd_d = prep.fwd[d]
        top_rets = [fwd_d[c]["ret"] for c in top_codes
                    if c in fwd_d and fwd_d[c]["ret"] is not None]
        btm_rets = [fwd_d[c]["ret"] for c in bottom["code"]
                    if c in fwd_d and fwd_d[c]["ret"] is not None]
        # 五分层（按 z 排序切 5 组），用于单调性
        nq = min(5, max(1, len(scored) // max(1, top_n_min)))
        layers = []
        if nq >= 2:
            q = pd.qcut(scored["_z"].rank(method="first"), nq, labels=False)
            for qi in range(nq):
                codes_q = scored.loc[q == qi, "code"]
                rr = [fwd_d[c]["ret"] for c in codes_q
                      if c in fwd_d and fwd_d[c]["ret"] is not None]
                layers.append(float(np.mean(rr)) if len(rr) >= 5 else float("nan"))
        uni_rets = [v["ret"] for v in fwd_d.values() if v["ret"] is not None]
        if len(uni_rets) < 50 or len(top_rets) < top_n_min // 2:
            rows.append({"date": d.isoformat(), "ok": False,
                         "reason": "thin_forward", "n_uni": len(uni_rets),
                         "n_top": len(top_rets)})
            continue
        uni_mean = prep.uni_mean[d]
        top_mean = float(np.mean(top_rets))
        sc = dict(zip(scored["code"], scored["_z"]))
        ic_pairs = [(sc[c], v["ret"]) for c, v in fwd_d.items()
                    if c in sc and v["ret"] is not None]
        if len(ic_pairs) > 100:
            a = pd.Series([p[0] for p in ic_pairs]).rank()
            b = pd.Series([p[1] for p in ic_pairs]).rank()
            ic = float(a.corr(b))
        else:
            ic = float("nan")
        turn = float("nan")
        if prev_top is not None:
            turn = 1.0 - len(set(top_codes) & prev_top) / max(1, len(top_codes))
        prev_top = set(top_codes)
        # 成本：turnover × (2×base + mean illiq)，illiq 由成交额相对中位得到
        cost_rate = 0.0
        if cost and np.isfinite(turn) and turn > 0:
            amt_top = top["amount"].to_numpy(dtype="float64")
            with np.errstate(divide="ignore", invalid="ignore"):
                illiq = np.clip(ILLIQ_COEF * prep.med_amount[d] / amt_top, 0, COST_CAP)
            illiq = illiq[np.isfinite(illiq)]
            cost_rate = float(turn * (2 * BASE_COST + (illiq.mean() if len(illiq) else 0.0)))
        excess = top_mean - uni_mean
        ls = top_mean - float(np.mean(btm_rets)) if btm_rets else float("nan")
        rows.append({"date": d.isoformat(), "ok": True, "universe_n": n_u,
                     "scored_n": len(scored), "coverage": round(coverage, 4),
                     "top_n": len(top_rets), "uni_n_fwd": len(uni_rets),
                     "top_mean": round(top_mean, 6),
                     "uni_mean": round(uni_mean, 6),
                     "excess": round(excess, 6),
                     "excess_net": round(excess - cost_rate, 6),
                     "cost_rate": round(cost_rate, 6),
                     "ls": None if not np.isfinite(ls) else round(ls, 6),
                     "layers": [None if not np.isfinite(x) else round(x, 6)
                                for x in layers],
                     "ic": None if not np.isfinite(ic) else round(ic, 5),
                     "turnover": None if not np.isfinite(turn) else round(turn, 4)})
    good = [r for r in rows if r.get("ok")]
    n = len(good)
    if n == 0:
        return {"ok": False, "reason": "no_valid_dates", "rows": rows}
    exc = np.array([r["excess"] for r in good], dtype=float)
    net = np.array([r["excess_net"] for r in good], dtype=float)
    ics = np.array([r["ic"] for r in good if r["ic"] is not None], dtype=float)
    turns = np.array([r["turnover"] for r in good if r["turnover"] is not None], dtype=float)
    mean_exc, mean_net = float(exc.mean()), float(net.mean())
    sd = exc.std(ddof=1)
    t = float(mean_exc / (sd / math.sqrt(n))) if n > 1 and sd > 0 else float("nan")
    sd_n = net.std(ddof=1)
    t_net = float(mean_net / (sd_n / math.sqrt(n))) if n > 1 and sd_n > 0 else float("nan")
    # DSR：以毛超额序列的 per-period SR 计（T=试验数）
    sr = mean_exc / sd if sd > 0 else 0.0
    skew = float(pd.Series(exc).skew()) if n > 3 else None
    kurt = float(pd.Series(exc).kurt()) + 3.0 if n > 3 else None
    dsr = _deflated_sharpe(sr, n, skew, kurt, max(1, n_trials)) if n > 3 else None
    lss = np.array([r["ls"] for r in good if r.get("ls") is not None], dtype=float)
    layer_mat = [r["layers"] for r in good
                 if r.get("layers") and all(x is not None for x in r["layers"])]
    layers_mean, mono_rho = [], None
    if layer_mat:
        arr = np.array(layer_mat, dtype=float)
        layers_mean = [round(float(x), 6) for x in arr.mean(axis=0)]
        if len(layers_mean) >= 3:
            mono_rho = float(pd.Series(layers_mean).corr(
                pd.Series(range(len(layers_mean))), method="spearman"))
    reasons = {}
    for r in rows:
        k = "ok" if r.get("ok") else str(r.get("reason"))
        reasons[k] = reasons.get(k, 0) + 1
    return {
        "ok": True, "n_dates": n, "h": h, "top_pct": top_pct,
        "min_coverage": min_coverage, "reason_counts": reasons,
        "mean_excess": round(mean_exc, 6),
        "t_excess": None if not np.isfinite(t) else round(t, 3),
        "mean_excess_net": round(mean_net, 6),
        "t_net": None if not np.isfinite(t_net) else round(t_net, 3),
        "hit_rate": round(float((exc > 0).mean()), 4),
        "mean_ic": round(float(ics.mean()), 5) if len(ics) else None,
        "ic_ir": round(float(ics.mean() / ics.std(ddof=1)), 3)
        if len(ics) > 1 and ics.std(ddof=1) > 0 else None,
        "mean_turnover": round(float(turns.mean()), 4) if len(turns) else None,
        "dsr": None if dsr is None else round(float(dsr), 4),
        "mean_ls": round(float(lss.mean()), 6) if len(lss) else None,
        "t_ls": round(float(lss.mean() / (lss.std(ddof=1) / math.sqrt(len(lss)))), 3)
        if len(lss) > 1 and lss.std(ddof=1) > 0 else None,
        "layers_mean": layers_mean,
        "mono_rho": None if mono_rho is None else round(mono_rho, 3),
        "t3": None if not np.isfinite(t_net) else bool(abs(t_net) >= 3.0),
        "n_trials": n_trials,
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2024-01-01")
    ap.add_argument("--end", default="2026-11-30")
    ap.add_argument("--freq", choices=["M", "W"], default="M")
    ap.add_argument("--h", type=int, default=10)
    ap.add_argument("--top-pct", type=float, default=0.10)
    ap.add_argument("--factors", default='ret|{"days":20}|1,idio_vol||-1')
    ap.add_argument("--universe", default="all")
    ap.add_argument("--tag", default="default")
    ap.add_argument("--out", default="")
    ap.add_argument("--top-n-min", type=int, default=20)
    ap.add_argument("--random-score", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--st-mode", choices=["none", "current"], default="none")
    ap.add_argument("--neutralize", default="")
    ap.add_argument("--n-trials", type=int, default=1)
    ap.add_argument("--no-cost", action="store_true")
    a = ap.parse_args()

    terms = parse_factors(a.factors)
    prep = prepare(_d(a.start), _d(a.end), universe=a.universe, freq=a.freq,
                   h=a.h, st_mode=a.st_mode)
    work = prep.work
    if a.random_score:
        rng = np.random.default_rng(a.seed)
        score = rng.standard_normal(len(work))
    else:
        parts = []
        for t in terms:
            s = compute_factor(work, t["factor"], t["params"])
            parts.append(pd.Series(s).to_numpy(dtype="float64") * t["weight"])
        score = np.sum(parts, axis=0)
    summary = eval_score(prep, score, top_pct=a.top_pct, top_n_min=a.top_n_min,
                         h=a.h, neutralize=a.neutralize, n_trials=a.n_trials,
                         cost=not a.no_cost)
    if not summary.get("ok"):
        print("无有效决策日", summary.get("reason"))
        return 1
    summary.update({
        "tag": a.tag, "factors": terms, "universe": a.universe,
        "st_mode": a.st_mode, "neutralize": a.neutralize,
        "limited_pit": prep.limited_pit,
        "spec_hash": hashlib.sha256(json.dumps(
            {"f": terms, "h": a.h, "top": a.top_pct, "u": a.universe,
             "st": a.st_mode, "neu": a.neutralize, "rand": a.random_score},
            sort_keys=True).encode()).hexdigest()[:16],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    })
    rows = summary.pop("rows")
    out = a.out or f"logs/tmp/_mc4/_fwd_eval_{a.tag}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "rows": rows}, f,
                  ensure_ascii=False, indent=1)
    with open("logs/tmp/_mc4/_trial_ledger.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": summary["generated_at"], "kind": "fwd_eval",
                            **{k: summary.get(k) for k in
                               ("tag", "spec_hash", "n_dates", "mean_excess",
                                "t_excess", "mean_excess_net", "t_net",
                                "hit_rate", "mean_ic", "ic_ir", "dsr")}},
                           ensure_ascii=False) + "\n")
    print("SUMMARY", json.dumps({k: v for k, v in summary.items()
                                 if k != "factors"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
