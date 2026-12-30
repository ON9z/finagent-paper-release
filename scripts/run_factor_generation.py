"""因子生成闭环 CLI(立项B P1): 一键跑 LLM 提假设 → 沙箱 → 未来检测 → backtest_generated → 人审。

研究轨 record-only, observe-first: 产出只落 generated_factors/ 目录(审计 jsonl + rejected 库 + survived
JSON), **不自动接线** factor_hypotheses(那是 P3 人审动作)。见 docs/factor-generation-loop-design.md。

运行(重活, 前台跑):
  python -m scripts.run_factor_generation --count 5
  python -m scripts.run_factor_generation --count 10 --direction low --selection 0.20 --horizon 20
  python -m scripts.run_factor_generation --list  # 只看数据字典 + 已有因子, 不跑 LLM
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import factor_library as fl
from src.agent.factor_generator import FactorGenerator, summarize, DEFAULT_DB, DEFAULT_OUT


def main() -> int:
    ap = argparse.ArgumentParser(description="因子生成闭环 CLI")
    ap.add_argument("--count", type=int, default=5, help="本批生成候选数(默认 5)")
    ap.add_argument("--db", default=DEFAULT_DB, help="市场数据库路径")
    ap.add_argument("--out-dir", default=DEFAULT_OUT, help="生成产物目录(默认 generated_factors/)")
    ap.add_argument("--since", default="2018-01-01", help="回测起点(避开早期数据争议期)")
    ap.add_argument("--direction", choices=["high", "low"], default="high", help="选股方向(high=做多高值)")
    ap.add_argument("--selection", type=float, default=0.10, help="选股比例(默认 10%%)")
    ap.add_argument("--horizon", type=int, default=None, help="持有期天数(默认用 backtester.horizon)")
    ap.add_argument("--list", action="store_true", help="只打印数据字典+已有因子, 不跑 LLM")
    args = ap.parse_args()

    if args.list:
        print("=== 数据字典(raw_columns, 48 列) ===")
        for c in fl.raw_columns():
            print(f"  {c['name']:18s} [{c['family']}] {c['meaning']}"
                  + (f" ({c['unit']})" if c["unit"] else "")
                  + (f" ⚠{c['caveat']}" if c.get("caveat") else ""))
        print("\n=== 已有 28 因子(避免重复) ===")
        for f in fl.list_factors():
            print(f"  {f['name']:24s} {f.get('direction','?'):4s} {f.get('description','')[:80]}")
        return 0

    gen = FactorGenerator(db_path=args.db, out_dir=args.out_dir, since=args.since,
                          direction=args.direction, selection=args.selection, horizon=args.horizon)
    print(f"[factor_generation] 本批 {args.count} 条 | direction={args.direction} "
          f"selection={args.selection} horizon={args.horizon} since={args.since}")
    records = gen.generate(args.count)
    summarize(records)
    print(f"\n产物目录: {gen.out_dir.resolve()}")
    print(f"  - generation_audit.jsonl  (审计流水)")
    print(f"  - rejected/<sha256>.py     (被拒代码库)")
    print(f"  - survived/<name>_<ts>.json (存活候选, 待人审)")
    n_surv = sum(1 for r in records if r.get("status") == "survived")
    print(f"\n人审入口: 存活 {n_surv} 条在 survived/, 逐条读 rationale + verdict + failed_gates, "
          f"确认无未来函数且经济逻辑新后, 再走 P3 手动接入 factor_hypotheses。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
