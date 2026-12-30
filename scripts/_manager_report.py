"""B 原型: dt_inst_net 基金经理级报告 —— 对标 广发金融.jpg(沪深300指数增强策略报告)。

把**已有能力**组装成一个诚实、可复制的单因子报告(不是新造指标, 是把 _static_metrics 的
IC/ICIR/覆盖率、excess_net 的净动态成本、_summ 的 skew/kurt/n_eff、backtest_overfit 的
PBO/CPCV 从"各自为政"接成"一张报告"):

  1. 因子身份证(月度换仓.jpg 那一层): 覆盖率/广度/IC均值/ICIR/胜率/skew/kurt/NW t/PBO(OOS)。
  2. 超额绩效 7 列(广发金融.jpg 那一层): 总收益/年化/最大回撤/年化波动/信息比率/夏普/收益回撤比,
     全期 + 分年(诚实披露坏年)。
  3. 干预对比: ma_filter(趋势闸) 叠加 vs 裸因子基线 —— 看"调参"到底加不加分(净成本后)。
  4. 诚实口径声明: 成本口径、短腿摩擦、无行业/市值/个股偏离约束(→ maxDD 不可与参考 -3.49% 直接比)。

关键正确性: excess_net 是**逐日重叠**的 h=20 日窗口前向超额, 直接年化会低估波动。这里先降到
非重叠(h 日一次调仓, ≈monthly, 与参考"monthly 调仓"同口径)再年化: 年化 = (1+总)^(1/年数)-1,
年化波动 = std*sqrt(252/h), IR = mean/std*sqrt(252/h)。maxDD 在非重叠 NAV 上算。

读 _rawseries_*.npz 缓存(不回测), 内存 ~100MB。只读不写任何账本/不改交易。

用法: python scripts/_manager_report.py [dt_inst_net]
"""
from __future__ import annotations

import json
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import param_tuner as pt
from src.agent.backtest_overfit import pbo_single

H = 20
FACTOR = "dt_inst_net"
DIRECTION = "high"
OUT_MD = "docs/dt_inst_net-manager-report.md"
OUT_PNG = "scripts/_manager_report.png"

# 干预对比用到的趋势闸参数(取自 09-07/08 调参结论 ma_filter≈115; kelly 只缩放不改变 sharpe, 单列声明)
MA_FILTER = 115


def _annual_metrics(nv: np.ndarray, per_year: float) -> dict:
    """非重叠 h 日净超额 → 年化 7 列指标。nv 已去 NaN。"""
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
    win = float((nv > 0).mean())
    return {"total": total, "ann": ann, "maxdd": maxdd, "vol": ann_vol,
            "ir": ir, "sharpe": ir, "calmar": calmar, "win": win, "n": len(nv)}


def _fmt(x, is_pct=False, nd=2):
    if x is None:
        return "  —  "
    if is_pct:
        return f"{x*100:.{nd}f}%"
    return f"{x:.{nd}f}"


def main():
    factor = sys.argv[1] if len(sys.argv) > 1 else FACTOR
    net, dates, market, static = pt._backtest_factor(factor, DIRECTION, H)
    if len(net) == 0:
        print("无样本"); return
    if not dates.is_monotonic_increasing:
        idx = np.argsort(dates.values)
        net, dates = net[idx], dates[idx]

    per_year = H / 252.0  # 每个非重叠 h 日窗口占一年的比例

    # ── 非重叠降采样(≈monthly 调仓) ──
    nv = net[::H]
    nv_dates = dates[::H]
    m_full = _annual_metrics(nv, per_year)

    # ── 分年 ──
    years = pd.Series(nv_dates).dt.year.values
    yr_rows = {}
    for y in sorted(set(years)):
        yr_rows[int(y)] = _annual_metrics(nv[years == y], per_year)

    # ── 因子身份证(静态 + 矩 + 显著性 + OOS) ──
    ic_mean = static.get("ic_mean")
    ic_ir = static.get("ic_ir")
    cov_mean = static.get("coverage_mean")
    breadth = static.get("breadth_mean")
    # skew/kurt 从非重叠净超额(独立观测)算
    z = (nv - nv.mean()) / nv.std(ddof=1)
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4))
    dyn = pt._metrics(net, H)  # NW t / sharpe / maxDD(全序列口径, 与调参一致)
    pbo = pbo_single(nv, n_blocks=6, n_test_blocks=2)

    # ── 干预对比: ma_filter 趋势闸(0/1) 叠加 vs 裸基线 ──
    inp = pt._prep_inputs(net, dates, market)
    w_ma = pt._weight("ma_filter", MA_FILTER, inp)
    base_m = pt._eval(net, np.ones(len(net)), H)
    ma_m = pt._eval(net, w_ma, H)

    # ═══ 打印 ═══
    print(f"\n=== {factor} 基金经理级报告  (h={H}, asof={date.today().isoformat()}) ===")
    print("\n【因子身份证】(月度换仓.jpg 层)")
    print(f"  覆盖率均值={cov_mean}  广度(持股数)均值={breadth}  IC均值={ic_mean}  ICIR={ic_ir}")
    print(f"  skew={skew:+.3f}  kurt={kurt:.2f}  NW-t(全序列)={dyn['t_nw']}  "
          f"PBO(CPCV OOS过拟合概率)={pbo['pbo'] if pbo else '—'}  "
          f"OOS均值={pbo['oos_mean_excess'] if pbo else '—'}  "
          f"OOS正占比={pbo['oos_pos_frac'] if pbo else '—'}")

    print("\n【超额绩效 7 列】(广发金融.jpg 层; 净动态成本, 非重叠≈monthly)")
    cols = ["总收益", "年化收益率", "最大回撤率", "年化波动率", "信息比率", "夏普比率", "收益回撤比"]
    print("日期".ljust(12) + "".join(f"{c:>12}" for c in cols))
    for y, m in [("全期", m_full)] + [(str(k), v) for k, v in sorted(yr_rows.items())]:
        line = y.ljust(12)
        line += f"{_fmt(m.get('total'), True):>12}"
        line += f"{_fmt(m.get('ann'), True):>12}"
        line += f"{_fmt(m.get('maxdd'), True):>12}"
        line += f"{_fmt(m.get('vol'), True):>12}"
        line += f"{_fmt(m.get('ir')):>12}"
        line += f"{_fmt(m.get('sharpe')):>12}"
        line += f"{_fmt(m.get('calmar')):>12}"
        print(line)

    print("\n【干预对比】(净成本后, ma_filter 趋势闸 vs 裸因子)")
    print(f"  {'配置':<20} {'sharpe':>8} {'maxDD':>8} {'keep':>8} {'t_nw':>8}")
    print(f"  {'裸因子(w=1)':<20} {base_m['sharpe']:>8} {base_m['max_dd']:>8.3f} "
          f"{base_m['keep']:>8.3f} {base_m['t_nw']:>8}")
    print(f"  {f'ma_filter({MA_FILTER})':<20} {ma_m['sharpe']:>8} {ma_m['max_dd']:>8.3f} "
          f"{ma_m['keep']:>8.3f} {ma_m['t_nw']:>8}")

    # ═══ 写 markdown ═══
    lines = [f"# {factor} 基金经理级报告（对标 广发金融.jpg）", "",
             f"- 口径：`excess_net = (top10% − 全市场等权) − 动态成本`，h={H} 日非重叠调仓（≈monthly）",
             f"- asof：{date.today().isoformat()}；数据起点由 factor_library 的 available_since 决定",
             "", "## 一、因子身份证（月度换仓.jpg 层）", "",
             f"| 覆盖率 | 广度 | IC均值 | ICIR | skew | kurt | NW-t | PBO(OOS) | OOS正占比 |",
             f"|---|---|---|---|---|---|---|---|---|",
             f"| {cov_mean} | {breadth} | {ic_mean} | {ic_ir} | {skew:+.3f} | {kurt:.2f} | "
             f"{dyn['t_nw']} | {pbo['pbo'] if pbo else '—'} | "
             f"{pbo['oos_pos_frac'] if pbo else '—'} |",
             "", "## 二、超额绩效 7 列（广发金融.jpg 层；净动态成本）", "",
             "| 日期 | 总收益 | 年化收益率 | 最大回撤率 | 年化波动率 | 信息比率 | 夏普比率 | 收益回撤比 |",
             "|---|---|---|---|---|---|---|---|"]
    for y, m in [("全期", m_full)] + [(str(k), v) for k, v in sorted(yr_rows.items())]:
        lines.append(f"| {y} | {_fmt(m.get('total'), True)} | {_fmt(m.get('ann'), True)} | "
                     f"{_fmt(m.get('maxdd'), True)} | {_fmt(m.get('vol'), True)} | "
                     f"{_fmt(m.get('ir'))} | {_fmt(m.get('sharpe'))} | {_fmt(m.get('calmar'))} |")
    lines += ["", "## 三、干预对比（净成本后）", "",
              "| 配置 | sharpe | maxDD | keep | t_nw |",
              "|---|---|---|---|---|",
              f"| 裸因子(w=1) | {base_m['sharpe']} | {base_m['max_dd']:.3f} | {base_m['keep']:.3f} | {base_m['t_nw']} |",
              f"| ma_filter({MA_FILTER}) | {ma_m['sharpe']} | {ma_m['max_dd']:.3f} | {ma_m['keep']:.3f} | {ma_m['t_nw']} |",
              "", "## 四、诚实口径声明（与参考图的差异，不可直接比）", "",
              "1. **成本**：动态成本 BASE 0.001(单边≈0.1%) + 流动性分层，封顶 0.0075；参考图是**双边 0.003(单边 0.0015)**。我略乐观。",
              "2. **短腿摩擦**：`excess_net` 的做空腿（全市场等权基准）假设零摩擦；真实做空全市场需股指期货，有基差成本未计。参考图是纯多头，无此问题。",
              "3. **风险约束**：本报告**无**行业/市值/个股偏离约束，是 top10% 多空裸超额，maxDD 不可与参考 -3.49% 直接比。参考图的 -3.49% 是四道约束压出来的。",
              "4. **IR=夏普**：对多空超额，超额即收益（无无风险利率差），故 IR 与夏普数值重合。参考图区分两者因其为多头指数增强。",
              "5. **kelly 未列入对比**：kelly 是杠杆旋钮（sharpe 尺度不变），只缩放 maxDD 不改 sharpe，见 09-07 kelly-unstable 结论。",
              ""]
    with open(OUT_MD, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print(f"\n完成 → {OUT_MD}")

    # ═══ 画图: 三条线(指增/沪深300/超额) ═══
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    nav_excess = np.cumprod(1.0 + nv)
    mkt = market.reindex(nv_dates, method="ffill").values
    mkt = mkt / mkt[0]
    nav_enh = mkt * nav_excess
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(nv_dates, nav_enh, label="指增(dt_inst_net 叠加)", color="tab:blue", lw=1.8)
    ax.plot(nv_dates, mkt, label="沪深300", color="gray", lw=1.2)
    ax.plot(nv_dates, nav_excess, label="超额(右轴)", color="tab:green", lw=1.4)
    ax.set_title(f"{factor} 指数增强净值（净动态成本，h={H} 日非重叠调仓）")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(OUT_PNG, dpi=110, bbox_inches="tight")
    print(f"完成 → {OUT_PNG}")


if __name__ == "__main__":
    main()
