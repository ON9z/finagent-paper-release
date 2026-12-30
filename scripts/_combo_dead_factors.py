"""#4 补满已证伪因子: 把 2/3路组合搜索覆盖到 factor_library 里除 5 观察因子外的全部已证伪(死)因子。

5 观察因子(dt_inst_net/size/analyst_upside/insider_net/smart_analyst)已完成组合搜索;
本脚本把其余 23 个已证伪因子补上同一套: 回测一次 → 12 干预单扫 tune → 2/3路枚举
C(12,2)+C(12,3)=286 子集 → 三护栏(拒keep<0.30/拒maxDD恶化>0.02/boundary标记) → 坐标下降 → 落盘。

关键优化(对比 _combo_all_factors.py): 死因子无 _rawseries_*.npz 缓存, 需全量回测(~182s/因子,
qfq 加载 187s)。为避免 23 因子重复加载 7.5GB qfq df, 本脚本共享一个 FactorBacktester 实例,
qfq df 只加载一次(bt._data() 预热); 每因子 _backtest_series 后 gc.collect() 释放翻倍副本
(见 [[finagent-factorpnl-rebuild-oom-fix]] 的逐因子增量+gc 治本)。同时把每因子回测结果写回
_rawseries_*.npz(与 _backtest_factor 同格式含 static), 后续秒级复用, 且中途被杀可续跑
(npz 已存 → 跳过回测, 只重跑 tune/combos 秒级)。

方向 = 各因子 description 声明的原始 alpha 假设方向(不是反向套利方向)。

用法(项目根目录, 前台 ~75min, 建议 nohup 独立子进程):
  nohup python scripts/_combo_dead_factors.py > scripts/_combo_dead_factors.log 2>&1 &
"""
from __future__ import annotations

import gc
import json
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_library as fl
from src.agent import param_tuner as pt

H = 20
CACHE_DIR = "scripts"
JSON_OUT = "scripts/_combo_dead_factors.json"
REPORT = "docs/param-tuner-combo-report.md"
TOP_K = 8

# 23 个已证伪因子 → 原始 alpha 假设方向(取自 factor_library.FACTORS 各 description)
DEAD_FACTORS = {
    # 技术/价格动量族(已证伪: 7技术因子21死 / 量比=幻觉 / gap落刀)
    "ret": "high", "rel_ret": "high", "turnover_avg": "high",
    "turnover_zscore": "high", "vol_ratio": "high", "close_pos": "high",
    "ret_vol": "high", "gap": "low",
    # 价值族(已证伪: 低PE/PB=小市值马甲; ps/pcf 仅 baostock 1年)
    "pe_ttm": "low", "pb": "low", "ps_ttm": "low", "pcf_ncf": "low",
    # 资金流族(已证伪: 追高马甲)
    "main_net_flow": "high", "super_large_flow": "high", "moneyflow_surge": "high",
    # 基本面质量族(已证伪: 白马拥挤/噪声)
    "roe": "high", "roa": "high", "net_margin": "high",
    "revenue_growth": "high", "profit_growth": "high", "debt_to_asset": "low",
    # 研报族(analyst_rating 无alpha / rating_upgrade 无alpha)
    "analyst_rating": "low", "rating_upgrade": "high",
}


def _mrow(m):
    if not m:
        return {}
    return {k: m.get(k) for k in ("sharpe", "max_dd", "t_nw", "net", "keep")}


def _fmt(v, nd=4):
    return "—" if v is None else f"{v:.{nd}f}"


def _load_or_backtest(bt, market, name, direction):
    """读 npz 缓存; 无则用共享 bt 回测一次(不重载 df)并写回 npz。返回 (net, dates)。"""
    cache = f"{CACHE_DIR}/_rawseries_{name}_h{H}.npz"
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        if "static" in z.files:
            return z["net"], pd.DatetimeIndex(z["dates"])
    df = bt._data()["df"]
    since = fl.FACTORS[name]["available_since"]
    fv = fl.compute_factor(df, name, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, H)
    if len(r) == 0:
        return None, None
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    dates = pd.to_datetime(r["date"])
    static = pt._static_metrics(r, audit)
    np.savez_compressed(
        cache, net=net, dates=np.array(dates.values, dtype="datetime64[ns]"),
        market=market.values, market_idx=np.array(market.index.values, dtype="datetime64[ns]"),
        static=json.dumps(static))
    return net, dates


def main():
    bt = FactorBacktester(horizon=H)
    market = pt._load_market()
    bt._data()  # 预热: 加载 qfq df 一次(~187s), 后续 23 因子复用同一实例
    out = {"asof": date.today().isoformat(), "h": H, "factors": {}}

    for name, direction in DEAD_FACTORS.items():
        net, dates = _load_or_backtest(bt, market, name, direction)
        if net is None:
            out["factors"][name] = {"error": "无样本(覆盖太短?)"}
            print(f"\n=== {name}: 无样本, 跳过 ===", flush=True)
            _dump(out)
            continue
        if not dates.is_monotonic_increasing:
            idx = np.argsort(dates.values)
            net, dates = net[idx], dates[idx]
        inp = pt._prep_inputs(net, dates, market)
        baseline = pt._eval(net, np.ones(len(net)), H)
        tuned = {}
        for iv in pt.INTERVENTIONS:
            t = pt.tune(net, inp, iv, H)
            tuned[iv] = {"tuned": t.get("tuned"), "verdict": t.get("verdict")}
        combos, stats = pt.combos(net, inp, tuned, H, ks=(2, 3))
        refined = []
        for c in combos[:TOP_K]:
            r = pt.coord_descent(net, inp, c["subset"], H, tuned)
            refined.append({"subset": c["subset"], "has_boundary": c["has_boundary"],
                            "before": _mrow(c["metrics"]),
                            "after": _mrow(r["metrics"]), "params": r["params"]})
        out["factors"][name] = {
            "baseline": _mrow(baseline), "stats": stats,
            "top": [{"subset": c["subset"], "dims": c["dims"],
                     "has_boundary": c["has_boundary"],
                     "metrics": _mrow(c["metrics"])} for c in combos[:TOP_K]],
            "refined": refined,
        }

        print(f"\n=== {name}  baseline sharpe={_fmt(baseline['sharpe'])} "
              f"maxDD={_fmt(baseline['max_dd'])} keep={baseline['keep']} ===", flush=True)
        print(f"  枚举 {stats['enumerated']} 过护栏 {stats['passed']} "
              f"(拒keep {stats['rejected_keep']} / 拒maxDD {stats['rejected_maxdd']})")
        for c in combos[:TOP_K]:
            m = c["metrics"]
            tag = "†boundary" if c["has_boundary"] else "   plateau"
            print(f"  {'×'.join(c['subset']):28s} {tag:11s} sharpe={_fmt(m['sharpe'])} "
                  f"maxDD={_fmt(m['max_dd'])} keep={m['keep']} t_nw={_fmt(m['t_nw'],3)}")
        for r in refined:
            b, a = r["before"], r["after"]
            if (a.get("sharpe") is not None and b.get("sharpe") is not None
                    and (abs(a["sharpe"] - b["sharpe"]) > 1e-4
                         or abs(a.get("max_dd", 0) - b.get("max_dd", 0)) > 1e-4)):
                print(f"    调后 {'×'.join(r['subset'])}: "
                      f"{_fmt(b['sharpe'])}→{_fmt(a['sharpe'])} / "
                      f"maxDD {_fmt(b['max_dd'])}→{_fmt(a['max_dd'])}")
        _dump(out)
        gc.collect()

    _append_report(out)
    print(f"\n完成 → {JSON_OUT} + {REPORT}", flush=True)


def _dump(out):
    with open(JSON_OUT, "w", encoding="utf-8") as fp:
        json.dump(out, fp, ensure_ascii=False, indent=2, default=str)


def _append_report(out):
    lines = ["", "", "## 已证伪因子 2路+3路 组合搜索(补满, {})".format(out["asof"]), ""]
    lines.append("把 5 观察因子之外的全部 23 个已证伪(死)因子补上同一套组合搜索: 回测 → 12 干预单扫 "
                 "tune → 2/3路枚举 → 三护栏 → 坐标下降。方向=各因子 description 声明的原始 alpha 假设。")
    lines.append("")
    lines.append("**结论预期(放大器非发生器 iron law)**: 死因子原始 net≈0 均值噪声, 仓位权重型干预 ∈[0,2] "
                 "只能放大/切时段, 不能凭空造 alpha; 任何 2/3路组合「看似复活」只可能是 regime 集中 "
                 "(keep 缩到 1/3 以下 + †boundary)。下面逐因子核实。")
    lines.append("")
    for name in DEAD_FACTORS:
        d = out["factors"][name]
        if "error" in d:
            lines.append(f"### {name}: {d['error']}")
            lines.append("")
            continue
        lines.append(f"### {name}(baseline sharpe={_fmt(d['baseline']['sharpe'])} "
                     f"maxDD={_fmt(d['baseline']['max_dd'])})")
        lines.append("")
        s = d["stats"]
        lines.append(f"枚举 {s['enumerated']} → 过护栏 {s['passed']} "
                     f"(拒keep {s['rejected_keep']} / 拒maxDD {s['rejected_maxdd']})。")
        lines.append("")
        lines.append("| # | 子集 | sharpe | t_nw | net | maxDD | keep | 调后 sharpe/maxDD |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for i, r in enumerate(d["refined"], 1):
            m = r["before"]
            tag = "†" if r["has_boundary"] else ""
            a = r["after"]
            lines.append(f"| {i} | {'×'.join(r['subset'])}{tag} "
                         f"| {_fmt(m['sharpe'])} | {_fmt(m['t_nw'],3)} | {_fmt(m['net'],6)} "
                         f"| {_fmt(m['max_dd'])} | {m['keep']} "
                         f"| {_fmt(a['sharpe'])}/{_fmt(a['max_dd'])} |")
        lines.append("")
    with open(REPORT, "a", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


if __name__ == "__main__":
    main()
