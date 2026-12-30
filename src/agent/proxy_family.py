"""代理族枚举器 — v3 框架第1步: 每维度枚举一族代理(非单一代理)。

铁律①(见 docs/factor-composite-framework.md §0): 代理 ≠ 维度。判死一个代理 ≠ 判死一个维度;
判维度须枚举一族合理代理, 维度结论 = 该族的分布(中位/离散/正负一致性), 不是单一代理的判决。
这是对「每维度只造一个粗糙代理就宣判机制死亡」的系统性修正(批评②的具体机制: 只试了一个代理)。

一个维度 = 一个机制(经济现象)。一族代理 = 同一机制下不同通道/口径/窗口的一组可计算量:
    例: 维度「机构资金持续性」→ 族 {dt_inst_net(龙虎榜机构席位), block_inst_net(大宗机构专用),
        insider_net(股东增减持)} × 窗口 {3,5,10,20}。
枚举器输出 (维度, 代理名, 代理定义) 交给 factor_backtester, 只做诊断(回答「这维度到底有没有
信号」), 不做合成(P0 已证合成降噪不造 alpha)。

反「什么都不可证伪」护栏(v3 §3): 维度级结论要么有「族覆盖 + 一致性」支撑, 要么判「无证据」,
不能判死也不能判活。族内正负不一致 → 单一代理的符号是代理口径, 非维度属性 → 无证据。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from src.agent import factor_library as fl
from src.agent.composite_definer import (CompositeDefiner, CompositeSpec,
                                         conditions_line)


@dataclass(frozen=True)
class ProxySpec:
    dimension: str
    factor: str
    params: dict | None
    direction: str
    label: str


# 维度 → {mechanism 机制描述, proxies [(factor, 窗口列表或[], direction, 通道名)]}
# 窗口列表为空 [] = 参数无关因子(如估值/质量), 族 = 多通道本身(pe/pb/ps/pcf)。
DIMENSIONS: dict[str, dict] = {
    "机构资金持续性": {
        "mechanism": "机构真金白银净买入是否预示未来收益(持续性)。检验「机构净买入」是否从龙虎榜"
                     "泛化到场外大宗/产业资本 —— dt_inst_net 曾是该维度唯一代理, 现在枚举族。",
        "proxies": [
            ("dt_inst_net",    [3, 5, 10, 20],     "high", "龙虎榜机构席位"),
            ("block_inst_net", [3, 5, 10, 20],     "high", "大宗机构专用"),
            ("insider_net",    [3, 5, 10, 20, 60], "high", "股东增减持"),
        ],
    },
    "资金流追高": {
        "mechanism": "主力/超大单净流入水平与突变是否被市场追高反噬(负α)还是承接(正α)。",
        "proxies": [
            ("main_net_flow",    [1, 5, 10, 30], "high", "主力净流入水平"),
            ("super_large_flow", [1, 5, 10, 30], "high", "超大单净流入"),
            ("moneyflow_surge",  [5, 20, 60],    "high", "净流入突变(z)"),
        ],
    },
    "板块内相对强弱": {
        "mechanism": "个股跑赢/跑输同板块是否可预测(纯选股能力, 与板块动量正交)。",
        "proxies": [
            ("sector_rel_ret", [5, 10, 20, 60], "high", "板块内相对"),
        ],
    },
    "板块动量": {
        "mechanism": "板块等权动量广播到个股是否有选股 alpha(板块相对强弱)。",
        "proxies": [
            ("sector_ret", [5, 10, 20, 60], "high", "板块等权动量"),
        ],
    },
    "价格动量": {
        "mechanism": "个股价格动量/相对强弱/区间位置(趋势跟随 vs 反转)。",
        "proxies": [
            ("ret",       [5, 10, 20, 60],   "high", "价格动量"),
            ("rel_ret",   [5, 10, 20, 60],   "high", "相对强弱"),
            ("close_pos", [10, 20, 60, 120], "high", "高低区间位置"),
            ("ret_vol",   [5, 10, 20, 60],   "high", "风险调整动量"),
        ],
    },
    "低波/活跃度": {
        "mechanism": "低波动/低换手防御性(低波异象) vs 活跃度溢价。",
        "proxies": [
            ("turnover_avg",    [5, 10, 20, 60], "high", "均换手(活跃度)"),
            ("turnover_zscore", [5, 20, 60],      "low",  "换手z(量能异动)"),
            ("vol_ratio",       [5, 10, 20],      "high", "量比"),
        ],
    },
    "价值": {
        "mechanism": "低估值是否便宜(价值溢价)。",
        "proxies": [
            ("pe_ttm",  [], "low", "市盈率"), ("pb", [], "low", "市净率"),
            ("ps_ttm",  [], "low", "市销率"), ("pcf_ncf", [], "low", "市现率"),
        ],
    },
    "质量": {
        "mechanism": "高盈利质量/低杠杆。",
        "proxies": [
            ("roe", [], "high", "ROE"), ("roa", [], "high", "ROA"),
            ("net_margin", [], "high", "净利率"), ("revenue_growth", [], "high", "营收增速"),
            ("profit_growth", [], "high", "净利增速"), ("debt_to_asset", [], "low", "资产负债率"),
        ],
    },
}


def enumerate_proxies(dimension: str, windows: dict | None = None) -> list[ProxySpec]:
    """枚举某维度的一族代理。windows 可选覆盖每因子的窗口列表(测试/收窄用), 默认 DIMENSIONS。

    返回按 (通道顺序, 窗口升序) 排列的 ProxySpec 列表。
    """
    if dimension not in DIMENSIONS:
        raise KeyError(f"未知维度 {dimension!r}, 可选: {list(DIMENSIONS)}")
    spec = DIMENSIONS[dimension]
    out: list[ProxySpec] = []
    for factor, default_windows, direction, channel in spec["proxies"]:
        ws = windows.get(factor, default_windows) if windows else default_windows
        if ws:
            for w in ws:
                out.append(ProxySpec(dimension, factor, {"days": w}, direction,
                                     f"{factor}(days={w})[{channel}]"))
        else:
            out.append(ProxySpec(dimension, factor, {}, direction, f"{factor}[{channel}]"))
    return out


def _dimension_conclusion(n_pos: int, n_neg: int, sign_consistent: bool,
                          median: float | None, n_net_t2: int,
                          n_constructs: int = 1, independent: bool = False,
                          preregistered: bool = False, cost_verified: bool = False) -> str:
    """v3 §2 step4 派生摘要。默认诚实态=无证据/候选, 维度级结论几乎不该出现(§3)。

    2026-09-14 修正: 之前拿「sign_consistent 全同号」当充分条件就升「维度级负向」, 犯两个错:
      (1) 未查族厚薄——1 构念×多窗口(板块内相对强弱=sector_rel_ret×4)不是独立复现, 是相关测量;
      (2) 未查独立性——资金流 3 通道(main_net/super_large/moneyflow_surge)初判同源≈1.5 独立,
          实测(v3_flow_independence.py)N_eff≈3.7, 即「11/11 负」≈3 个独立构念负。教训: 独立性也须测量,
          不能拿「subset/z 变换」就断言同源。
    维度级结论须三闸全过才配: ①独立代理族(有效独立构念≥2 且相关未坍缩) ②预注册(§5③, 不可变登记)
    ③成本/容量复核(§5④)。三件当前均未建 → 本函数默认只吐「候选」, 永不自发吐「维度级」。

    ⚠ 2026-09-25 实测订正 —— 上面「**三件当前均未建**」这句**已过期**(docstring 作于 09-14,
      `preregistry.py` 09-15 才落地)。**「建了」与「接线了」是两件事**:
      · ②预注册: 机构**已建**(`src/agent/preregistry.py`, 16 个函数), 但**本函数从未调用它**
        —— `preregistered` 只是入参默认 False + 返回字典里硬编码 False ⇒ 建了没接线。
      · ③成本/容量: 机制**已建**(`composite_definer.conditions_of`, 附三处前提状态),
        但 ⛔ **前提当前均不可用**(容量阈值已被 `falsified-registry` C13 证伪待重估;
        成本层按 C14 当前不可用) ⇒ 该闸【可评估, 但必为 False】。
      · ①独立代理族: 有独立测具(`scripts/v3_flow_independence.py`), 同样未接线。
    ⇒ **行为不变**（仍是上面那句「默认只吐「候选」, 永不自发吐「维度级」」）；
      变的只是**理由** —— 从「没建」改成「②未接线 / ③前提不可用」。
      ⛔ 接线 ①② 属行为变更, 未在本改动授权面内。
    """
    if median is None or (n_pos == 0 and n_neg == 0):
        return "无证据(全零/未测得净边际)"
    if not sign_consistent:
        return "无证据(族内正负不一致 → 单一代理的符号是代理口径, 非维度属性)"
    sign = "正" if n_pos > 0 else "负"
    # 三闸全过 + 独立构念≥2 才配维度级(几乎不出现, 需显式传 flag)
    if independent and preregistered and cost_verified and n_constructs >= 2:
        return f"维度级{sign}向(独立族一致为{sign}, 净t≥2={n_net_t2}, 三闸全过)"
    # 薄族: 同构念换窗口 ≠ 独立复现(缺陷1)
    if n_constructs < 2:
        return (f"候选(薄族: {n_constructs} 构念×多窗口, 同构念非独立复现; "
                f"待补独立构念+预注册+成本容量)")
    # 族厚够但独立性/预注册/成本容量未验(缺陷2/3)
    return (f"候选(族一致为{sign}, {n_constructs} 构念, 但独立性未验/未预注册/未成本容量; "
            f"净t≥2={n_net_t2}; 待三闸全过升级维度级)")


def _row_head(r: dict) -> dict:
    """结论行摘要 —— 含 §5④ 的容量附条件(⛔ 不只有绩效数)。

    §5④ 逐字: 「每个代理级结论都带『在什么换手/容量预算下成立』」⇒ best/worst 若只带
    net_excess/verdict, 就是把结论从它的条件上摘下来引用。
    """
    cond = r.get("conditions") or {}
    out = {k: r.get(k) for k in ("label", "net_excess", "net_t", "verdict", "coverage")}
    out["capacity_med_amount"] = cond.get("capacity_med_amount")
    out["deployable"] = cond.get("deployable")
    return out


def run_dimension_diagnostic(dimension: str, spec: CompositeSpec | None = None,
                             windows: dict | None = None,
                             definer: CompositeDefiner | None = None) -> dict:
    """对某维度枚举一族代理并逐一测净边际贡献, 汇总族分布(维度级结论=分布非单一代理)。

    definer: 可选共享的 CompositeDefiner(其内部 FactorBacktester 缓存数据), 多维度共用一个
    可避免每维度重复加载 ~GBs qfq 数据(一次性加载复用)。不传则新建。
    """
    spec = spec or CompositeSpec()
    definer = definer or CompositeDefiner(spec=spec)
    proxies = enumerate_proxies(dimension, windows)
    rows: list[dict] = []
    for p in proxies:
        m = definer.measure(p.factor, p.params, p.direction)
        m["label"] = p.label
        m["channel"] = list(p.params.values())[0] if p.params else None
        rows.append(m)

    objs = [r["objective"] for r in rows if r["objective"] is not None]
    net_ts = [r["net_t"] for r in rows if r.get("net_t") is not None]
    n_pos = sum(1 for o in objs if o > 0)
    n_neg = sum(1 for o in objs if o < 0)
    sign_consistent = (n_pos == 0) or (n_neg == 0)  # 全同号(含全零)
    n_net_t2 = sum(1 for t in net_ts if t is not None and t >= 2)

    median = float(sorted(objs)[len(objs) // 2]) if objs else None
    key = lambda r: (r["objective"] if r["objective"] is not None else -1e18)
    best = max(rows, key=key)
    worst = min(rows, key=key)

    # 不同构念数 = (factor, channel) 元组数, 非窗口数。1 构念×多窗口=薄族(缺陷1)。
    # 注意: 这是独立构念的「上界」——同源通道(如 super_large⊂main_net)仍会被高估,
    # 有效独立数要等 §5③ 预注册后的相关矩阵/聚类才知(缺陷2)。
    n_constructs = len(DIMENSIONS[dimension]["proxies"])

    # ── §5④ 成本/容量附条件(上文三闸的第③闸) ──────────────────────────────
    # ⛔ `cost_verified` 不再硬编码 —— 改由【实测条件】推导。当前仍恒 False, 但它的
    #    理由是被打印出来的(前提不可用), 而非「没人算过」; 见 composite_definer 模块头。
    conds = [r["conditions"] for r in rows if r.get("conditions")]
    cond_first = conds[0] if conds else None
    caps = [c["capacity_med_amount"] for c in conds
            if c.get("capacity_med_amount") is not None]
    cost_verified = bool(cond_first and cond_first.get("deployable"))
    cond_summary = {
        "n_with_conditions": len(conds),
        "capacity_med_amount_median": (float(sorted(caps)[len(caps) // 2]) if caps else None),
        "capacity_med_amount_min": (min(caps) if caps else None),
        "capacity_threshold": (cond_first or {}).get("capacity_threshold"),
        "capacity_threshold_status": (cond_first or {}).get("capacity_threshold_status"),
        "cost_layer_status": (cond_first or {}).get("cost_layer_status"),
        "turnover_regime": (cond_first or {}).get("turnover_regime"),
        "cost_verified": cost_verified,
        "cost_verified_reason": ((cond_first or {}).get("deployable_reason")
                                 or "无实测条件(该维度全部代理均未测得)"),
        # 单行渲染 —— 供报告面消费(使条件【真的出现在被读的输出里】)。
        "line": conditions_line(cond_first),
    }

    return {
        "dimension": dimension,
        "mechanism": DIMENSIONS[dimension]["mechanism"],
        "n_proxies": len(rows),
        "n_measured": len(objs),
        "rows": sorted(rows, key=key, reverse=True),
        "distribution": {
            "objective_name": spec.objective,
            "median": median,
            "n_positive": n_pos, "n_negative": n_neg,
            "sign_consistent": sign_consistent,
            "n_net_t_ge2": n_net_t2,
            "n_constructs": n_constructs,
            "independent": False, "preregistered": False,
            "cost_verified": cost_verified,
            "cost_verified_reason": cond_summary["cost_verified_reason"],
            "conditions": cond_summary,
            "best": _row_head(best),
            "worst": _row_head(worst),
        },
        "conditions": cond_summary,
        "dimension_conclusion": _dimension_conclusion(n_pos, n_neg, sign_consistent,
                                                      median, n_net_t2,
                                                      n_constructs=n_constructs),
    }


def _print_diagnostic(res: dict) -> None:
    dist = res["distribution"]
    print(f"=== 维度: {res['dimension']} ===")
    print(f"机制: {res['mechanism']}")
    print(f"代理族({res['n_proxies']} 个, 测得 {res['n_measured']}):")
    for r in res["rows"]:
        ne = f"{r['net_excess']:+.4f}" if r["net_excess"] is not None else "   None"
        nt = f"{r['net_t']:+.2f}" if r["net_t"] is not None else "   None"
        cov = f"{r['coverage']:.1%}" if r["coverage"] is not None else "   None"
        print(f"  {r['label']:<36} 净{ne}  净t{nt}  覆盖{cov}  {r['verdict']}")
    med = "None" if dist["median"] is None else f"{dist['median']:+.4f}"
    print(f"分布: 中位净超额={med}  正/负={dist['n_positive']}/{dist['n_negative']}  "
          f"同号={dist['sign_consistent']}  净t≥2={dist['n_net_t_ge2']}")
    print(f"维度结论: {res['dimension_conclusion']}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="v3 代理族诊断: 枚举维度代理族→测净边际→族分布")
    ap.add_argument("--dims", default="机构资金持续性,资金流追高,板块内相对强弱",
                    help="逗号分隔维度名(默认三个用户点名的维度)")
    ap.add_argument("--horizon", type=int, default=20, help="持有期(交易日)")
    ap.add_argument("--all", action="store_true", help="跑全部维度")
    args = ap.parse_args(argv)
    spec = CompositeSpec(horizon=args.horizon)
    dims = list(DIMENSIONS) if args.all else [d.strip() for d in args.dims.split(",") if d.strip()]
    definer = CompositeDefiner(spec=spec)  # 共享一个回测器: 数据只加载一次
    for d in dims:
        if d not in DIMENSIONS:
            print(f"[跳过] 未知维度: {d}")
            continue
        _print_diagnostic(run_dimension_diagnostic(d, spec=spec, definer=definer))
        print()


if __name__ == "__main__":
    main()
