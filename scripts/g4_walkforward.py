# -*- coding: utf-8 -*-
"""G-4 runner：把一条 h≥20 的因子在**测试段内按窗口重算**，输出每窗的净超额与 NW-t。

用户 2026-10-18 批准逐字：「h≥20 长周期族改用滚动窗口（walk-forward）检验」。

═══ 做法（⛔ 不新造估计量）═══
1. 用回测器**自己的** `_backtest_series` 跑一遍全段（与 `backtest()` 同参：同一 direction、
   同一 selection、同一 neutralization、同一成本），拿到逐日行 `r`；
2. 只把 `r` **按日期切片**，每个窗口调 **同一个** `FactorBacktester._summ` 重新汇总。
   ⇒ 净超额 / NW-t 的公式与全段口径**逐字相同**，变的只有样本区间。
3. ⚠ **不调 `_increment_trial_count()`**（那是 `backtest()` 的事）：本件不是新的搜索，
   是**同一条假设**的分段读数 ⇒ 不污染 DSR 的 T。

═══ 判决口径（用户 2026-10-18 逐字裁定；本件按它判，但**仍不写回**任何库）═══
· δ_econ = **1%**，与 G-2 共用同一个常数（`DELTA_ECON`，⛔ 不许两边各写一个）。
· **可判窗** = 该窗 `MDE80 ≤ δ_econ`；`MDE80 = Z × SE`，`SE = |net| / |t|`
  （与 `g4_walkforward_feasibility.py:143` **同一个公式**，`Z` 取同一常数 2.80159）。
· ≥2 个可判窗且**每窗** `net>0` 且 `net NW-t ≥ 2`（沿用冻结闸 `factor_backtester.py:1248-1250`
  的同一把尺）⇒ **过**。
· **任一可判窗** `net≤0` 或 `t<2` ⇒ **不过**。
· **可判窗 <2** ⇒ **判不了**（维持原判决并记 `WF_INCONCLUSIVE`，⛔ 不记不过）。
· 主判用 **12 个月窗**；6 / 3 个月窗**只作描述**，不参与判决。

═══ ⚠ 两个已知近似（写出来，不藏）═══
· 相邻窗口边界上，`h` 天的**远期收益窗口**是重叠的（信号日不同、收益区间相接），
  影响量级 = h / 每窗交易日（6 月窗 h=20 ⇒ 16%）。⇒ 本件不用它做显著性结论。
· 窗口按**交易日**切（每窗 = 窗口月数 × 21 个交易日），⛔ 不按日历日。

用法（⚠ 需要 pandas ⇒ 用 Python 3.11 那条）：
  <py311> -X utf8 scripts/g4_walkforward.py --selftest
  <py311> -X utf8 scripts/g4_walkforward.py --h 20 --window-months 12 --top 3
  <py311> -X utf8 scripts/g4_walkforward.py --h 20 --window-months 6 --factors moneyflow_surge,size
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:            # ⚠ 脚本按路径运行时 cwd 不进 sys.path
    sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "scripts" / "_nw_t_rerun_results.jsonl"
DAYS_PER_MONTH = 21

# ── 判决口径的常数（用户 2026-10-18 裁；⛔ 只在这里定义一次）────────────────
Z_TWO_SIDED = 1.9599639845400540 + 0.8416212335729143      # = 2.80159（与 g2 shadow / 可行性脚本同口径）
DELTA_ECON = 0.01                                          # 1%，与 G-2 共用
PRIMARY_WINDOW_MONTHS = 12                                 # 主判窗口；6 / 3 月只作描述
MIN_JUDGEABLE_WINDOWS = 2                                  # 可判窗下界
NET_T_MIN = 2.0                                             # 与冻结闸 factor_backtester.py:1248-1250 同一把尺


def mde80(net: float | None, t: float | None) -> float | None:
    """每窗 MDE80 = Z × SE，SE = |net| / |t| —— 与 `g4_walkforward_feasibility.py:143` 同一公式。

    ⚠ 判不了（net/t 缺失或 t=0）⇒ None，⛔ 不许当成 0（那会把「测不出」读成「很容易测出」）。
    """
    if net is None or t is None or t == 0:
        return None
    return Z_TWO_SIDED * abs(net) / abs(t)


def judge_windows(per_window: list[dict], delta_econ: float = DELTA_ECON) -> dict:
    """用户 2026-10-18 逐字裁定的**三值**判据。⛔ 不改任何已有判决、⛔ 不写库。

    三值：PASS / FAIL / INCONCLUSIVE（判不了 ≠ 不过）。
    """
    judged = []
    for w in per_window:
        m = mde80(w.get("net"), w.get("t"))
        judged.append({**w, "mde80": m,
                       "judgeable": (m is not None and m <= delta_econ)})
    ok_w = [w for w in judged if w["judgeable"]]
    n = len(ok_w)
    if n < MIN_JUDGEABLE_WINDOWS:
        verdict = "INCONCLUSIVE"
        why = (f"可判窗 {n} < {MIN_JUDGEABLE_WINDOWS}"
               f"（每窗 MDE80≤{delta_econ:.1%} 才算可判）")
    else:
        bad = [w for w in ok_w
               if not ((w.get("net") is not None and w["net"] > 0)
                       and (w.get("t") is not None and w["t"] >= NET_T_MIN))]
        if bad:
            verdict = "FAIL"
            why = "可判窗未同时满足 net>0 且 net_t≥2：" + "；".join(
                f"{w['start']}→{w['end']} net={w['net']:+.5f} t={w['t']:+.3f}" for w in bad)
        else:
            verdict = "PASS"
            why = f"{n} 个可判窗全部 net>0 且 net_t≥2"
    return {"verdict": verdict, "reason": why, "n_judgeable": n,
            "n_windows": len(judged), "delta_econ": delta_econ,
            "windows": judged}


def _feasibility_mod():
    p = ROOT / "scripts" / "g4_walkforward_feasibility.py"
    spec = importlib.util.spec_from_file_location("g4_feas", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make_windows(dates: list[str], months: int,
                 days_per_month: int = DAYS_PER_MONTH) -> list[tuple[str, str]]:
    """按**交易日序号**切非重叠窗口：[(start_date, end_date), ...]，⛔ 丢掉凑不满的尾巴。

    纯函数（selftest 直接喂它）—— ⛔ 不读库、不依赖 pandas。
    """
    per = months * days_per_month
    out = []
    for i in range(0, len(dates) - per + 1, per):
        out.append((dates[i], dates[i + per - 1]))
    return out


def describe(per_window: list[dict]) -> dict:
    """跨窗**描述**（⛔ 不是判决）：同号率 / 最差窗 / 最好窗 / 各窗 t。"""
    nets = [w["net"] for w in per_window if w.get("net") is not None]
    ts = [w["t"] for w in per_window if w.get("t") is not None]
    if not nets:
        return {"n_windows": len(per_window), "note": "无可用窗口读数"}
    pos = sum(1 for n in nets if n > 0)
    neg = sum(1 for n in nets if n < 0)
    return {
        "n_windows": len(per_window),
        "n_pos": pos, "n_neg": neg,
        "sign_consistent": pos == len(nets) or neg == len(nets),
        "net_min": min(nets), "net_max": max(nets),
        "t_min": min(ts) if ts else None, "t_max": max(ts) if ts else None,
        "n_windows_t_abs_ge_2": sum(1 for t in ts if abs(t) >= 2.0),
    }


def run(h: int, months: int, factors: list[str], top: int | None,
        as_json: str | None, scope: str = "test",
        extra_windows: list[int] | None = None) -> int:
    import pandas as pd                                    # noqa: F401  (显式：需要 pandas)
    from src.agent.factor_backtester import FactorBacktester, DEFAULT_NEUTRALIZE
    from src.agent import factor_library as fl

    rows = [json.loads(l) for l in RESULTS.open(encoding="utf-8") if l.strip()]
    cand = [r for r in rows if int(r["h"]) == h]
    if not cand:
        print(f"⛔ 结果件里没有 h={h} 的行", flush=True)
        return 2
    if factors:
        cand = [r for r in cand if r["factor"] in factors]
    elif top:
        cand = sorted(cand, key=lambda r: -abs(r.get("net_t_nw") or 0))[:top]
    if not cand:
        print("⛔ 筛选后没有因子", flush=True)
        return 2

    feas = _feasibility_mod()
    b = feas.split_boundary()
    print(f"测试段 {b['n_test_dates']} 个交易日（{b['first']} → {b['last']}）"
          f" · 窗口 {months} 月 = {months * DAYS_PER_MONTH} 交易日", flush=True)

    bt = FactorBacktester(horizon=h)
    df = bt._data()["df"]
    print(f"面板 {len(df):,} 行 · {df['code'].nunique()} 只", flush=True)

    out = {"h": h, "window_months": months, "scope": scope, "split": b, "factors": {}}
    for row in cand:
        f, direction = row["factor"], row.get("direction")
        if not direction:
            print(f"  ⛔ {f}: 结果件里没有 direction ⇒ 跳过（⛔ 不猜方向）", flush=True)
            continue
        since = fl.FACTORS[f]["available_since"]
        fv = fl.compute_factor(df, f, None)
        r, raw, audit, contract = bt._backtest_series(
            df, fv, since, direction, 0.10, h,
            entry_lag=1, neutralize=DEFAULT_NEUTRALIZE, cost_scale=1.0)
        r = r.sort_values("date")
        if scope == "test":
            # ⚠ 与「测试段」同口径：切点 = 行数 70%（见 g4_walkforward_feasibility.split_boundary）
            r = r[r["date"].astype(str).str[:10] >= b["cut_date"]]
        dates = [str(d)[:10] for d in r["date"]]

        def _win(months_: int) -> list[dict]:
            """把同一份逐日行按**某一种**窗口切分后重算 —— 估计量永远是同一条 `_summ`。"""
            per_ = []
            for (d0, d1) in make_windows(dates, months_):
                sel = r[(r["date"].astype(str).str[:10] >= d0)
                        & (r["date"].astype(str).str[:10] <= d1)]
                s = bt._summ(sel, lags=h)
                per_.append({"start": d0, "end": d1, "n_dates": s.get("n_dates"),
                             "net": s.get("excess_net_per_horizon"), "t": s.get("excess_net_t")})
            return per_

        per = _win(months)
        full = bt._summ(r, lags=h)
        desc = describe(per)
        # ⚠ 判决只对**主判窗口**（12 月）生效；6 / 3 月窗只作描述（用户 2026-10-18 裁）
        j = judge_windows(per) if months == PRIMARY_WINDOW_MONTHS else None
        orig = row.get("verdict")
        effective = orig if (j and j["verdict"] == "INCONCLUSIVE") else (j["verdict"] if j else orig)
        extras = {}
        for m in (extra_windows or []):
            if m == months:
                continue
            ep = _win(m)
            extras[str(m)] = {"windows": ep, "summary": describe(ep)}
        out["factors"][f] = {"direction": direction, "full": {
            "net": full.get("excess_net_per_horizon"), "t": full.get("excess_net_t"),
            "n_dates": full.get("n_dates")}, "windows": per, "summary": desc,
            "judge": j, "orig_verdict": orig, "effective_verdict": effective,
            "WF_INCONCLUSIVE": bool(j and j["verdict"] == "INCONCLUSIVE"),
            "extra_windows": extras}
        print(f"\n{f} ({direction}) · 全段 net={full.get('excess_net_per_horizon'):+.5f} "
              f"t={full.get('excess_net_t'):+.3f} n_dates={full.get('n_dates')}", flush=True)
        # ⚠ 按**下标**对齐：judge_windows 用 `{**w, ...}` 造了新 dict，`id()` 对不上原对象
        jw = j["windows"] if j else []
        for i, w in enumerate(per):
            mm = jw[i] if i < len(jw) else None
            tag = ""
            if mm is not None:
                mv = mm["mde80"]
                tag = (f"  MDE80={mv:.4f}" if mv is not None else "  MDE80=判不了") + \
                      ("✓可判" if mm["judgeable"] else "✗不可判")
            print(f"   {w['start']}→{w['end']}  n={w['n_dates']:>4}  "
                  f"net={w['net']:+.5f}  t={w['t']:+.3f}{tag}", flush=True)
        print(f"   ⇒ 同号={desc['sign_consistent']} · 正/负窗={desc['n_pos']}/{desc['n_neg']}"
              f" · |t|≥2 的窗={desc['n_windows_t_abs_ge_2']}/{desc['n_windows']}", flush=True)
        if j is None:
            print("   ⚠ 非主判窗口（主判 = 12 个月窗）⇒ 本节只作描述，⛔ 不判决", flush=True)
        else:
            print(f"   ⇒ **判决 {j['verdict']}**（{j['reason']}）"
                  f" · 原判决={orig} ⇒ 有效判决={effective}"
                  + ("  [WF_INCONCLUSIVE]" if j["verdict"] == "INCONCLUSIVE" else ""), flush=True)

    print("\n口径（用户 2026-10-18）：δ_econ=1% · 可判窗≥2 · 每窗 net>0 且 net_t≥2 ⇒ 过；"
          "判不了 ⇒ 维持原判决并记 WF_INCONCLUSIVE。⛔ 本件不写回任何库。", flush=True)
    if as_json:
        p = pathlib.Path(as_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"落盘 {as_json}", flush=True)
    return 0


def selftest() -> int:
    """双向：窗口不重叠、边界含端点、凑不满的尾巴被丢；⛔ 不产生空窗/负窗。"""
    bad = 0
    dates = [f"D{i:03d}" for i in range(10)]
    w = make_windows(dates, months=1, days_per_month=3)      # 每窗 3 个交易日
    exp = [("D000", "D002"), ("D003", "D005"), ("D006", "D008")]
    ok = w == exp
    print(f"  [{'PASS' if ok else 'FAIL'}] 10 日 / 3 日窗 ⇒ {w} 期望 {exp}（余 D009 被丢）")
    bad += 0 if ok else 1
    ok = all(a[1] < b[0] for a, b in zip(w, w[1:]))
    print(f"  [{'PASS' if ok else 'FAIL'}] 窗口不重叠（前窗末日 < 后窗首日）")
    bad += 0 if ok else 1
    ok = make_windows(dates[:2], months=1, days_per_month=3) == []
    print(f"  [{'PASS' if ok else 'FAIL'}] 2 日切 3 日窗 ⇒ 0 窗（⛔ 不产半窗）")
    bad += 0 if ok else 1
    d1 = describe([{"net": 0.01, "t": 2.5}, {"net": 0.02, "t": 3.0}])
    d2 = describe([{"net": 0.01, "t": 2.5}, {"net": -0.02, "t": -3.0}])
    ok = d1["sign_consistent"] is True and d2["sign_consistent"] is False
    print(f"  [{'PASS' if ok else 'FAIL'}] 同号判定双向：全正⇒{d1['sign_consistent']} / "
          f"一正一负⇒{d2['sign_consistent']}")
    bad += 0 if ok else 1
    # ── 判决口径（用户 2026-10-18）────────────────────────────────────────
    m = mde80(0.01, 2.0)
    ok = m is not None and abs(m - Z_TWO_SIDED * 0.005) < 1e-12
    print(f"  [{'PASS' if ok else 'FAIL'}] MDE80 公式：net=0.01 t=2 ⇒ {m:.5f}"
          f"（期望 Z×SE={Z_TWO_SIDED * 0.005:.5f}）")
    bad += 0 if ok else 1

    # 边界双向：MDE 恰好 = δ ⇒ 可判（≤）；再小一点点就不可判
    b_eq = judge_windows([{"start": "a", "end": "b", "net": 0.01, "t": Z_TWO_SIDED},
                          {"start": "c", "end": "d", "net": 0.01, "t": Z_TWO_SIDED}])
    # ⚠ 让 MDE **变大** ⇒ 要让 t **变小**（MDE = Z·|net|/|t|），别把方向搞反
    b_gt = judge_windows([{"start": "a", "end": "b", "net": 0.01, "t": Z_TWO_SIDED / 1.0001},
                          {"start": "c", "end": "d", "net": 0.01, "t": Z_TWO_SIDED / 1.0001}])
    ok = (b_eq["n_judgeable"] == 2 and b_gt["n_judgeable"] == 0)
    print(f"  [{'PASS' if ok else 'FAIL'}] 可判边界双向（MDE=δ⇒可判 {b_eq['n_judgeable']}/2 · "
          f"MDE>δ⇒不可判 {b_gt['n_judgeable']}/2）")
    bad += 0 if ok else 1

    p_pass = judge_windows([{"start": "a", "end": "b", "net": 0.004, "t": 2.5},
                            {"start": "c", "end": "d", "net": 0.003, "t": 2.2}])
    p_fail = judge_windows([{"start": "a", "end": "b", "net": 0.004, "t": 2.5},
                            {"start": "c", "end": "d", "net": 0.001, "t": 1.5}])
    ok = p_pass["verdict"] == "PASS" and p_fail["verdict"] == "FAIL"
    print(f"  [{'PASS' if ok else 'FAIL'}] 三值双向：全过⇒{p_pass['verdict']} · "
          f"一窗 t<2⇒{p_fail['verdict']}")
    bad += 0 if ok else 1

    # 判不了 ≠ 不过：只有 1 个可判窗 ⇒ INCONCLUSIVE，且**不是** FAIL
    p_inc = judge_windows([{"start": "a", "end": "b", "net": 0.004, "t": 2.5},
                           {"start": "c", "end": "d", "net": 0.09, "t": 2.0}])
    ok = p_inc["verdict"] == "INCONCLUSIVE" and p_inc["verdict"] != "FAIL" and p_inc["n_judgeable"] == 1
    print(f"  [{'PASS' if ok else 'FAIL'}] 判不了≠不过：1 个可判窗 ⇒ {p_inc['verdict']}"
          f"（⛔ 不是 FAIL）")
    bad += 0 if ok else 1

    total = 8
    print(f"SELFTEST {'PASS' if bad == 0 else 'FAIL'}（{total - bad}/{total}）")
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--h", type=int, default=20)
    ap.add_argument("--window-months", type=int, default=12)
    ap.add_argument("--factors", default=None)
    ap.add_argument("--top", type=int, default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--scope", choices=("test", "full"), default="test")
    ap.add_argument("--extra-windows", default="6,3",
                    help="只作描述的额外窗口（月，逗号分隔）；⛔ 不参与判决")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    fs = [x.strip() for x in a.factors.split(",")] if a.factors else []
    extra = [int(x) for x in str(a.extra_windows).split(",") if x.strip()]
    return run(a.h, a.window_months, fs, a.top, a.json, a.scope, extra)


if __name__ == "__main__":
    sys.exit(main())
