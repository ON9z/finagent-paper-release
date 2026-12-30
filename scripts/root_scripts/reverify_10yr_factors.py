"""09-02 重验 4 个活因子在 10 年窗口(2016-2026)的稳健性。

背景: 用户指令「所有数据回补10年」, 6 个数据域已扩到 2016(见 AVAILABLE_SINCE)。
此处重验 4 个已 PASS 的活因子, 确认 10 年(而非之前 2-4 年)下结论是否仍成立。
"""
import sys, time
sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester

LIVE = [
    ("dt_inst_net",   {"days": 10}, "high"),  # 机构席位净买入(新家族#1)
    ("analyst_upside", {},          "high"),  # 研报目标价上行空间
    ("revenue_growth", {},          "high"),  # 营收增速(慢因子)
    ("size",          {},           "low"),   # 小市值(最强但β非α)
]
HORIZONS = [5, 10, 20]


def _f(v, nd=4):
    return "NA" if v is None else round(float(v), nd)


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    d = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(d)} | "
          f"日期 {d['date'].min()} ~ {d['date'].max()} ==", flush=True)

    print("\n== 10 年重验 (每因子 h=5/10/20) ==", flush=True)
    print(f"{'factor':14s} {'dir':4s} {'h':>2s} {'毛超额':>8s} {'净超额':>8s} {'t':>6s} "
          f"{'cov':>6s} {'sfc':>5s} {'perm':>5s} {'verdict':>6s}  failed_gates", flush=True)
    for factor, params, direction in LIVE:
        for h in HORIZONS:
            try:
                res = bt.backtest(factor, params, direction=direction, horizon=h)
                te = res.get("test", {}) or {}
                fu = res.get("full", {}) or {}
                st = res.get("stability", {}) or {}
                vd = res.get("verdict", {}) or {}
                ex = te.get("excess_per_horizon")
                net = te.get("excess_net_per_horizon")
                tt = te.get("excess_t")
                cov = fu.get("coverage")
                sfc = st.get("sign_consistent_frac")
                pv = res.get("p_value_permuted")
                verdict = vd.get("verdict", "?")
                fg = ", ".join(str(g) for g in vd.get("failed_gates", [])[:3])
                print(f"{factor:14s} {direction:4s} {h:>2d} {_f(ex):>8} {_f(net):>8} "
                      f"{_f(tt,2):>6} {_f(cov,3):>6} {_f(sfc,2):>5} {_f(pv,3):>5} "
                      f"{verdict:>6s}  {fg}", flush=True)
            except Exception as e:
                print(f"{factor:14s} {direction:4s} {h:>2d} 异常 {type(e).__name__}: {e}", flush=True)
    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
