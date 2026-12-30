"""因子单位/尺度审计 — 单位声明 + 尺度混搭(支配)检测。

动机: 单因子回测用 rank(pct=True) 排名, 对量纲不敏感(排名对单调变换不变); 但组合因子
把不同尺度的量相乘时, 排名被大尺度分量支配。实锤: smart_analyst = dt_inst_net(~0.001)
× (3-analyst_score)(~±2), 两个量差 3 个数量级, 乘积排名被 analyst_score 支配 —— 它实际
在测「分析师评级」, 不是「聪明钱×分析师交互」。

本模块三件事:
  ① 完整性自检: FACTORS 每条必须声明 unit + inputs, 缺失即报错(未来加因子漏声明拦在自检)。
  ② 经验量级审计: 取最近样本算 median/[p5,p95]/coverage/跨度, 核对是否落在 unit 合理区间
     (数据字典喂给 LLM 研究员不撒谎)。
  ③ 支配测试: 多输入因子逐个算与其它因子的 rank 相关, |r|>=0.95 即「被 X 支配」(自动, 不手写映射)。

用法:
  python -m src.agent.factor_units [--sample-days 300]
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_library as fl

# 单位枚举 + 中值量级合理区间(仅粗核对; 尺度支配靠 ③ 的 rank 相关, 不靠这个区间)
UNIT_ENUM = ("ratio", "percent", "zscore", "multiple", "万元", "score", "count", "mixed")
_MEDIAN_RANGE = {
    "ratio": (-1.5, 1.5),       # 收益率/比值 ~ ±0.1
    "percent": (-200, 200),     # 百分比 0-100
    "zscore": (-3, 3),          # z-score ~ N(0,1)
    "multiple": (0.0, 500),     # pe/pb/ps/pcf 正倍数
    "score": (1, 5),            # 评级分
    "count": (0, 1e6),          # 次数
    "万元": None,               # dimensionful, 不设界(正是它需要被警惕)
    "mixed": None,              # 复合因子, 交 ③ 支配测试
}


def _integrity(factors: dict | None = None) -> list[str]:
    """完整性自检: 每条 FACTORS 必须声明 unit + inputs, unit 在枚举内。"""
    factors = factors if factors is not None else fl.FACTORS
    out = []
    for name, f in factors.items():
        if "unit" not in f:
            out.append(f"{name}: 缺 unit")
        elif f["unit"] not in UNIT_ENUM:
            out.append(f"{name}: unit={f['unit']!r} 不在 {UNIT_ENUM}")
        if "inputs" not in f:
            out.append(f"{name}: 缺 inputs")
        elif not isinstance(f["inputs"], list) or not f["inputs"]:
            out.append(f"{name}: inputs 必须是非空 list[str]")
    return out


def _unit_mismatch(unit: str, median: float, p5: float, p95: float) -> str | None:
    """中值量级与声明 unit 的粗核对。返回 None=一致, 否则给 flag 文案。"""
    rng = _MEDIAN_RANGE.get(unit)
    if rng is None or median != median:  # 无量级界 / 全 NaN
        return None
    lo, hi = rng
    if median < lo or median > hi:
        return (f"unit={unit} 但中值={median:.3g}, 落 [{lo:.3g},{hi:.3g}] 外 "
                f"(疑似标度错配, 见「数据标度铁律」)")
    return None


def _span_orders(p5: float, p95: float, med_abs: float) -> tuple[float | None, str]:
    """动态范围(数量级), D2 精确化。

    - 正定因子(p5>0):  log10(p95/p5) = 跨几个数量级(如 size 100x → 2.0)。
    - 跨零因子(p5<=0):  log10((p95-p5)/median_abs) = 稳健跨度相对尺度。
    - 常数/退化:         None(避免负值对数/除零)。
    返回 (span_orders, note) — note ∈ {ratio, robust_span, degenerate}。
    """
    if p5 == p95:  # 常数序列
        return None, "degenerate"
    if p5 > 0:
        return round(float(np.log10(p95 / p5)), 2), "ratio"
    if med_abs > 0:
        return round(float(np.log10((p95 - p5) / med_abs)), 2), "robust_span"
    return None, "degenerate"


def _domination(all_df: pd.DataFrame, multi_input: list[str]) -> list[tuple[str, str, float]]:
    """多输入因子支配测试: 与其它因子的 Spearman rank 相关, |r|>=0.95 即被支配。

    返回 [(composite, dominator, r)]。自动找出「复合因子其实在测某个单因子」的情况。
    """
    flags = []
    cols = list(all_df.columns)
    for name in multi_input:
        if name not in all_df:
            continue
        best = None
        for other in cols:
            if other == name:
                continue
            both = pd.concat([all_df[name], all_df[other]], axis=1).dropna()
            if len(both) < 30:
                continue
            r = float(both[name].rank().corr(both[other].rank()))
            if r != r:  # NaN(常数序列)
                continue
            if best is None or abs(r) > abs(best[1]):
                best = (other, r)
        if best and abs(best[1]) >= 0.95:
            flags.append((name, best[0], round(best[1], 3)))
    return flags


def _load_sample(sample_days: int) -> pd.DataFrame:
    """取最近 sample_days 个交易日的 df(含滚动暖机), 供经验量级审计。"""
    from src.agent.factor_backtester import FactorBacktester
    df = FactorBacktester()._data()["df"]
    all_dates = pd.Series(df["date"].unique()).sort_values().reset_index(drop=True)
    cut = all_dates.iloc[-sample_days]
    return df[df["date"] >= cut].copy()


def audit(sample_days: int = 300) -> dict:
    """跑 ①完整性 ②经验量级 ③支配测试。返回结构化报告。"""
    # ① 完整性
    violations = _integrity()

    # ② 经验量级
    stats = []
    mismatch = []
    multi_input = []
    try:
        sub = _load_sample(sample_days)
        fdf = fl.compute_all_factors(sub)
        for name in fl.FACTORS:
            if name not in fdf:
                continue
            s = fdf[name].dropna()
            if len(s) < 10:
                stats.append({"factor": name, "unit": fl.FACTORS[name]["unit"],
                              "n": int(len(s)), "median": None, "p5": None, "p95": None,
                              "median_abs": None, "coverage": 0.0,
                              "span_orders": None, "span_note": None})
                continue
            p5, p95 = float(s.quantile(0.05)), float(s.quantile(0.95))
            med = float(s.median())
            med_abs = float(s.abs().median())
            span_orders, span_note = _span_orders(p5, p95, med_abs)
            stats.append({"factor": name, "unit": fl.FACTORS[name]["unit"],
                          "n": int(len(s)), "median": med, "p5": p5, "p95": p95,
                          "median_abs": med_abs,
                          "coverage": round(len(s) / len(fdf[name]), 3),
                          "span_orders": span_orders, "span_note": span_note})
            m = _unit_mismatch(fl.FACTORS[name]["unit"], med, p5, p95)
            if m:
                mismatch.append((name, m))
            if len(fl.FACTORS[name].get("inputs", [])) > 1:
                multi_input.append(name)
        domination = _domination(fdf, multi_input)
    except Exception as e:  # 数据读失败不致命(审计仍报完整性)
        stats, mismatch, domination, multi_input = [], [], [], []
        domination_err = str(e)
    else:
        domination_err = None

    stats.sort(key=lambda d: -(d["span_orders"] if d["span_orders"] is not None else -999))
    return {"integrity_violations": violations, "stats": stats, "mismatch": mismatch,
            "domination": domination, "multi_input": multi_input,
            "domination_err": domination_err}


def render(rep: dict) -> str:
    lines = []
    if rep["integrity_violations"]:
        lines.append("❌ 完整性自检(缺 unit/inputs):")
        for v in rep["integrity_violations"]:
            lines.append(f"  - {v}")
    else:
        # ⚠ 2026-09-19 修: 原为**硬编码** `"✅ 完整性自检: 28 因子均声明 unit+inputs"` ——
        #   而上面的违规检查 (`_integrity()` → `fl.FACTORS` 全集) 一直是**动态**的。
        #   后果: 这是个**会误导人的绿** —— 自检真的查了全部因子, 却在消息里报一个陈旧数字
        #   (FACTORS 从 28 涨到 33 再涨到 44, 这条消息一直说 28) ⇒ 属「状态代时长」。
        #   ⇒ 改为动态, 与 `_integrity()` 的默认口径(全集)一致。
        lines.append(f"✅ 完整性自检: {len(fl.FACTORS)} 因子均声明 unit+inputs")

    if rep["domination_err"]:
        lines.append(f"⚠️ 经验量级审计失败: {rep['domination_err']}")
    else:
        lines.append("\n## 经验量级(按跨度降序; span†=跨零稳健跨度, span=log10(p95/p5))")
        lines.append(f"  {'factor':>18} {'unit':>8} {'median':>12} {'p5':>12} {'p95':>12} "
                     f"{'coverage':>8} {'span':>6}")
        for d in rep["stats"]:
            med = f"{d['median']:.3g}" if d["median"] is not None else "—"
            p5 = f"{d['p5']:.3g}" if d["p5"] is not None else "—"
            p95 = f"{d['p95']:.3g}" if d["p95"] is not None else "—"
            if d["span_orders"] is not None:
                sp = f"{d['span_orders']:.1f}" + ("" if d["span_note"] == "ratio" else "†")
            else:
                sp = "—"
            lines.append(f"  {d['factor']:>18} {d['unit']:>8} {med:>12} {p5:>12} {p95:>12} "
                         f"{d['coverage']:>8.2f} {sp:>6}")

    if rep["mismatch"]:
        lines.append("\n⚠️ 单位量级错配:")
        for name, m in rep["mismatch"]:
            lines.append(f"  - {name}: {m}")

    if rep["domination"]:
        lines.append("\n🚨 尺度支配(复合因子被单因子支配):")
        for name, dom, r in rep["domination"]:
            lines.append(f"  - {name} 被 {dom} 支配(rank 相关 {r:+.3f}) → 实际在测 {dom}, 非复合")
    else:
        lines.append("\n✅ 支配测试: 多输入因子无被单因子支配")

    return "\n".join(lines)


def _self_test() -> None:
    # ① 完整性
    fake_good = {"f": {"unit": "ratio", "inputs": ["close"]}}
    fake_bad = {"f": {"description": "x"}}
    assert _integrity(fake_good) == [], "完整声明应无 violation"
    assert _integrity(fake_bad), "缺 unit/inputs 应报 violation"

    # ② 单位错配
    assert _unit_mismatch("ratio", 50.0, 40.0, 60.0) is not None, "ratio 中值 50 应 flag"
    assert _unit_mismatch("ratio", 0.02, -0.01, 0.05) is None, "ratio 中值 0.02 应一致"

    # ③ 支配测试: composite = 0.001*X + 3*Y 被 Y 支配
    rng = np.random.default_rng(1)
    n = 2000
    X = rng.normal(0, 1, n)
    Y = rng.normal(0, 1, n)
    comp = 0.001 * X + 3.0 * Y  # Y 尺度远大于 X
    fdf = pd.DataFrame({"comp": comp, "x": X, "y": Y})
    flags = _domination(fdf, ["comp"])
    assert flags and flags[0][1] == "y", f"comp 应被 y 支配, 得 {flags}"

    # ④ D2 动态范围: 正定 ratio / 跨零 robust_span / 常数 degenerate
    assert _span_orders(1.0, 100.0, 50.0) == (2.0, "ratio"), \
        f"正定应 log10(100/1)=2.0 ratio, 得 {_span_orders(1.0, 100.0, 50.0)}"
    _, note = _span_orders(-1.0, 1.0, 0.5)
    assert note == "robust_span", f"跨零应 robust_span, 得 {note}"
    assert _span_orders(5.0, 5.0, 5.0) == (None, "degenerate"), "常数应 degenerate"

    print("✅ factor_units 自检 4 项全过(完整性 / 单位错配 / 支配测试 / 动态范围)")
    print(f"   ③ 合成 composite=0.001X+3Y 被 Y 支配: {flags[0]}")


def main():
    ap = argparse.ArgumentParser(description="因子单位/尺度审计")
    ap.add_argument("--sample-days", type=int, default=300)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        _self_test()
        return
    print(render(audit(args.sample_days)))


if __name__ == "__main__":
    main()
