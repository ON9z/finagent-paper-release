# -*- coding: utf-8 -*-
"""G-5 **shadow**：组合层检验 —— 族间相关 < 0.5 **且** 组合 IR > 单族最大 IR。

用户 2026-10-18 批准逐字：「建组合层检验（族间相关 <0.5 且组合 IR > 单族最大 IR），先 shadow」。

═══ 口径来自哪里（⛔ 本件不新造）═══
· **族划分**：直接读 `scripts/backtest_factor_families.py` 自己声明的 `FAMILIES`
  （4 族：value_core / value_full / quality / lowvol）与其 `_cs_zscore` 合成规则。
  ⇒ 本件的分母是**该脚本声明的 4 族**，⛔ 不是「全部因子族」。
· **收益序列**：每族用回测器自己的 `_backtest_series` 跑一次（与 `backtest()` 同参），
  得到逐日 `excess_net` 序列；**不调 `_increment_trial_count()`**（本件不是新搜索）。
· **IR 口径**：`IR = mean(daily net) / std(daily net)`（**不年化**，⛔ 也不比较跨口径的 IR；
  本件只做族间**同期**比较，年化因子对每族相同 ⇒ 比较不变）。

═══ ⛔ 它不做什么 ═══
⛔ 不改判决、⛔ 不进闸门、⛔ 不建仓 —— 只回答「按裁决给的两个条件，现有族过不过」。

用法（⚠ 需要 pandas ⇒ Python 3.11 那条）：
  <py311> -X utf8 scripts/g5_portfolio_shadow.py --selftest
  <py311> -X utf8 scripts/g5_portfolio_shadow.py
  <py311> -X utf8 scripts/g5_portfolio_shadow.py --json logs/tmp/_g5_shadow.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _families_mod():
    p = ROOT / "scripts" / "backtest_factor_families.py"
    spec = importlib.util.spec_from_file_location("factor_families", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ── 纯函数（selftest 直接喂）──────────────────────────────────────────────
def ir(series: list[float]) -> float | None:
    """IR = mean/std（不年化）。样本 < 3 或 std=0 ⇒ None（⚠ 判不了 ≠ 0）。"""
    n = len(series)
    if n < 3:
        return None
    mu = sum(series) / n
    var = sum((x - mu) ** 2 for x in series) / (n - 1)
    if var <= 0:
        return None
    return float(mu / (var ** 0.5))          # ⚠ 必须回 Python float：numpy 标量与 bool
                                             #   在 json.dumps 里不可序列化（本轮已踩过）


def corr(a: list[float], b: list[float]) -> float | None:
    n = min(len(a), len(b))
    if n < 3:
        return None
    a, b = a[-n:], b[-n:]
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    if va <= 0 or vb <= 0:
        return None
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cov / (va ** 0.5 * vb ** 0.5)


def judge(irs: dict[str, float], cors: dict[str, float], comb_ir: float,
          corr_max: float = 0.5) -> dict:
    """裁决给的两条条件。⚠ 相关用 **|ρ|**（⛔ 不许拿「负相关更好」替它挡掉阈值）。"""
    bad_corr = {k: v for k, v in cors.items() if v is not None and abs(v) >= corr_max}
    max_single = max(irs.values()) if irs else None
    return {
        "corr_ok": not bad_corr,
        "corr_violations": bad_corr,
        "ir_ok": (comb_ir is not None and max_single is not None and comb_ir > max_single),
        "max_single_ir": max_single,
        "combined_ir": comb_ir,
        "pass": (not bad_corr) and comb_ir is not None and max_single is not None
                and comb_ir > max_single,
    }


def run(as_json: str | None) -> int:
    import numpy as np
    from src.agent.factor_backtester import FactorBacktester, DEFAULT_NEUTRALIZE
    from src.agent import factor_library as fl

    fm = _families_mod()
    fams = fm.FAMILIES
    print(f"族划分来自 {pathlib.Path(fm.__file__).name} 的 FAMILIES（{len(fams)} 族）："
          f"{list(fams)}", flush=True)
    print("⚠ 分母 = 上面这 4 族；⛔ 本件不声称覆盖全部因子族", flush=True)

    bt = FactorBacktester(horizon=fm.HORIZON)
    df = bt._data()["df"]
    print(f"面板 {len(df):,} 行", flush=True)

    series: dict[str, dict[str, float]] = {}       # family -> {date: excess_net}
    irs: dict[str, float] = {}
    import pandas as pd
    for fam, cfg in fams.items():
        # ⚠ 逐字照 `backtest_factor_families.py:100-109` 的构造：
        #   方向统一后 `pd.concat(axis=1).mean(axis=1, skipna=True)`
        #   ⛔ 不用 `Series.add(fill_value=0)`（那会把缺失代理当成 0 参与平均 = 口径漂移）
        contribs = []
        for proxy in cfg["proxies"]:
            z = fm._cs_zscore(fl.compute_factor(df, proxy), df)
            sign = 1 if fl.factor_direction(proxy) == cfg["direction"] else -1
            contribs.append(sign * z)
        fv = pd.concat(contribs, axis=1).mean(axis=1, skipna=True)
        r, raw, audit, contract = bt._backtest_series(
            df, fv, fm.SINCE, cfg["direction"], fm.SELECTION, fm.HORIZON,
            entry_lag=1, neutralize=DEFAULT_NEUTRALIZE, cost_scale=1.0)
        s = bt._summ(r, lags=fm.HORIZON)
        # ⚠ 按【日期】对齐，⛔ 不按长度截尾（长度相同不等于同一天）
        d = r["excess_net"].dropna()
        series[fam] = {str(k)[:10]: float(v) for k, v in zip(r.loc[d.index, "date"], d)}
        v = ir(list(series[fam].values()))
        irs[fam] = v
        print(f"  {fam:<12} n={s.get('n_dates'):>4} net={s.get('excess_net_per_horizon'):+.5f} "
              f"t={s.get('excess_net_t'):+.3f} IR={v if v is None else round(v, 4)}", flush=True)

    # 相关 / 组合只在【四族共同的日期】上算
    common = sorted(set.intersection(*[set(v.keys()) for v in series.values()]))
    print(f"\n共同交易日 {len(common)}（各族 n: "
          + " · ".join(f"{k}={len(v)}" for k, v in series.items()) + "）", flush=True)
    arr = {k: np.array([v[d] for d in common]) for k, v in series.items()}

    cors = {}
    print("族间日收益相关（使用与 selftest 纯函数同式的样本 Pearson）", flush=True)
    names = list(fams)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            c = corr(list(arr[a]), list(arr[b]))
            cors[f"{a}|{b}"] = None if c is None else float(c)
            print(f"  {a:<12} × {b:<12} ρ={c:+.3f}" if c is not None
                  else f"  {a:<12} × {b:<12} ρ=判不了", flush=True)

    comb = np.mean([arr[k] for k in names], axis=0)
    comb_ir = ir([float(x) for x in comb])
    # ⚠ 条件② 必须与组合【同样本】：单族 IR 也重算在共同日期上（⛔ 不拿各族自己的全长去比）
    irs_cmp = {k: ir([float(x) for x in arr[k]]) for k in names}
    print(f"\n等权组合（4 族）IR={comb_ir:.4f} · 同样本单族最大 IR="
          f"{max(v for v in irs_cmp.values() if v is not None):.4f}", flush=True)
    print("  （各族全长 IR 仅作参考：" + " · ".join(
        f"{k}={v:.3f}" for k, v in irs.items() if v is not None) + "）", flush=True)

    j = judge({k: v for k, v in irs_cmp.items() if v is not None}, cors, comb_ir)
    print(f"\n条件① 族间 |ρ| < 0.5 ⇒ {'过' if j['corr_ok'] else '不过'}"
          + ("" if j["corr_ok"] else f"（越界: {j['corr_violations']}）"), flush=True)
    print(f"条件② 组合 IR > 单族最大 IR ⇒ {'过' if j['ir_ok'] else '不过'}"
          f"（{comb_ir:.4f} vs {j['max_single_ir']:.4f}）" if comb_ir is not None else
          "条件② 判不了（IR 缺失）", flush=True)
    print(f"\n⇒ 两条都过？ **{'是' if j['pass'] else '否'}**（shadow 结论，⛔ 不改任何判决）",
          flush=True)

    if as_json:
        p = pathlib.Path(as_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"families": list(fams), "ir": irs, "ir_common": irs_cmp,
                                 "corr": cors, "combined_ir": comb_ir, "judge": j,
                                 "n_common_dates": len(common)},
                                ensure_ascii=False, indent=1, default=float),
                     encoding="utf-8")
        print(f"落盘 {as_json}", flush=True)
    return 0


def selftest() -> int:
    bad = 0
    base = [0.01, -0.005, 0.004, 0.012, -0.003, 0.006, 0.002, -0.001]
    up = [x * 2 for x in base]
    down = [-x for x in base]
    c1, c2 = corr(base, up), corr(base, down)
    ok = c1 is not None and abs(c1 - 1.0) < 1e-9 and c2 is not None and abs(c2 + 1.0) < 1e-9
    print(f"  [{'PASS' if ok else 'FAIL'}] 相关双向：同向×2 ⇒ ρ={c1:.3f}（期望 1）· "
          f"反向 ⇒ ρ={c2:.3f}（期望 -1）")
    bad += 0 if ok else 1

    # 两族同向 ⇒ 违反 <0.5；一正一负 ⇒ |ρ|=1 也违反（⛔ 不许用负号绕过）
    j_same = judge({"a": 2.0, "b": 2.0}, {"a|b": 0.9}, 2.5)
    j_anti = judge({"a": 2.0, "b": 2.0}, {"a|b": -0.9}, 2.5)
    ok = (not j_same["corr_ok"]) and (not j_anti["corr_ok"])
    print(f"  [{'PASS' if ok else 'FAIL'}] |ρ| 阈值双向：ρ=+0.9 ⇒ 过?{j_same['corr_ok']} · "
          f"ρ=-0.9 ⇒ 过?{j_anti['corr_ok']}（都应为 False）")
    bad += 0 if ok else 1

    # 组合 IR 必须严格大于单族最大 —— 相等不算过（边界写死）
    j_eq = judge({"a": 2.0, "b": 1.0}, {"a|b": 0.1}, 2.0)
    j_gt = judge({"a": 2.0, "b": 1.0}, {"a|b": 0.1}, 2.5)
    ok = (j_eq["ir_ok"] is False) and (j_gt["ir_ok"] is True)
    print(f"  [{'PASS' if ok else 'FAIL'}] IR 边界双向：组合=2.0（=最大）⇒{j_eq['ir_ok']} · "
          f"组合=2.5 ⇒{j_gt['ir_ok']}")
    bad += 0 if ok else 1

    # 判不了 ≠ 过：空输入
    j_none = judge({}, {}, None)
    ok = j_none["pass"] is False
    print(f"  [{'PASS' if ok else 'FAIL'}] 空输入 ⇒ pass={j_none['pass']}（⛔ 不是 True）")
    bad += 0 if ok else 1

    total = 4
    print(f"SELFTEST {'PASS' if bad == 0 else 'FAIL'}（{total - bad}/{total}）")
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    return selftest() if a.selftest else run(a.json)


if __name__ == "__main__":
    sys.exit(main())
