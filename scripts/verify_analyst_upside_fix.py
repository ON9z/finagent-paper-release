"""功能复验: analyst_upside 复权修复(close_nom 分母)走真实 backtester 代码路径。

不写死公式, 直接调 factor_library._analyst_upside(已改成 close_nom) + _backtest_series,
确认修复后 h20 test 超额 ≈ +0.756%(combined_rerun 的 fixed 分支), 而非旧的 buggy +0.954%。

对照(combined_rerun_20260904.json fixed):
  h= 5 fixed | full +0.00082 | test +0.00108(t=2.09) | ic=0.0365 | cov=26.8%
  h=10 fixed | full +0.00214 | test +0.00319(t=4.53) | ic=0.0485 | cov=26.8%
  h=20 fixed | full +0.00427(t=7.08) | test +0.00756(t=7.37) | ic=0.0640 | cov=26.9%
"""
import sys, os, time, json

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, r"C:/Users/<USER>\finagent")
import numpy as np
import pandas as pd
from src.agent.factor_backtester import FactorBacktester
import src.agent.factor_library as fl

OUT = r"C:/Users/<USER>\finagent\scripts\verify_analyst_upside_fix.json"

t0 = time.time()
bt = FactorBacktester(horizon=5)
df = bt._data()["df"]
SINCE = fl.FACTORS["analyst_upside"]["available_since"]
fv = fl._analyst_upside(df)  # 修复后的真实代码路径(close_nom 分母)

# 确认 close_nom 已进 df 且非空
assert "close_nom" in df.columns, "close_nom 未进 df"
nn = df["close_nom"].notna().mean()
print(f"loaded {len(df)} rows in {time.time()-t0:.0f}s | close_nom 非空占比={nn:.1%}", flush=True)

out = {}
for h in [5, 10, 20]:
    r, raw, audit, contract = bt._backtest_series(df, fv, SINCE, "high", 0.10, h)
    if len(r) == 0:
        print(f"  h={h}: 无样本(覆盖为空? 说明 close_nom 全 NaN)", flush=True)
        out[f"h{h}"] = "no samples"
        continue
    summ = bt._summarize_rows(r, raw)
    fu = summ["full"]; te = summ["test"]
    rec = {
        "full_excess": round(fu.get("excess_per_horizon", 0), 5),
        "full_t": round(fu.get("excess_t", 0), 3),
        "test_excess": round(te.get("excess_per_horizon", 0), 5),
        "test_t": round(te.get("excess_t", 0), 3),
        "test_ic": round(te.get("ic_mean", 0) or 0, 5),
        "coverage": round(fu.get("coverage", 0) or 0, 4),
        "n_dates": fu.get("n_dates"),
    }
    out[f"h{h}"] = rec
    print(f"  h={h:2d} | full {rec['full_excess']:+.5f}(t={rec['full_t']:+.2f}) "
          f"| test {rec['test_excess']:+.5f}(t={rec['test_t']:+.2f}) "
          f"| ic={rec['test_ic']:+.4f} | cov={rec['coverage']:.1%} | n={rec['n_dates']}", flush=True)

# 判定: h20 test 应落在 fixed(+0.00756) 附近, 显著偏离 buggy(+0.00954)
h20 = out.get("h20", {})
if isinstance(h20, dict) and h20.get("test_excess") is not None:
    te_h20 = h20["test_excess"]
    if te_h20 < 0.0085:  # 明显低于 buggy 0.00954, 靠近 fixed 0.00756
        print(f"\n✅ PASS: h20 test {te_h20:+.5f} 与 fixed(+0.00756) 一致, 修复生效", flush=True)
    else:
        print(f"\n❌ FAIL: h20 test {te_h20:+.5f} 仍接近 buggy(+0.00954), 修复未生效!", flush=True)
else:
    print("\n❌ h20 无结果, 需排查 close_nom 是否全 NaN", flush=True)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"\nsaved {OUT}", flush=True)
