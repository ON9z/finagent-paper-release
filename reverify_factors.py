"""全因子重验 — qfq 覆盖缺口修复后, 把所有受影响的因子按最严验证标准重跑。

受影响 = available_since < 2024-08-01(回测窗口含 2022-07~2024-08 覆盖缺口期):
  valuation(pe/pb) + size + fundamental(roe/roa/net_margin/revenue_growth/profit_growth/
  debt_to_asset) + analyst(rating/upside/rating_upgrade) + moneyflow(main_net/super_large,
  2024-01 起, 含 7 个月缺口)。

与 08-31 定案一致的口径: 每因子做多其经济方向(size=low, 估值=low, 质量/成长=high, 评级=low...),
h=5/10/20 三档, selection=10%, T+1 入场, 涨停剔除。直连 _backtest_series/_finalize,
不 _increment_trial_count(重验旧假设非新搜索, 不膨胀 DSR 的累计搜索 T)。

优化: 14 因子值算一次存 float32 数组(非附着列); forward 对齐每 horizon 只做一次(3 次);
      最小列集(8 列)对齐 + 回测 4 列, 避免「45+14 列 × df/a/aa 三重复制」导致的 OOM。
"""

import os
import sys
import json

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd

from src.agent.factor_backtester import (
    FactorBacktester, _read_trial_count, DEFAULT_NEUTRALIZE,
)
from src.agent import factor_library as fl

# (factor, 经济方向做多)
FACTORS = [
    ("size", "low"),            # 做多小市值
    ("pe_ttm", "low"),          # 低 PE = 便宜
    ("pb", "low"),              # 低 PB = 便宜
    ("roe", "high"),            # 高 ROE = 质量
    ("roa", "high"),            # 高 ROA = 质量
    ("net_margin", "high"),     # 高净利率 = 质量
    ("revenue_growth", "high"), # 高营收增速 = 成长 (anchor: 已验证 test +0.954% t=7.01 @h20)
    ("profit_growth", "high"),  # 高利润增速 = 成长
    ("debt_to_asset", "low"),   # 低杠杆 = 稳健
    ("analyst_rating", "low"),  # 低分 = 看多
    ("analyst_upside", "high"), # 高上行空间
    ("rating_upgrade", "high"), # 近期上调多
    ("main_net_flow", "high"),  # 主力净流入
    ("super_large_flow", "high"),
]
SELECTION = 0.10
HORIZONS = [5, 10, 20]


def backtest_column(a: pd.DataFrame, fcol: str, direction: str, selection: float):
    """⛔ **已废弃(2026-09-19)，调用即抛** —— 这是本脚本的第二份逐日选股实现, 是漂移源。

    历史: 09-05 曾「补全」过一次(动态成本/覆盖率/净超额), 因为缺列会让闸门恒 FAIL;
    但 09-19 实测它**仍与真 `_backtest_series` 漂移至少 6 处**, 其中 3 处是正确性相关:
      ① 缺 `sel_amount_med` ⇒ Gate 11 容量闸**恒 FAIL**
      ② 可买性用 `entry_chg`(入场日**全日** change_pct = **未来函数**) —— 真引擎 09-10 已改 `entry_gap`
      ③ 未做 `_sellable_exit_close`(缺陷 3a 出场日跌停顺延)
      ④ 成本缺印花税分档(`STAMP_DUTY_CUTOFF`/`BASE_COST_PRE`)
      ⑤ `_finalize` 不传 `audit`/`contract` ⇒ Gate 9/10 **结构性恒 PASS**
      ⑥ 无 `cost_scale`
    ⇒ 「补列」式修补(09-05 那次)只修了 ① 的前身, ②③④⑤ 全在 ⇒ **下次必然再漂**。
    故改用真引擎(`main()` 里 `_backtest_series` + `_finalize`)。

    **保留函数体为「响亮失败」而非删除**(work-style-guard-must-fail-on-known-bad 的姊妹做法):
    删除会让后来者重新写一份; 保留 docstring 作为漂移清单的历史记录, 而 `raise` 保证**没人能误用它**。
    """
    raise RuntimeError(
        "backtest_column 已于 2026-09-19 废弃(重实现漂移源)。"
        "请用 FactorBacktester._backtest_series + _finalize 走真引擎; "
        "漂移清单见本函数 docstring 与 docs/evidence-20260919-factor-defects.md §6c。"
    )


def main():
    print("reverify_factors 启动, 开始加载 _data()...", flush=True)
    bt = FactorBacktester(horizon=5)
    df = bt._data()["df"]  # 引用缓存全量 df(不 copy, 避免 3GB 双份)
    print("_data() 加载完成, 开始算因子值...", flush=True)

    # 数据覆盖 sanity: 缺口修复前后 train 期(2022-07~2024-08)的股票数
    tr = df[(df["date"] >= "2022-07-21") & (df["date"] < "2024-08-01")]
    te = df[df["date"] >= "2024-08-01"]
    print(f"覆盖 sanity: train期(2022-07~2024-08) {tr['code'].nunique()} 只, "
          f"test期(2024-08+) {te['code'].nunique()} 只, 全宇宙 {df['code'].nunique()} 只")
    print(f"累计搜索 T = {_read_trial_count()} (⚠ **僵尸计数器**：自 2026-09-17 起 DSR 用【固定常量 DSR_N_TRIALS】，⛔ 不读本值 —— 原文案「DSR 门槛据此去膨胀」为假，见记忆 finagent-p08-dsr-drift-already-fixed)")
    print()
    del tr, te  # 两切片是 ~5M×45 列的拷贝, 立即释放

    # 1) 算 14 个因子值 → float32 numpy 数组(14×N×4 ≈ 0.6GB)。不附着为列:
    #    附着会让全量 df 涨到 ~45+14 列, 再经 forward/aa 三重复制 → 10GB+ OOM。
    fac = {}
    for name, _ in FACTORS:
        p = {k: spec.get("default") for k, spec in fl.FACTORS[name]["params"].items()}
        fac[name] = fl.compute_factor(df, name, p).to_numpy(dtype=np.float32)

    # 2) ⚠ 09-19 起**不再裁剪/不再释放缓存** —— 本脚本改用**真引擎**(见下方长注释)。
    print("因子值已算成 float32 数组, 开始逐 horizon 用**真引擎**回测...\n", flush=True)

    # ══ 09-19 修「重实现漂移」(team-lead 派单) ══════════════════════════════════
    # 原实现自带第二份逐日选股循环 `backtest_column`(见 :56)。实测它与真 `_backtest_series`
    # 已漂移**至少 6 处**, 其中 3 处是**正确性相关**(非仅缺列):
    #   ① 缺 `sel_amount_med` 列 ⇒ `_summ` 不写 `capacity_med_amount` ⇒ Gate 11 **恒 FAIL**
    #      (单变量实验: 同帧仅补该列, 闸门 FAIL→PASS)
    #   ② 可买性用 `entry_chg`(入场日**全日** change_pct) —— `_add_calendar_aligned_forward:557`
    #      明确标注它是「全日 change_pct **未来函数**」; 真引擎 09-10 S1 修复已改用开盘即知的
    #      `entry_gap`。⇒ 本脚本此前一直在用**已修掉的前视版本**。
    #   ③ 未做 `_sellable_exit_close`(缺陷 3a: 出场日跌停顺延) ⇒ 假设跌停日也能卖。
    #   ④ 成本缺印花税分档(`STAMP_DUTY_CUTOFF` / `BASE_COST_PRE`) ⇒ 2016~2023 段(≈70% 样本)成本偏低。
    #   ⑤ `_finalize(r, raw, meta)` **不传** `audit`/`contract` ⇒ `_missing_mechanism_ok` 的
    #      `if not audit: return True`(:744) 与 `dc.get("all_pass", True)`(:928)
    #      使 Gate 9(缺失机制)/Gate 10(数据契约) **结构性恒 PASS**。
    #   ⑥ 成本表达式亦无 `cost_scale`。
    # 结论: 选 **(a) 改用真引擎**, 不是 **(b) 补列** —— 补列只修 ①, ②③④⑤ 仍在, 且
    # docstring 自记 09-05 已漂过一次(补过成本/覆盖/净额三列) ⇒ **下一次必然再漂**。
    #
    # ⛔ 保持本脚本的既有契约(见文件头 :10): **不** `_increment_trial_count()`。
    #    故**不**调 `bt.backtest()`(它在 :1349 会 `_increment_trial_count()` 写全局
    #    `factor_trial_count.json`), 而是复刻 `backtest()` 的组合方式 **去掉那一行**:
    #        `_backtest_series(...)` + `_finalize(..., audit=, contract=)`
    #    二者都不是 trial 计数器消费方(trial_index 仅是 meta 字段, 无闸门消费方;
    #    DSR 自 09-17 修 #8 起用固定 `DSR_N_TRIALS`, 不再用累计计数器) ⇒ 语义等价、零副作用。
    results = []
    for h in HORIZONS:
        for name, direction in FACTORS:
            since = fl.FACTORS[name]["available_since"]
            fv = pd.Series(fac[name], index=df.index)
            r, raw, audit, contract = bt._backtest_series(
                df, fv, since, direction, SELECTION, h, entry_lag=1,
                neutralize=DEFAULT_NEUTRALIZE,     # 与 backtest() 同口径
            )
            del fv
            if len(r) == 0:
                results.append({"factor": name, "direction": direction, "h": h, "error": "无样本"})
                continue
            res = bt._finalize(r, raw, {
                "factor": name, "direction": direction, "horizon_days": h,
            }, audit=audit, contract=contract)
            te = res.get("test", {}) or {}
            tr_ = res.get("train", {}) or {}
            vd = res.get("verdict", {}) or {}
            results.append({
                "factor": name, "direction": direction, "h": h,
                "test_excess": te.get("excess_per_horizon"),
                "test_t": te.get("excess_t"),
                "test_net": te.get("excess_net_per_horizon"),
                "test_net_t": te.get("excess_net_t"),
                "train_excess": tr_.get("excess_per_horizon"),
                "sfc": (res.get("stability", {}) or {}).get("sign_consistent_frac"),
                "p_perm": res.get("p_value_permuted"),
                "dsr": vd.get("dsr"),
                "verdict": vd.get("verdict"),
                "failed": vd.get("failed_gates", []),
            })

    # 输出表
    print(f"{'factor':<16}{'dir':>4}{'h':>3} | {'毛超额':>9} {'毛t':>6} | {'净超额':>9} {'净t':>6} | "
          f"{'train超额':>9} | {'sfc':>5} {'置换p':>7} {'DSR':>6} | 判决")
    print("-" * 118)
    for r in results:
        if r.get("error"):
            print(f"{r['factor']:<16}{r['direction']:>4}{r['h']:>3} | 无样本")
            continue
        te, tt = r["test_excess"], r["test_t"]
        te_s = f"{te*100:+.3f}%" if te is not None else "   -   "
        tt_s = f"{tt:+.2f}" if tt is not None else "  -  "
        net, nt = r["test_net"], r["test_net_t"]
        net_s = f"{net*100:+.3f}%" if net is not None else "   -   "
        nt_s = f"{nt:+.2f}" if nt is not None else "  -  "
        tr_s = f"{r['train_excess']*100:+.3f}%" if r["train_excess"] is not None else "   -   "
        sfc_s = f"{r['sfc']}" if r["sfc"] is not None else "-"
        pp_s = f"{r['p_perm']}" if r["p_perm"] is not None else "-"
        dsr_s = f"{r['dsr']:.3f}" if r["dsr"] is not None else "-"
        print(f"{r['factor']:<16}{r['direction']:>4}{r['h']:>3} | {te_s:>9} {tt_s:>6} | {net_s:>9} {nt_s:>6} | "
              f"{tr_s:>9} | {sfc_s:>5} {pp_s:>7} {dsr_s:>6} | {r['verdict']}")

    # F1 净闸门翻转: 毛t>=2 且 净>0 但 净t<2 → 旧 gate2(净>0)放行、新 gate2(net_t>=2)杀
    print("\n=== F1 净闸门翻转(旧PASS→新FAIL 候选) ===")
    flipped = 0
    for r in results:
        if (r.get("test_t") is not None and abs(r["test_t"]) >= 2
                and r.get("test_net") is not None and r["test_net"] > 0
                and r.get("test_net_t") is not None and r["test_net_t"] < 2):
            print(f"  {r['factor']:<16} h={r['h']:>2} 毛t={r['test_t']:+.2f} "
                  f"净={r['test_net']*100:+.3f}% 净t={r['test_net_t']:+.2f} → 净闸门杀")
            flipped += 1
    if flipped == 0:
        print("  (无) 所有毛显著因子的净超额也都显著, F1 闸门不翻转任何旧PASS")

    # 落盘 JSON 备查。⚠ 输出路径可用 REVERIFY_OUT 覆盖(默认不变) ——
    # 09-19 加: 修复 A/B 对比时必须**保住既有证据文件** reverify_factors.json(09-12 产物),
    # 故重跑一律写新文件, 不覆盖。
    out_path = os.environ.get("REVERIFY_OUT", "reverify_factors.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n已落盘 {out_path} ({len(results)} 条)")


if __name__ == "__main__":
    main()
