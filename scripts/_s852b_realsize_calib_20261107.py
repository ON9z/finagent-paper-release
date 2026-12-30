# -*- coding: utf-8 -*-
"""`_s852` 的**真实规模标定**：自证是在 n=6/10/40、d=64 上做的，而 01:37 的真实跑是
`n=168, d=3584` 与 `n=28, d=18944`。小规模上成立的东西在 n=168 上**不一定**成立。

## 要回答的三件事（⛔ 都不看真实数据，全用合成件）

1. **ρ̂ 在大 n 下有没有偏？** 判据门限是 `ρ̂ ≥ 0.05`（`RHO_FLOOR`）。若 n=168 时
   注入 ρ=0.05 被读成 0.06+，那个门限就变成恒真；读成 0.03 ⇒ 门限结构性达不到。
2. **`T` 的经验 sd 还等于解析式 `√2/(d√npairs)` 吗？** `_s852` 用它做标定闸（0.7–1.3×），
   ⛔ 若真实规模下比率超界，01:37 会直接返回 rc=6「不可判」。
3. **q99 落在解析预期的位置吗？** `T` 在零假设下 ≈ `1/d + N(0, sd²)` ⇒ 期望 `q99 ≈ 1/d + 2.326·sd`。

⚠ 解析式：`cos(v_i,v_j) = ρ + (1−ρ)·⟨e_i,e_j⟩`（⛔ 不是 ρ²），`⟨e_i,e_j⟩ ~ N(0, 1/(d−1))`
⇒ `E[cos²] = ρ² + (1−ρ)²/d` ⇒ `E[ρ̂²] = ρ² + (1−ρ)²/d − 1/d = ρ² − (2ρ−ρ²)/d`。
⇒ 在 d=3584 上 ρ=0.05 的期望读数 **0.0497**（偏 −0.6%），ρ=0.20 读 **0.19975**（偏 −0.1%）。

零 GPU、只读合成。返回码：0 跑完 · 2 有判据没过。
"""
from __future__ import annotations

import importlib.util
import math
import pathlib
import sys

import numpy as np

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_spec = importlib.util.spec_from_file_location(
    "_s852", pathlib.Path(__file__).with_name("_s852_common_dir_20261107.py"))
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

CASES = [(168, 3584), (28, 18944)]
R, RHO_FLOOR = 16, S.RHO_FLOOR


def expected_rho(rho: float, d: int) -> float:
    return math.sqrt(max(0.0, rho ** 2 - (2 * rho - rho ** 2) / d))


def main() -> int:
    bad = []

    def check(name, cond, msg):
        print("  %-56s %s" % (name, "PASS" if cond else "FAIL  " + msg))
        if not cond:
            bad.append(name)

    for n, d in CASES:
        print("\n" + "=" * 78)
        print("真实规模：n=%d · d=%d · npairs=%d · 解析 sd(T) = %.3e"
              % (n, d, n * (n - 1) // 2, math.sqrt(2.0) / (d * math.sqrt(n * (n - 1) // 2))))
        print("=" * 78)

        nu = S.null_dist(n, d)
        T0 = float(np.mean(nu["T"]))
        sd0 = float(np.std(nu["T"], ddof=1))
        q99 = float(np.quantile(nu["T"], 0.99))
        sd_ana = math.sqrt(2.0) / (d * math.sqrt(n * (n - 1) // 2))
        ratio = sd0 / sd_ana
        q99_ana = 1.0 / d + 2.326 * sd_ana
        print("  白臂：T 均值 %.6e（1/d = %.6e，差 %+.2e）" % (T0, 1.0 / d, T0 - 1.0 / d))
        print("        sd 经验 %.3e vs 解析 %.3e ⇒ 比率 **%.3f×**" % (sd0, sd_ana, ratio))
        print("        q99 经验 %.6e vs 解析预期 %.6e（差 %.2f× sd）"
              % (q99, q99_ana, (q99 - q99_ana) / sd0))
        check("1/d 被复现（|差| ≤ 2·sd）", abs(T0 - 1.0 / d) <= 2 * sd0,
              "差 %.2e vs 2sd=%.2e" % (T0 - 1.0 / d, 2 * sd0))
        check("sd 比率落在 0.7–1.3（_s852 的标定闸）", 0.7 <= ratio <= 1.3,
              "比率 %.3f ⇒ 01:37 的真实跑会返回 rc=6「不可判」" % ratio)
        check("q99 在解析位置 ±3·sd 内", abs(q99 - q99_ana) <= 3 * sd0,
              "q99 偏离 %.2f·sd" % ((q99 - q99_ana) / sd0))

        print("\n  --- ρ̂ 的无偏性（秩 1 构造，⛔ 不是尖峰模型调幅） ---")
        for rho in (0.0, 0.05, 0.20):
            V = S.top_dirs(S._injected(n, d, R, rho, np.random.default_rng(20261108)),
                           ks=(1,))[1]
            rh = S.rho_hat(V)
            exp = expected_rho(rho, d)
            tol = max(0.01, 0.15 * max(rho, 1e-9)) if rho > 0 else 0.01
            print("    注入 ρ=%.2f ⇒ 期望 %.4f（解析）· 实测 **%.4f** · 差 %+.4f"
                  % (rho, exp, rh, rh - exp))
            if rho == 0.0:
                check("ρ=0 ⇒ ρ̂ ≈ 0（≤0.01，否则门限 0.05 无意义）", rh <= 0.01,
                      "ρ̂=%.4f ⇒ 白臂也有虚假共享" % rh)
            else:
                check("ρ=%.2f ⇒ ρ̂ 与解析期望差 ≤ %.3f" % (rho, tol), abs(rh - exp) <= tol,
                      "实测 %.4f vs 期望 %.4f" % (rh, exp))
                inside = rh >= RHO_FLOOR
                want = exp >= RHO_FLOOR
                check("ρ=%.2f ⇒ 门限判定与解析预期一致" % rho, inside == want,
                      "实测过门限=%s 而预期=%s" % (inside, want))

    print("\n=== 判读 ===")
    if bad:
        print("⚠ 未过 %d 条：%s" % (len(bad), " | ".join(bad)))
        print("⇒ ⛔ 01:37 之前必须先修 `_s852`；否则真实跑出的 rc=6 / 门限失效都会被读成数据性质。")
        return 2
    print("⇒ ✅ 真实规模下：`1/d`、经验 sd、q99、ρ̂ 无偏性 全部与解析一致"
          "（两组 (n,d) 都过）⇒ 01:37 的 rc 与 ρ̂ 可按原口径读。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
