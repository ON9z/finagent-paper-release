"""09-02 多因子组合验证 — 回答用户「组合验证 vs 单因子」。

实测 3 个活因子(dt_inst_net/analyst_upside/size)两两+三三组合在 10 年窗口的:
  - 联合覆盖(组合因子非空占比)
  - vs_best_single 增量(组合是否优于最强单因子)
核心疑问: compute_composite 用 sum(zscore), NaN 传播 → 稀疏因子组合=联合交集, 是否退化成空。

用法: python test_composite.py
"""
import sys, time
sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester


def main():
    t0 = time.time()
    bt = FactorBacktester(horizon=10)
    print(f"数据载入 {time.time()-t0:.0f}s", flush=True)

    # 分量定义 (weight: +1=做多高值, -1=做多低值)
    dt = {"factor": "dt_inst_net", "params": {"days": 10}}     # 机构席位净买(做多)
    an = {"factor": "analyst_upside", "params": {}}            # 研报目标价(做多)
    sz = {"factor": "size", "params": {}}                      # 小市值(做多低值→-1)

    combos = [
        ("dt_inst_net + analyst_upside", [dt, an], [1, 1], 10),
        ("dt_inst_net + analyst_upside + size", [dt, an, sz], [1, 1, -1], 20),
        ("analyst_upside + size", [an, sz], [1, -1], 20),
    ]

    print(f"\n{'组合':38s} {'h':>2s} {'联合覆盖':>8s} {'组合净超额':>10s} "
          f"{'最强单因子净超额':>14s} {'增量':>8s}", flush=True)
    for name, comps, ws, h in combos:
        try:
            res = bt.backtest_composite(comps, ws, direction="high", selection=0.10, horizon=h)
            fu = res.get("full", {}) or {}
            te = res.get("test", {}) or {}
            vs = res.get("vs_best_single", {}) or {}
            cov = fu.get("coverage")
            net = te.get("excess_net_per_horizon")
            best_net = vs.get("best_single_net")
            incr = vs.get("increment")
            print(f"{name:38s} {h:>2d} {cov*100 if cov else 0:>7.2f}% "
                  f"{net:>+10.4f} {best_net:>+14.4f} {incr:>+8.4f}", flush=True)
        except Exception as e:
            print(f"{name:38s} 异常 {type(e).__name__}: {e}", flush=True)
    print(f"\n总耗时 {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
