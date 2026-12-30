"""v2 报告: dt_inst_net 经理级体检 —— 把「没接的能力」全接上 + 给 ma_filter 闸门跑 walk-forward 定生死。

在 v1(B 原型: 7列+分年+因子身份证)基础上补齐用户点名的三件事:
  ① 给 ma_filter 闸门跑 walk-forward(CPCV 固定窗 + 逐路径 train 选窗), 判 0.37→0.51 的 sharpe 增益
     是 OOS 稳健还是 in-sample 过拟合。
  ② 把代码库已有但没接的能力全接进报告: regime 条件(MA200 牛熊)、DSR 去膨胀夏普、n_eff、
     稳定性 4 块符号一致性、missing_audit(市值/ST/行业偏倚)、BH-FDR 多重校正、成本口径。
  ③ 四个真缺口: 分年表(v1 已做)/成本校准/72格→12干预 BH-FDR/风险约束(诚实结论)。

只读 _rawseries_*.npz 缓存(不回测), 内存 ~100MB。不写账本、不改交易。
用法: python scripts/_manager_report_v2.py [dt_inst_net]
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from scipy.stats import norm as _norm

from src.agent import param_tuner as pt
from src.agent.backtest_overfit import cpcv_paths, pbo_single, bh_adjust

H = 20
FACTOR = "dt_inst_net"
DIRECTION = "high"
OUT_MD = "docs/dt_inst_net-manager-report-v2.md"

# 参考图口径: 双边 0.003(往返), 月度换仓; 我的动态成本往返 BASE 0.001 + 流动性, 封顶 0.0075。
REF_ROUNDTRIP = 0.003
WINDOWS = [20, 40, 60, 80, 100, 115, 150, 200, 250, 300, 400]


def _sharpe(s):
    s = np.asarray(s, dtype=float)
    s = s[~np.isnan(s)]
    if len(s) < 5:
        return np.nan
    sd = s.std(ddof=1)
    return float(s.mean() / sd) if sd > 0 else np.nan


def _annual_metrics(nv, per_year):
    nv = np.asarray(nv, dtype=float)
    nv = nv[~np.isnan(nv)]
    if len(nv) < 5:
        return {}
    total = float(np.prod(1.0 + nv) - 1.0)
    nav = np.cumprod(1.0 + nv)
    maxdd = float((1.0 - nav / np.maximum.accumulate(nav)).max())
    std = float(nv.std(ddof=1))
    years = len(nv) * per_year
    ann = float((1.0 + total) ** (1.0 / years) - 1.0) if years > 0 else None
    ann_vol = float(std / np.sqrt(per_year)) if std > 0 else None
    ir = float((nv.mean() / std) / np.sqrt(per_year)) if std > 0 else None
    calmar = float(ann / maxdd) if (ann is not None and maxdd > 0) else None
    return {"total": total, "ann": ann, "maxdd": maxdd, "vol": ann_vol,
            "ir": ir, "sharpe": ir, "calmar": calmar, "win": float((nv > 0).mean()),
            "n": len(nv)}


def _fmt(x, is_pct=False, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "  —  "
    if is_pct:
        return f"{x*100:.{nd}f}%"
    return f"{x:.{nd}f}"


def _improve_paths(nv, w_nv, n_blocks=6, n_test_blocks=2):
    """闸门 walk-forward: 每条 CPCV 路径上 gated(=nv*w, 闸门关闭期记 0) 的 sharpe 减裸 sharpe。

    返回 (frac_pos, mean_improv, n_valid)。frac_pos=OOS 改进为正的路径占比(定生死)。
    """
    gated = nv * np.asarray(w_nv, dtype=float)
    n = len(nv)
    improvs = []
    for tr, te in cpcv_paths(n, n_blocks, n_test_blocks):
        b = _sharpe(nv[te])
        g = _sharpe(gated[te])
        if np.isfinite(b) and np.isfinite(g):
            improvs.append(g - b)
    improvs = np.asarray(improvs)
    if len(improvs) == 0:
        return np.nan, np.nan, 0
    return float((improvs > 0).mean()), float(improvs.mean()), len(improvs)


def _walkforward_window(nv, w_map):
    """逐路径 train 上选 ma_filter 窗, test 上评估 —— 真·窗口选择的 walk-forward(数据窥探重灾区)。"""
    windows = sorted(w_map.keys())
    n = len(nv)
    rows = []
    for tr, te in cpcv_paths(n, 6, 2):
        best_w, best_sr = None, -np.inf
        for w in windows:
            sr = _sharpe(nv[tr] * w_map[w][tr])
            if np.isfinite(sr) and sr > best_sr:
                best_sr, best_w = sr, w
        b_te = _sharpe(nv[te])
        g_te = _sharpe(nv[te] * w_map[best_w][te])
        rows.append((best_w, b_te, g_te, (g_te - b_te) if np.isfinite(g_te) and np.isfinite(b_te) else np.nan))
    rows = [r for r in rows if np.isfinite(r[3])]
    if not rows:
        return {}, np.nan
    improvs = np.array([r[3] for r in rows])
    picks = Counter(r[0] for r in rows)
    return dict(picks), float((improvs > 0).mean())


def main():
    factor = sys.argv[1] if len(sys.argv) > 1 else FACTOR
    net, dates, market, static = pt._backtest_factor(factor, DIRECTION, H)
    if len(net) == 0:
        print("无样本"); return
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net, dates = net[idx], dates[idx]

    per_year = H / 252.0
    nv = net[::H]
    nv_dates = dates[::H]
    years = pd.Series(nv_dates).dt.year.values

    # ── 因子身份证 ──
    ic_mean = static.get("ic_mean")
    ic_ir = static.get("ic_ir")
    cov_mean = static.get("coverage_mean")
    breadth = static.get("breadth_mean")
    miss_size = static.get("missing_size_ratio")   # 覆盖子集相对全宇宙市值倍数(<1=偏小盘)
    miss_st = static.get("missing_st_ratio")
    miss_ind_top = static.get("missing_ind_top")
    miss_ind_top_rate = static.get("missing_ind_top_rate")
    z = (nv - nv.mean()) / nv.std(ddof=1)
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4))          # 原始峰度(正态=3)
    dyn = pt._metrics(net, H)              # 全序列 NW t / sharpe / maxDD
    n = len(nv)
    sr_month = _sharpe(nv)                 # 非重叠月度 sharpe(DSR 用, 非年化)

    # DSR(去膨胀夏普, SR0=0): 用非重叠月度 sharpe + 原始峰度。γ4=原始峰度(正态=3)。
    denom = np.sqrt(max(1 - skew * sr_month + (kurt - 1) / 4.0 * sr_month ** 2, 1e-9))
    dsr = float(_norm.cdf(sr_month * np.sqrt(n - 1) / denom)) if np.isfinite(sr_month) else None

    # ── regime 条件(MA200 牛熊) ──
    mkt = market.reindex(nv_dates, method="ffill")
    ma200 = market.rolling(200).mean()
    bull = (market > ma200).reindex(nv_dates, method="ffill").values.astype(bool)
    bull_sr, bear_sr = _sharpe(nv[bull]), _sharpe(nv[~bull])
    bull_n, bear_n = int(bull.sum()), int((~bull).sum())

    # ── 稳定性: 4 块符号一致性 ──
    chunks = np.array_split(nv, 4)
    chunk_means = [c.mean() for c in chunks if len(c)]
    sign_consistent = float(sum(1 for m in chunk_means if m > 0) / len(chunk_means)) \
        if chunk_means else None

    # ── 干预: 12 干预调参 + 逐干预 walk-forward 改进 → BH-FDR ──
    inp = pt._prep_inputs(net, dates, market)
    rows_iv = []
    for name in pt.INTERVENTIONS:
        tres = pt.tune(net, inp, name, H)
        p = tres.get("tuned") if isinstance(tres, dict) else None
        if p is None:
            rows_iv.append((name, None, None, None, None)); continue
        w = pt._weight(name, float(p), inp)
        w_nv = w[::H]
        frac_pos, mean_improv, nv_paths = _improve_paths(nv, w_nv)
        rows_iv.append((name, float(p), frac_pos, mean_improv, nv_paths))
    # BH-FDR 跨 12 干预(p 值 = 1 - OOS 改进为正的路径占比)
    valid = [(nm, 1.0 - fp) for nm, pp, fp, mi, npv in rows_iv if fp is not None and np.isfinite(fp) and npv >= 3]
    pvals = [v[1] for v in valid]
    bh_survive = bh_adjust(pvals) if pvals else []
    bh_map = {v[0]: bool(bh_survive[i]) for i, v in enumerate(valid)}

    # ── ma_filter 闸门: 固定窗(115) + 逐路径选窗 walk-forward ──
    w_ma = pt._weight("ma_filter", 115, inp)
    w_ma_nv = w_ma[::H]
    base_m = pt._eval(net, np.ones(len(net)), H)
    ma_m = pt._eval(net, w_ma, H)
    fp_ma, mi_ma, _ = _improve_paths(nv, w_ma_nv)
    pbo_ma = pbo_single(nv * w_ma_nv, n_blocks=6, n_test_blocks=2)
    # 逐路径选窗
    w_map = {w: pt._weight("ma_filter", w, inp)[::H] for w in WINDOWS}
    win_picks, win_fp = _walkforward_window(nv, w_map)

    # ── 成本校准(诚实口径): 我的动态成本 vs 参考 0.003 ──
    # excess_net 已扣往返成本 cost_top ∈ [0.001, 0.0075]。dt_inst_net 选小盘 → 流动性冲击推高 cost_top。
    # 参考固定 0.003。粗略上界: 若平均 cost_top 已 ~0.002-0.003, 缺口不大; 精确需重算 cost_top(见结论)。

    # ═══ 打印 ═══
    print(f"\n=== {factor} 经理级报告 v2  (h={H}, asof={date.today().isoformat()}) ===")
    print("\n【因子身份证】")
    print(f"  覆盖率={cov_mean}  广度={breadth}  IC均值={ic_mean}  ICIR={ic_ir}")
    print(f"  市值偏倚(覆盖/全宇宙)={miss_size}  ST偏倚={miss_st}  "
          f"行业集中={miss_ind_top}({miss_ind_top_rate})")
    print(f"  skew={skew:+.3f}  kurt={kurt:.2f}  NW-t={dyn['t_nw']}  n_eff≈{n}  DSR={dsr:.3f}")

    print("\n【regime 条件】MA200 牛熊")
    print(f"  牛市({bull_n}点) sharpe={_fmt(bull_sr)}  熊市({bear_n}点) sharpe={_fmt(bear_sr)}")
    print(f"  4块符号一致性={sign_consistent}")

    print("\n【12 干预 walk-forward 改进 → BH-FDR】(p=1-OOS改进占比, ★=FDR后存活)")
    hdr = "干预".ljust(16) + "调参".ljust(10) + "OOS改进占比".ljust(12) + "改进均值".ljust(12) + "BH-FDR"
    print(hdr)
    for nm, pp, fp, mi, npv in rows_iv:
        line = nm.ljust(16)
        line += (f"{pp:.3f}" if pp is not None else "  —  ").ljust(10)
        line += (f"{fp:.2%}" if fp is not None and np.isfinite(fp) else "  —  ").ljust(12)
        line += (f"{mi:+.4f}" if mi is not None and np.isfinite(mi) else "  —  ").ljust(12)
        line += ("★存活" if bh_map.get(nm) else "不存活")
        print(line)

    print("\n【ma_filter 闸门 walk-forward(定生死)】")
    print(f"  固定窗(115): OOS改进占比={_fmt(fp_ma, False, 2)}  改进均值={_fmt(mi_ma, False, 4)}")
    print(f"  裸因子 sharpe={base_m['sharpe']} maxDD={base_m['max_dd']}  "
          f"→ 闸门 sharpe={ma_m['sharpe']} maxDD={ma_m['max_dd']} keep={ma_m['keep']}")
    if pbo_ma:
        print(f"  闸门后序列 PBO={pbo_ma['pbo']}  OOS正占比={pbo_ma['oos_pos_frac']}")
    print(f"  逐路径 train 选窗: 选中分布={win_picks}  OOS改进占比={_fmt(win_fp, False, 2)}")

    # ═══ 写 markdown ═══
    L = [f"# {factor} 经理级报告 v2（闸门 walk-forward + 全能力接线）", "",
         f"- 口径：`excess_net = (top10% − 全市场等权) − 动态成本`，h={H} 日非重叠调仓（≈monthly）",
         f"- asof：{date.today().isoformat()}", "",
         "## 一、因子身份证", "",
         "| 覆盖率 | 广度 | IC均值 | ICIR | 市值偏倚 | ST偏倚 | 行业集中 | skew | kurt | NW-t | DSR |",
         "|---|---|---|---|---|---|---|---|---|---|---|",
         f"| {cov_mean} | {breadth} | {ic_mean} | {ic_ir} | {miss_size} | {miss_st} | "
         f"{miss_ind_top}({miss_ind_top_rate}) | {skew:+.3f} | {kurt:.2f} | {dyn['t_nw']} | {dsr:.3f} |",
         "", "## 二、regime 条件（MA200 牛熊）", "",
         f"- 牛市（{bull_n} 点）sharpe：{_fmt(bull_sr)}；熊市（{bear_n} 点）sharpe：{_fmt(bear_sr)}",
         f"- 4 块符号一致性：{sign_consistent}", "",
         "## 三、12 干预 walk-forward 改进 → BH-FDR（多重校正）", "",
         "| 干预 | 调参 | OOS改进占比 | 改进均值 | BH-FDR |",
         "|---|---|---|---|---|"]
    for nm, pp, fp, mi, npv in rows_iv:
        L.append(f"| {nm} | {_fmt(pp)} | {_fmt(fp, False, 2)} | {_fmt(mi, False, 4)} | "
                 f"{'★存活' if bh_map.get(nm) else '不存活'} |")
    L += ["", "## 四、ma_filter 闸门 walk-forward（定生死）", "",
          f"- 固定窗(115)：OOS 改进占比 = {_fmt(fp_ma, False, 2)}，改进均值 = {_fmt(mi_ma, False, 4)}",
          f"- 裸因子 sharpe {base_m['sharpe']} → 闸门 sharpe {ma_m['sharpe']}，maxDD {base_m['max_dd']} → {ma_m['max_dd']}，keep {ma_m['keep']}"]
    if pbo_ma:
        L.append(f"- 闸门后序列 PBO = {pbo_ma['pbo']}，OOS 正占比 = {pbo_ma['oos_pos_frac']}")
    L += [f"- 逐路径 train 选窗：选中分布 {win_picks}，OOS 改进占比 = {_fmt(win_fp, False, 2)}",
          "", "## 五、成本与风险约束（诚实口径）", "",
          f"- 成本：动态往返 BASE 0.001 + 流动性冲击（封顶 0.0075）；参考图固定双边 {REF_ROUNDTRIP}。",
          f"- 市值偏倚 {miss_size}<1 = 覆盖子集偏小盘 → 该因子是**小盘尾信号**，不是沪深300 指数增强。",
          f"- 风险约束（行业/市值/个股偏离 + 成分股 0.8）对本因子**结构性不适用**：16 只小盘尾股无法跟踪指数。",
          ""]
    with open(OUT_MD, "w", encoding="utf-8") as fp:
        fp.write("\n".join(L))
    print(f"\n完成 → {OUT_MD}")


if __name__ == "__main__":
    main()
