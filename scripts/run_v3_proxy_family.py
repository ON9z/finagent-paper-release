"""V3 代理族诊断全量运行器。

对多个维度枚举代理族 → 逐一测净边际贡献(组合定义器口径) → 汇总族分布 → 维度级结论,
打印 stdout + 写 markdown 报告(docs/v3-proxy-family-diagnostic.md)。

用法(前台重活, 3 维度 28 代理约 60-90 分钟; 生产用 launch_v3_proxy_family.py 分离跑):
    python -m scripts.run_v3_proxy_family --dims 机构资金持续性,资金流追高,板块内相对强弱 --horizon 20
    python -m scripts.run_v3_proxy_family --all --horizon 20
"""
from __future__ import annotations

import argparse
import datetime

from src.agent.composite_definer import CompositeDefiner, CompositeSpec
from src.agent.proxy_family import DIMENSIONS, run_dimension_diagnostic


def render_markdown(results: list[dict], spec: CompositeSpec) -> str:
    lines = ["# V3 代理族诊断报告", "",
             f"- 生成时间: {datetime.datetime.now().isoformat(timespec='minutes')}",
             f"- 组合口径: selection={spec.selection}, horizon={spec.horizon}, "
             f"neutralize={spec.neutralize}, entry_lag={spec.entry_lag}, cost_scale={spec.cost_scale}",
             f"- 目标指标: {spec.objective}(净超额/持有期, 已扣动态成本)",
             ""]
    lines.append("## 维度级结论汇总")
    lines.append("")
    lines.append("| 维度 | 代理数 | 测得 | 中位净超额 | 正/负 | 同号 | 净t≥2 | 维度结论 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for r in results:
        d = r["distribution"]
        med = "—" if d["median"] is None else f"{d['median']:+.4f}"
        lines.append(f"| {r['dimension']} | {r['n_proxies']} | {r['n_measured']} | {med} | "
                     f"{d['n_positive']}/{d['n_negative']} | {d['sign_consistent']} | "
                     f"{d['n_net_t_ge2']} | {r['dimension_conclusion']} |")
    lines.append("")
    for r in results:
        lines.append(f"## {r['dimension']}")
        lines.append("")
        lines.append(f"> {r['mechanism']}")
        lines.append("")
        lines.append("| 代理 | 净超额 | 净t | 覆盖 | 判决 | 容量(选中股中位日成交额) |")
        lines.append("|---|---|---|---|---|---|")
        for row in r["rows"]:
            ne = "—" if row["net_excess"] is None else f"{row['net_excess']:+.4f}"
            nt = "—" if row["net_t"] is None else f"{row['net_t']:+.2f}"
            cov = "—" if row["coverage"] is None else f"{row['coverage']:.1%}"
            cap = (row.get("conditions") or {}).get("capacity_med_amount")
            cap_s = "—" if cap is None else f"{cap / 1e4:,.0f} 万"
            lines.append(f"| {row['label']} | {ne} | {nt} | {cov} | {row['verdict']} | {cap_s} |")
        lines.append("")
        # §5④: 附条件必须【出现在被读的输出里】, 且在维度结论之前 —— ⛔ 只挂在 dict 上不算。
        _c = r.get("conditions") or {}
        lines.append("> " + _c.get(
            "line", "⚠ 成本/容量附条件: **未测得**(旧结果无 conditions 段)"))
        lines.append("")
        lines.append(f"**维度结论**: {r['dimension_conclusion']}")
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="V3 代理族诊断全量运行器")
    ap.add_argument("--dims", default="机构资金持续性,资金流追高,板块内相对强弱",
                    help="逗号分隔维度名(默认三个用户点名的维度)")
    ap.add_argument("--horizon", type=int, default=20, help="持有期(交易日)")
    ap.add_argument("--all", action="store_true", help="跑全部维度")
    ap.add_argument("--out", default="docs/v3-proxy-family-diagnostic.md")
    args = ap.parse_args(argv)

    spec = CompositeSpec(horizon=args.horizon)
    dims = list(DIMENSIONS) if args.all else [d.strip() for d in args.dims.split(",") if d.strip()]
    definer = CompositeDefiner(spec=spec)  # 共享一个回测器: 数据只加载一次
    results: list[dict] = []
    for d in dims:
        if d not in DIMENSIONS:
            print(f"[跳过] 未知维度: {d}", flush=True)
            continue
        print(f"[开始] {d}", flush=True)
        r = run_dimension_diagnostic(d, spec=spec, definer=definer)
        results.append(r)
        print(f"[完成] {d}: {r['dimension_conclusion']}", flush=True)

    md = render_markdown(results, spec)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"\n报告已写: {args.out}", flush=True)


if __name__ == "__main__":
    main()
