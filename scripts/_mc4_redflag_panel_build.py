# -*- coding: utf-8 -*-
"""2.16 历史风险事件：构建 (stock, as_of) 面板（财务 PIT 特征 + 未来事件标签）。

- 输入：`_redflag_hist_events.jsonl`（CNINFO 历史事件标签）+ `market_data.db` 的 finance_pit/stock_daily。
- 严格防泄漏：特征只取 `pubDate <= as_of` 的最新报表；事件历史只取 `event_date < as_of`；
  标签 = `as_of < event_date <= as_of + H 天`。
- 输出：`_redflag_panel.jsonl` + `_redflag_panel_manifest.json`（按年切分；默认 train<=2022, calib=2023, test=2024-2025）。
- 只读 DB；不调 API；不训练。

用法:
  python -X utf8 scripts/_mc4_redflag_panel_build.py --selftest
  python -X utf8 scripts/_mc4_redflag_panel_build.py --run
"""
from __future__ import annotations

import argparse
import bisect
import collections
import datetime as _dt
import json
import math
import pathlib
import sqlite3
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = ROOT / "logs/tmp/_mc4"
DB = r"<EXCLUDED_DATA_ROOT>/database/market_data.db"
MAJOR_CATS = {"investigation", "penalty", "risk_warning", "delisting", "audit_opinion"}
ALL_STRICT = MAJOR_CATS | {"correction"}


def _norm_code(c: str) -> str:
    s = "".join(ch for ch in str(c or "") if ch.isdigit())
    return s.zfill(6) if len(s) >= 6 else s


def _f(v):
    try:
        if v is None:
            return None
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None


def _ratio(a, b):
    if a is None or b is None or b == 0:
        return None
    return round(a / b, 6)


def _latest_pub_cutoff(as_of: str):
    return as_of


def load_events(path: pathlib.Path) -> dict[str, list[dict]]:
    by_sym = collections.defaultdict(list)
    for l in path.read_text(encoding="utf-8").splitlines():
        if l.strip():
            e = json.loads(l)
            if e.get("category") in ALL_STRICT and e.get("event_date"):
                by_sym[e["symbol"]].append(e)
    for v in by_sym.values():
        v.sort(key=lambda x: x["event_date"])
    return by_sym


def load_financial_snapshot(con, table: str, as_of: str) -> dict[str, dict]:
    """按 pubDate<=as_of 取每个 code 最新 statDate 的 payload。"""
    cur = con.execute(
        "SELECT code, statDate, pubDate, payload_json FROM finance_pit "
        "WHERE table_name=? AND pubDate<=? AND statDate<=? ORDER BY code, statDate, pubDate",
        (table, as_of, as_of))
    out = {}
    for code, stat, pub, payload in cur:
        c = _norm_code(code)
        try:
            p = json.loads(payload) if payload else {}
        except Exception:
            p = {}
        out[c] = {"statDate": stat, "pubDate": pub, "p": p}
    return out


def build_features(inc: dict | None, bal: dict | None, cf: dict | None, ind: dict | None) -> dict:
    p_i = (inc or {}).get("p") or {}
    p_b = (bal or {}).get("p") or {}
    p_c = (cf or {}).get("p") or {}
    p_n = (ind or {}).get("p") or {}
    rev = _f(p_i.get("operating_revenue") or p_i.get("total_operating_revenue"))
    npf = _f(p_i.get("net_profit"))
    np_parent = _f(p_i.get("np_parent_company_owners"))
    ocf = _f(p_c.get("net_operate_cash_flow"))
    assets = _f(p_b.get("total_assets"))
    liab = _f(p_b.get("total_liability"))
    equity = _f(p_b.get("total_owner_equities") or p_b.get("owners_equity_including_minority_interest"))
    ar = _f(p_b.get("accounts_receivable"))
    inv = _f(p_b.get("inventory"))
    goodwill = _f(p_b.get("goodwill"))
    cash = _f(p_b.get("cash_equivalents"))
    ca = _f(p_b.get("total_current_assets"))
    cl = _f(p_b.get("total_current_liability"))
    feats = {
        "statDate": (inc or {}).get("statDate"),
        "pubDate": (inc or {}).get("pubDate"),
        "revenue": rev,
        "net_profit": npf if npf is not None else np_parent,
        "ocf": ocf,
        "roe": _f(p_n.get("roe")),
        "net_margin": _f(p_n.get("net_profit_margin")),
        "gross_margin": _f(p_n.get("gross_profit_margin")),
        "rev_yoy": _f(p_n.get("inc_revenue_year_on_year")),
        "np_yoy": _f(p_n.get("inc_net_profit_year_on_year")),
        "total_assets": assets,
        "total_liability": liab,
        "equity": equity,
        "debt_ratio": _ratio(liab, assets),
        "ocf_to_np": _ratio(ocf, npf) if (ocf is not None and npf not in (None, 0)) else None,
        "ar_to_rev": _ratio(ar, rev),
        "inv_to_rev": _ratio(inv, rev),
        "goodwill_to_equity": _ratio(goodwill, equity),
        "cash_to_assets": _ratio(cash, assets),
        "current_ratio": _ratio(ca, cl),
        "assets_yoy": _ratio(assets, None),  # placeholder
    }
    feats.pop("assets_yoy", None)
    return {k: v for k, v in feats.items() if v is not None}


def build(as_of_list: list[str], events_path: pathlib.Path, horizon_days: int = 180,
          db: str = DB, max_per_date: int = 0, seed: int = 20261218):
    import random
    rng = random.Random(seed)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    events = load_events(events_path)
    # pre-load snapshots for each table at each as_of (4 queries per date)
    snaps = {}
    for d in as_of_list:
        snaps[d] = {t: load_financial_snapshot(con, t, d)
                    for t in ("income", "balance", "cash_flow", "indicator")}
    con.close()
    rows = []
    for d in as_of_list:
        d0 = _dt.date.fromisoformat(d)
        d1 = (d0 + _dt.timedelta(days=horizon_days)).isoformat()
        codes = set(snaps[d]["income"]) | set(snaps[d]["indicator"])
        # require income+balance+indicator at least
        rows_d = []
        for code in sorted(codes):
            if code not in snaps[d]["income"] or code not in snaps[d]["balance"]:
                continue
            inc = snaps[d]["income"].get(code)
            bal = snaps[d]["balance"].get(code)
            cf = snaps[d]["cash_flow"].get(code)
            ind = snaps[d]["indicator"].get(code)
            feats = build_features(inc, bal, cf, ind)
            if not feats.get("revenue"):
                continue
            evs = [e for e in events.get(code, []) if e.get("episode_first", True)]
            # future events in (as_of, as_of+H]
            fut = [e for e in evs if d < e["event_date"] <= d1]
            major_fut = [e for e in fut if e["category"] in MAJOR_CATS]
            # prior events < as_of (strict, exclude correction maybe include)
            prior_365 = [e for e in evs if e["event_date"] < d and
                         (d0 - _dt.date.fromisoformat(e["event_date"])).days <= 365]
            prior_major = [e for e in prior_365 if e["category"] in MAJOR_CATS]
            rec = {
                "id": f"rf_{code}_{d}",
                "symbol": code,
                "as_of": d,
                "horizon_end": d1,
                "features": feats,
                "label_major_180d": int(bool(major_fut)),
                "label_first_180d": int(bool(major_fut) and not prior_major),
                "label_any_180d": int(bool(fut)),
                "future_major_categories": sorted({e["category"] for e in major_fut}),
                "future_any_categories": sorted({e["category"] for e in fut}),
                "prior_major_365d": len(prior_major),
                "prior_any_365d": len(prior_365),
                "prior_major_categories_365d": sorted({e["category"] for e in prior_major}),
            }
            rows_d.append(rec)
        if max_per_date and len(rows_d) > max_per_date:
            pos = [r for r in rows_d if r["label_major_180d"]]
            neg = [r for r in rows_d if not r["label_major_180d"]]
            k = max_per_date // 2
            pos_s = rng.sample(pos, min(len(pos), k))
            neg_s = rng.sample(neg, min(len(neg), max_per_date - len(pos_s)))
            rows_d = pos_s + neg_s
        rows.extend(rows_d)
    # split by as_of year
    for r in rows:
        y = int(r["as_of"][:4])
        r["split"] = "train" if y <= 2022 else ("calib" if y == 2023 else "test")
    return rows


def summarize(rows: list[dict]) -> dict:
    out = {"n": len(rows), "by_split": {}, "by_asof": {}}
    for sp in ("train", "calib", "test"):
        rs = [r for r in rows if r["split"] == sp]
        pos = sum(r["label_major_180d"] for r in rs)
        out["by_split"][sp] = {"n": len(rs), "pos_major": pos,
                               "rate_major": round(pos / len(rs), 4) if rs else None}
    for d in sorted({r["as_of"] for r in rows}):
        rs = [r for r in rows if r["as_of"] == d]
        out["by_asof"][d] = {"n": len(rs), "pos_major": sum(r["label_major_180d"] for r in rs)}
    out["categories_future"] = dict(collections.Counter(
        c for r in rows for c in r.get("future_major_categories", [])))
    return out


def default_as_of_dates() -> list[str]:
    """每年 6 月末与 12 月末（若为非交易日取之前最近交易日；交易日历来自 stock_daily）。"""
    # 固定交易日候选：用 stock_daily 的日期（没有则退回季度末字符串）
    db = DB
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        cal = [r[0] for r in con.execute("SELECT DISTINCT date FROM stock_daily WHERE date>='2017-01-01' ORDER BY date")]
        con.close()
    except Exception:
        cal = []
    out = []
    for y in range(2018, 2026):
        for md in ("06-30", "12-31"):
            target = f"{y}-{md}"
            if cal:
                # last date <= target
                idx = bisect.bisect_right(cal, target) - 1
                out.append(cal[idx] if idx >= 0 else target)
            else:
                out.append(target)
    return sorted(set(out))


def selftest() -> int:
    # basic feature math without DB
    inc = {"p": {"operating_revenue": 100.0, "net_profit": 10.0, "np_parent_company_owners": 9.0, "statDate": "2020-06-30", "pubDate": "2020-08-30"}}
    bal = {"p": {"total_assets": 500.0, "total_liability": 300.0, "total_owner_equities": 200.0,
                 "accounts_receivable": 20.0, "inventory": 30.0}}
    cf = {"p": {"net_operate_cash_flow": 5.0}}
    ind = {"p": {"roe": 12.0, "net_profit_margin": 10.0, "inc_revenue_year_on_year": 20.0}}
    f = build_features(inc, bal, cf, ind)
    assert f["debt_ratio"] == 0.6 and f["ocf_to_np"] == 0.5 and f["ar_to_rev"] == 0.2, f
    print("REDFLAG_PANEL_SELFTEST PASS", json.dumps(f, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--events", default=str(TMP / "_redflag_hist_events.jsonl"))
    ap.add_argument("--out", default=str(TMP / "_redflag_panel.jsonl"))
    ap.add_argument("--manifest", default=str(TMP / "_redflag_panel_manifest.json"))
    ap.add_argument("--dates", default="", help="逗号分隔 as_of 日期；默认 2018-2025 每年 6/12 月末交易日前")
    ap.add_argument("--horizon-days", type=int, default=180)
    ap.add_argument("--max-per-date", type=int, default=0)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.run:
        ap.print_help(); return 0
    dates = [x.strip() for x in a.dates.split(",") if x.strip()] if a.dates else default_as_of_dates()
    t0 = time.time()
    rows = build(dates, pathlib.Path(a.events), horizon_days=a.horizon_days, max_per_date=a.max_per_date)
    outp = pathlib.Path(a.out); outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""), encoding="utf-8")
    man = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "dates": dates, "horizon_days": a.horizon_days,
           "events_src": a.events, "out": a.out, "summary": summarize(rows),
           "major_categories": sorted(MAJOR_CATS), "secs": round(time.time() - t0, 1)}
    pathlib.Path(a.manifest).write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    print("REDFLAG_PANEL_BUILT", json.dumps(man["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
