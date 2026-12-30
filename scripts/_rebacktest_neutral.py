"""dt_inst_net 全量重跑: 行业/市值中性化 + permutation + 精确成本 + regime 不变性。

把 v2 报告里「没接的两个能力」补上(它们要全量重跑横截面, 不能只读 npz 缓存):
  ① 中性化(sector,size): 判「牛市 sharpe 0.48 到底是不是小盘/行业 β 伪装」。残差选股后的
     test 净超额若缩水/翻号 → 该因子是 β 不是 α。
  ② permutation 检验: 逐日乱序重排收益, 测横截面信号是否显著(独立于 NW-t 的强证据)。
  ③ 精确 cost_top: r 里已有逐日 cost_top/top_ret/bench_ret, 可算任意成本口径下的超额。
  ④ regime_invariance.check_regime_stability: 完整 MA200 牛熊 + 逐年 NW t(比 v2 的轻量版全)。

⚠️ 内存: _load_qfq 全量加载 qfq(实测 ~7.5GB), _backtest_series 内部 df.copy() 峰值 ~15GB。
     本机 free 物理内存需 ≥ 12GB 再跑; 独立子进程(nohup)跑, 别前台, OOM 只杀自己不伤交易。

只读库 + 写 scripts/_rebacktest_*.pkl/json, 不碰任何账本、不改交易。
用法: nohup python scripts/_rebacktest_neutral.py > scripts/_rebacktest_neutral.out 2>&1 &
"""
from __future__ import annotations

import gc
import json
import sys
import time
import traceback

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester, _series_t  # noqa: F401
from src.agent import factor_library as fl

FACTOR = "dt_inst_net"
DIRECTION = "high"
SELECTION = 0.10
HORIZON = 20
NEUTRALIZE = "sector,size"
REF_ROUNDTRIP = 0.003  # 参考图「双边 0.003」往返成本

OUT_R = "scripts/_rebacktest_dtinstnet_r.pkl"
OUT_JSON = "scripts/_rebacktest_dtinstnet_result.json"
OUT_MD = "docs/dt_inst_net-neutralization.md"


def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(x) for x in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is None or isinstance(o, (str, int, float, bool)):
        return o
    return str(o)


def _sharpe(s):
    s = np.asarray(s, dtype=float)
    s = s[~np.isnan(s)]
    if len(s) < 5:
        return np.nan
    sd = s.std(ddof=1)
    return float(s.mean() / sd) if sd > 0 else np.nan


def main():
    t0 = time.time()
    try:
        fb = FactorBacktester(horizon=HORIZON)
        print(f"[1/4] 加载 qfq ... (available_since={fl.FACTORS[FACTOR]['available_since']})", flush=True)
        data = fb._data()
        df = data["df"]
        print(f"      df rows={len(df)} mem={df.memory_usage(deep=True).sum()/1e9:.2f}GB "
              f"elapsed={time.time()-t0:.0f}s", flush=True)

        print("[2/4] 计算因子 + 回测(neutralize=sector,size) ...", flush=True)
        fv = fl.compute_factor(df, FACTOR)
        since = fl.FACTORS[FACTOR]["available_since"]
        r, raw, audit, contract = fb._backtest_series(
            df, fv, since, DIRECTION, SELECTION, HORIZON,
            entry_lag=1, neutralize=NEUTRALIZE)

        del df, fv, data
        gc.collect()
        print(f"      r rows={len(r)} cols={list(r.columns)} elapsed={time.time()-t0:.0f}s", flush=True)
        if len(r) == 0:
            print("无样本", flush=True)
            return

        print("[3/4] 组装最终指标(regime/PBO/permutation/verdict) ...", flush=True)
        res = fb._finalize(r, raw, {
            "factor": FACTOR, "params": {}, "direction": DIRECTION,
            "selection": SELECTION, "horizon_days": HORIZON, "available_since": since,
            "trial_index": 0, "neutralize": NEUTRALIZE,
        }, audit=audit, contract=contract)

        print("[4/4] 保存 r(pkl) + result(json) + 精确成本/中性化判决 ...", flush=True)
        r.to_pickle(OUT_R)
        r[["date", "excess", "excess_net", "excess_neutral", "excess_net_neutral",
           "cost_top", "ic", "cov", "n_sel", "top_ret", "bench_ret"]].to_csv(
            "scripts/_rebacktest_dtinstnet_r.csv", index=False)
        with open(OUT_JSON, "w", encoding="utf-8") as f:
            json.dump(_clean(res), f, ensure_ascii=False, indent=2, default=str)

        # ── 精确成本 + 中性化判决(用 r 直接算, 不再重跑) ──
        split = int(len(r) * 0.6)
        ct_mean, ct_max = float(r["cost_top"].mean()), float(r["cost_top"].max())
        # 参考口径 0.003 双边: 超额(任何成本口径) = (top_ret - cost) - bench_ret
        r["excess_net_ref"] = (r["top_ret"] - REF_ROUNDTRIP) - r["bench_ret"]
        r_te = r.iloc[split:]
        excess_net_te = r_te["excess_net"].values
        excess_net_ref_te = r_te["excess_net_ref"].values
        # 中性化选股若某日 <5 只会置 NaN(该日不报中性化超额), 去 NaN 再算 t/均值
        neu_raw = r_te["excess_net_neutral"].values
        excess_net_neu_te = neu_raw[~np.isnan(neu_raw)]
        n_neu = len(excess_net_neu_te)
        t_net, _ = _series_t(excess_net_te, HORIZON)
        t_ref, _ = _series_t(excess_net_ref_te, HORIZON)
        t_neu, _ = (_series_t(excess_net_neu_te, HORIZON) if n_neu >= 20 else (np.nan, np.nan))

        # 中性化是否翻号: test 期净超额 vs 净中性化超额(均净成本)
        te_full = res.get("test", {})
        reg = res.get("regime_stability", {})

        L = []
        L += [f"# {FACTOR} 中性化重跑判决", "",
              f"- 口径：`excess_net = (top10% − 全市场等权) − 动态成本`；h={HORIZON} 日",
              f"- 中性化：行业去均值 + 对数市值 OLS 残差(FWL)；**注意 total_mv 仅 2022-07-21+ 有值**，"
              f"size 中性化只作用在近 4 年，更早年份退化为 sector-only",
              "", "## 一、成本口径（精确）", "",
              f"- 平均 cost_top = {ct_mean:.5f}（往返），最大 = {ct_max:.5f}；参考图固定双边 {REF_ROUNDTRIP}",
              f"- test 期净超额 t（我的动态成本）= {t_net:.3f}；参考 0.003 口径 t = {t_ref:.3f}",
              f"- test 期净超额均值：我的 {excess_net_te.mean():.5f} vs 参考0.003 {excess_net_ref_te.mean():.5f}",
              "", "## 二、中性化判决（test 期，均净成本）", "",
              f"- 未中性化 net t = {t_net:.3f}；中性化(sector,size) net t = {t_neu:.3f}",
              f"- 未中性化 net 均值 = {excess_net_te.mean():.5f}；中性化 = {excess_net_neu_te.mean():.5f}",
              f"- 净中性化 sharpe = {_sharpe(excess_net_neu_te):.3f} vs 未中性化 {_sharpe(excess_net_te):.3f}",
              "", "## 三、permutation / PBO / verdict", "",
              f"- permutation p = {res.get('p_value_permuted')}（原假设=因子无横截面预测力）",
              f"- PBO(overfit) = {_clean(res.get('overfit'))}",
              f"- verdict = {_clean(res.get('verdict'))}",
              "", "## 四、regime 不变性（完整模块）", "",
              f"```json\n{json.dumps(_clean(reg), ensure_ascii=False, indent=2)}\n```",
              "", "## 五、test 期 _summ（中性化字段）", "",
              f"- excess_t={te_full.get('excess_t')} excess_net_t={te_full.get('excess_net_t')} "
              f"excess_neutral_t={te_full.get('excess_neutral_t')}",
              f"- excess_neutral_per_horizon={te_full.get('excess_neutral_per_horizon')} "
              f"excess_net_neutral_per_horizon={te_full.get('excess_net_neutral_per_horizon')}",
              ""]
        with open(OUT_MD, "w", encoding="utf-8") as f:
            f.write("\n".join(L))

        # ── 打印判决 ──
        print("\n===== 判决 =====", flush=True)
        print(f"  平均 cost_top={ct_mean:.5f}  max={ct_max:.5f}", flush=True)
        print(f"  test net t: 我的成本={t_net:.3f}  参考0.003={t_ref:.3f}", flush=True)
        print(f"  test net 均值: 我的={excess_net_te.mean():.5f}  参考0.003={excess_net_ref_te.mean():.5f}", flush=True)
        print(f"  中性化: net t {t_net:.3f} -> 中性化 net t {t_neu:.3f}  "
              f"均值 {excess_net_te.mean():.5f} -> {excess_net_neu_te.mean():.5f}", flush=True)
        print(f"  净中性化 sharpe={_sharpe(excess_net_neu_te):.3f} vs 未中性化={_sharpe(excess_net_te):.3f}", flush=True)
        print(f"  permutation p={res.get('p_value_permuted')}  verdict={res.get('verdict')}", flush=True)
        print(f"  总耗时 {time.time()-t0:.0f}s", flush=True)
        print(f"完成 → {OUT_R} / {OUT_JSON} / {OUT_MD}", flush=True)

    except MemoryError:
        print("!! MemoryError: OOM。free 物理内存不足 ~15GB 峰值。择机再跑。", flush=True)
        traceback.print_exc()
        sys.exit(2)
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
