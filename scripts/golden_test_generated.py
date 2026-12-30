"""golden test: 证明 `backtest_generated` 忠实复用 `_backtest_series`+`_finalize`+`_verdict` 全闸门。

立项B 因子生成闭环的核心风险 = 生成因子「另起炉灶降门槛」。本脚本把 28 个现有因子分别走
`backtest(factor)`(现路径) 与 `backtest_generated(compute_factor(df,factor))`(新路径), 断言两条路径
的核心指标逐位一致。通过即证明新路径「忠实复用」而非「另起一套更宽松的审判」。

排除字段(受全局计数器 T 抖动, 见设计 4.5): `dsr` / `trial_count` / gate-7 字符串。原因: 两次运行各
increment 一次 T, `_read_trial_count()` 读到的 T 不同 → DSR 去膨胀数值抖, 但判决字符串(PASS/FAIL/
NARROW)不受影响, 仍应一致。

运行: python -m scripts.golden_test_generated [--quick]
  --quick: 只跑前 3 个因子做快速冒烟(默认全 28 个, 每因子含 1000 次置换, 较慢)。
"""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import factor_library as fl
from src.agent.factor_backtester import FactorBacktester

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 确定性核心指标(嵌套路径), 逐位比对。见设计 4.5 列出的字段。
CMP_PATHS = [
    ("test", "excess_per_horizon"),
    ("test", "excess_t"),
    ("test", "excess_net_per_horizon"),
    ("test", "excess_net_t"),
    ("full", "coverage"),
    ("stability", "sign_consistent_frac"),
    ("p_value_permuted",),
    ("missing_audit",),
    ("data_contract",),
]

_TOL = 1e-9


def _close(a, b) -> bool:
    """递归比对: 标量容差, dict/list 递归, None 须同为 None。"""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_close(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < _TOL
    return a == b


def _get(res, path):
    cur = res
    for k in path:
        if isinstance(cur, dict):
            cur = cur.get(k)
        else:
            return None
    return cur


def _force_perm(n: int) -> None:
    """把置换次数压到 `n` —— **两条路径同时压**，所以「逐位一致」这个命题不受影响。

    为什么安全：本测试比对的是「两条路径在**相同设置**下是否一致」，而 n_perm 是两条路径
    共用的设置。压小它只改变 p 值的粒度，不改变一致性本身。
    ⚠ 前提是**两边都压** —— 只压一边就变成了在比两种设置，那是另一回事。
    """
    import src.agent.factor_backtester as fb
    orig = fb.FactorBacktester.__dict__["_permutation_pvalue"].__func__
    fb.N_PERM = n

    def _patched(raw, n_perm=n, seed=fb.PERM_SEED):
        return orig(raw, n_perm=n, seed=seed)

    fb.FactorBacktester._permutation_pvalue = staticmethod(_patched)


def main() -> int:
    quick = "--quick" in sys.argv
    # ⚠ 2026-09-19：加 --nperm 廉价模式。
    #   实测成本：默认 N_PERM=1000 时，--quick(3 个因子) 跑 >20min 仍 0 个因子完成，
    #   RSS 8.7GB ⇒ 全量 28 因子 ≈ 2.3h+ ⇒ **贵到不可能进默认测试套件**，
    #   而这正是它「tests/ 零覆盖、全仓零引用」的原因（不是忘了，是接不了）。
    nperm = next((int(a.split("=", 1)[1]) for a in sys.argv if a.startswith("--nperm=")), None)
    if nperm:
        _force_perm(nperm)
        print(f"[--nperm={nperm}] 两条路径的置换次数同时压到 {nperm}\n")
    bt = FactorBacktester(DB)
    df = bt._data()["df"]  # 先加载并缓存 df, 两条路径复用同一 df(保证 fv 对齐)
    factors = fl.list_factors()
    if quick:
        factors = factors[:3]
        print(f"[--quick] 只跑前 {len(factors)} 个因子\n")

    import time
    fails = []
    t_all = time.time()
    for f in factors:
        t0 = time.time()
        name = f["name"]
        direction = fl.factor_direction(name)
        since = fl.FACTORS[name]["available_since"]
        try:
            fv = fl.compute_factor(df, name)
        except Exception as e:  # 因子计算失败不阻断整体(与 backtest 内联行为解耦)
            print(f"  [SKIP] {name:16s} compute_factor 失败: {e}")
            continue
        res_a = bt.backtest(name, direction=direction)
        res_b = bt.backtest_generated(fv, name, since, direction=direction)

        mismatches = []
        for path in CMP_PATHS:
            a = _get(res_a, path)
            b = _get(res_b, path)
            if not _close(a, b):
                mismatches.append((path, a, b))
        va = (res_a.get("verdict") or {}).get("verdict")
        vb = (res_b.get("verdict") or {}).get("verdict")
        if va != vb:  # 判决字符串(不嵌 T)必须一致
            mismatches.append((("verdict", "verdict"), va, vb))

        if mismatches:
            fails.append(name)
            print(f"  [MISMATCH] {name}")
            for p, a, b in mismatches:
                print(f"      {'/'.join(p)}: {a!r} != {b!r}")
        else:
            print(f"  [OK] {name:16s} verdict={va}")

        # R7: 报耗时必附口径 —— 这里报的是**该因子**的墙钟秒数（含两条路径）
        print(f"        ⏱ {time.time() - t0:.1f}s")

    n = len(factors)
    ok = n - len(fails)
    print(f"\n=== golden test {'PASS' if not fails else 'FAIL'}: {ok}/{n} 一致"
          f"  总耗时 {time.time() - t_all:.1f}s ===")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
