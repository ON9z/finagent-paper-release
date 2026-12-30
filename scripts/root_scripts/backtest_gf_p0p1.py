"""09-03 广发 P0/P1 回测: 资金流突变 + 聪明钱×分析师交互。

P0 = 翻转 FinAgent 自己的证伪(见 finagent-moneyflow-factor-dead: 资金流水平=追高马甲):
  1) moneyflow_surge(突变 z-score, 新因子) — 广发口径「突变」而非「水平」
  2) main_net_flow / super_large_flow direction='low' — 拥挤反转的对面(做多净流出)
P1 = 广发「聪明钱×分析师」: smart_analyst(新因子, 机构×分析师双确认) vs dt_inst_net 单因子基线

用法: python backtest_gf_p0p1.py
"""
import sys
import time

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester

# (label, factor, params, direction, note)
TESTS = [
    ("surge_h",       "moneyflow_surge",  {"days": 20}, "high", "P0 突变做多"),
    ("surge_l",       "moneyflow_surge",  {"days": 20}, "low",  "P0 突变反转"),
    ("mflow_low",     "main_net_flow",    {"days": 5},  "low",  "P0 水平翻转(做多净流出)"),
    ("superlow",      "super_large_flow", {"days": 5},  "low",  "P0 超大单翻转"),
    ("smart_ana",     "smart_analyst",    {"days": 10}, "high", "P1 双确认"),
    ("dt_inst_net",   "dt_inst_net",      {"days": 10}, "high", "P1 基线(最强单因子)"),
]
HORIZONS = [5, 10, 20]


def _f(v, nd=4):
    return "NA" if v is None else round(float(v), nd)


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=20)
    d = bt._data()["df"]
    print(f"== 数据载入 {time.time()-t0:.0f}s | 行 {len(d)} | "
          f"{d['date'].min()} ~ {d['date'].max()} ==", flush=True)

    print(f"\n{'test':10s} {'note':12s} {'dir':4s} {'h':>2s} {'毛超额':>8s} {'净超额':>8s} "
          f"{'t':>6s} {'cov':>6s} {'sfc':>5s} {'perm':>5s} {'verdict':>6s}  gates", flush=True)
    for label, factor, params, direction, note in TESTS:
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
                print(f"{label:10s} {note:12s} {direction:4s} {h:>2d} {_f(ex):>8} "
                      f"{_f(net):>8} {_f(tt,2):>6} {_f(cov,3):>6} {_f(sfc,2):>5} "
                      f"{_f(pv,3):>5} {verdict:>6s}  {fg}", flush=True)
            except Exception as e:
                print(f"{label:10s} {note:12s} {direction:4s} {h:>2d} "
                      f"异常 {type(e).__name__}: {str(e)[:90]}", flush=True)
    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
