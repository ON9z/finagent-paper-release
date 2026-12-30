r"""F4-② 合成正控（synthetic positive control）—— 只读；⛔ 不改任何运行期行为。

⛔ 这不是「再测一遍经典因子」。

为什么需要它（分辨两个互斥的解释）
--------------------------------
`logs/tmp/_poscontrol_result.txt`（2026-09-28）实测：5 个学界公认 A 股因子在
【OOS test 段】的 `abs(t) > 2` 上 **0/5 通过**，而同一笔**证伪了「评估器坏了」**
（`规模 size` 在 OOS 下复现历史记录的 `~1.8`，与 `docs/_digest/e2aba827.md:1004`
的 `7.14 ÷ 3.9 ≈ 1.8` 几乎相同）。⇒ 0/5 有两种互斥解释，那一笔分不开：

  (甲) 这些因子在**本数据 / 本 horizon** 上**真的没有 OOS alpha**；
  (乙) 这套回测+汇总管线在**本数据**上的**功效不足**（`abs(t)>2` 结构性不可达）。

本脚本产出**第三个量**来分辨它们：把一支**信号强度已知**的因子注入同一条管线，
看它读出多少 t —— ⛔ 不是「通过 / 不通过」，而是一条**功效曲线**。

方法
----
构造 `synth = ρ · z_t(fwd_ret) + √(1-ρ²) · ε`（`ε` = 固定种子标准正态，逐行）。
`fwd_ret` 用**与 `_backtest_series` 逐字相同**的口径在 df 上算出（同两个 helper），
故 ρ=1 时 `synth` == 该股该日前向 h 日收益的**横截面 z 值** ⇒ 选中的十分位 = 真·最高收益组。
ρ 扫描 {1.0, 0.3, 0.1, 0.03, 0.0}，方向 `high`（`ρ·z` 越大 ⇒ 前向收益越高）。

怎么读
----
· ρ=1.0  ⇒ **plumbing 自检**：若这里也读不出 t，说明是**管线本身**坏了（而非因子没信号）。
· ρ=0.0  ⇒ **同管线内置负控**：纯噪声 ⇒ test `excess_t` 应 ≈ 0。
· 曲线给出**检出下限 ρ\*** —— 「本数据上，多大强度的 OOS 信号才够 `abs(t)>2`」。
  ⭐ 若 ρ\* 很小（≤0.1）而真因子 0/5 ⇒ 支持 (甲)；
  ⭐ 若 ρ\* 很大（≥0.3，即连 ρ=0.3 都读不出）⇒ 支持 (乙)，此时「因子一直判 Fail」里
     有相当一部分是**功效问题**，⛔ 不是因子问题。
· ⚠⚠ **第三读法（2026-10-05 首跑实测后补）**：若 t 对 ρ **被压平**
  （ρ=1.0⇒22.2 而 ρ=0.03⇒20.2，IC 差 41 倍 t 只差 1.1 倍）⇒ 见文末「尺度不变性诊断」。
  此时 `|t|>2` 是一道**只分「有/无」的退化闸**。⚠ 机制是**三项**（实测：mean 比 36.9↑ ·
  std 比 12.7↑ · n_eff 比 ≈0.14↓，三项方向相反几近抵消），⛔ **不是**「mean 与 std 同比例」
  那一句简写 —— 那句话曾印在本脚本的输出里，2026-10-05 已订正。
  ⚠ 它**能**答 (甲)/(乙)（弱信号也达阈 ⇒ 不是功效问题），
  ⛔ 但**不能**把本表读成「|t| 随信号强度单调」的标定 —— 本脚本不打那个包票。

⛔ 边界（照实）
-------------
· 这是**管线 / 功效**对照，⛔ **不是** leakage-oracle 检查：它**故意**用未来信息，
  而「含前视的因子应被 gate 拒绝」是**另一条**检查（见
  `docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md` §3-F4 第三项），本脚本不碰。
· ⛔ 不重跑 ① 正控（上引文件已判「评估器没坏」）。
· 只读数据库；⛔ 不写任何表；⛔ 不落生成物进被扫描的命名空间。

用法：python -X utf8 scripts/synthetic_positive_control.py [--rho 0.3 0.1]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.factor_backtester import (  # noqa: E402
    FactorBacktester,
    _add_calendar_aligned_forward,
    _sellable_exit_close,
)

# ── 冻结口径（与 ① 正控逐字相同；⛔ 改了就不再与 0/5 可比）───────────────
SINCE = "2018-01-01"
HORIZON = 20
SELECTION = 0.10
DIRECTION = "high"
RHOS = (1.0, 0.3, 0.1, 0.03, 0.0)
SEED = 20261005

# 数出来的闸必须断言【下界】：功效曲线至少这么多点才叫曲线
N_MIN_RHO_POINTS = 5


def _f(x, nd: int = 6) -> str:
    """安全格式化：None/NaN 不打成 'nan'（⚠ `!s:.6` 会把 str 截成 6 个字符，不能用）。"""
    if x is None:
        return "None"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if v != v:
        return "nan"
    return f"{v:.{nd}g}"


def _avail_gb() -> float | None:
    try:
        import psutil  # 仓里可能没装
        return psutil.virtual_memory().available / 1e9
    except Exception:
        return None


def build_fwd_ret(df: pd.DataFrame) -> pd.DataFrame:
    """用与 `_backtest_series` 逐字相同的序列算 fwd_ret，返回 df[date>=SINCE] 的子表。

    ⚠ 顺序必须与 `_backtest_series` 一致：先 `date>=since` 过滤，再前向对齐，再可卖出收盘。
       `_add_calendar_aligned_forward` 的 (code,pos) merge 用的是被过滤后 df 自己的日历
       ⇒ 对 date>=since 的行，结果与不过滤时相同（相对偏移不变）。

    ⚠⚠ 2026-10-05 实伤（ρ=1 自检当场抓到）：`_add_calendar_aligned_forward` 的
       **`df.merge(...)` 会把 index 重置成 RangeIndex** ⇒ 本表**不再带 df 的原始标签**。
       任何「按标签写回 df」的动作都必须先存标签，⛔ 否则会写到 df 的前 N 行
       （= 2016-2017 段）而不是 date>=SINCE 段 ⇒ **因子整片落错行**，而 IC 只是变得≈0，
       ⛔ **不报错**（ρ=1 时实测 mean_IC=−0.0019 而非 ~1.0，见本脚本的文件头）。
    """
    d = df[df["date"] >= SINCE].copy()
    d["_orig_idx"] = d.index          # ⚠ merge 前存标签（见 docstring 的实伤）
    d = _add_calendar_aligned_forward(d, HORIZON, 1)
    d["fwd_close"] = _sellable_exit_close(d, HORIZON)
    d["fwd_ret"] = d["fwd_close"] / d["entry_open"] - 1.0
    return d


def place_fv(df: pd.DataFrame, d: pd.DataFrame, s: pd.Series) -> pd.Series:
    """把横截面序列 `s` 按**原始 df 标签**放回 df 的行序；带回写自检。

    ⭐ 自检（准则10：机制要能自证）：非空个数必须一致，且非空位置必须**全在 date>=SINCE 段**。
       ⛔ 少了这两条，上面那个 merge 重置 index 的错会**静默**过（IC≈0 而无异常）。
    """
    fv = pd.Series(np.nan, index=df.index, dtype=float)
    fv.loc[d["_orig_idx"].to_numpy()] = s.to_numpy()
    n_src = int(s.notna().sum())
    n_got = int(fv.notna().sum())
    assert n_got == n_src, f"⛔ fv 回写丢值: 源 {n_src} → 落 {n_got}"
    assert n_got > 0, "⛔ fv 全空"
    assert bool((df.loc[fv.notna(), "date"] >= SINCE).all()), \
        "⛔ fv 落到了 date<SINCE 的行上（merge 重置 index 的老病）"
    return fv


def cross_sectional_z(s: pd.Series, dates: pd.Series) -> pd.Series:
    g = s.groupby(dates)
    mu = g.transform("mean")
    sd = g.transform("std").replace(0.0, np.nan)
    return (s - mu) / sd


def main() -> int:
    rho_list = RHOS
    if "--rho" in sys.argv:
        i = sys.argv.index("--rho")
        rho_list = tuple(float(x) for x in sys.argv[i + 1:])
        if not rho_list:
            print("--rho 后面没有值", file=sys.stderr)
            return 2

    av = _avail_gb()
    print("=" * 78)
    print("F4-② 合成正控（synthetic positive control）")
    print("=" * 78)
    print(f"冻结口径: since={SINCE} · horizon={HORIZON} · selection={SELECTION} · "
          f"direction={DIRECTION}")
    print(f"rho 扫描: {rho_list}   seed={SEED}")
    print(f"可用内存: {'%.2f GB' % av if av is not None else '未知(psutil 不可用)'}")
    print("-" * 78, flush=True)

    t0 = time.time()
    bt = FactorBacktester(horizon=HORIZON)
    df = bt._data()["df"]
    print(f"[{time.time()-t0:7.1f}s] 面板载入: shape={df.shape} "
          f"日期 {df['date'].min()} .. {df['date'].max()}", flush=True)

    t1 = time.time()
    d = build_fwd_ret(df)
    z = cross_sectional_z(d["fwd_ret"], d["date"])
    print(f"[{time.time()-t1:7.1f}s] 前向收益 + 横截面 z 完成: "
          f"rows={len(d)}  fwd_ret 非空={int(d['fwd_ret'].notna().sum())}  "
          f"z 非空={int(z.notna().sum())}", flush=True)

    rng = np.random.default_rng(SEED)
    rows = []
    for rho in rho_list:
        ts = time.time()
        if rho >= 1.0:
            s = z
        else:
            eps = pd.Series(rng.standard_normal(len(d)), index=d.index)
            s = rho * z + np.sqrt(max(0.0, 1.0 - rho * rho)) * eps

        fv = place_fv(df, d, s)

        r, raw, _audit, _contract = bt._backtest_series(
            df, fv, SINCE, DIRECTION, SELECTION, HORIZON)
        del fv
        res = bt._summarize_rows(r, raw, lags=HORIZON)
        del raw

        te = res.get("test", {}) or {}
        fu = res.get("full", {}) or {}
        ic_mean = float(pd.Series(r["ic"]).mean()) if len(r) else float("nan")
        rec = {
            "rho": rho,
            "n_days_all": int(fu.get("n_dates", len(r))),
            "n_days_test": int(te.get("n_dates", 0)),
            "test_excess_t": te.get("excess_t"),
            "test_excess": te.get("excess_per_horizon"),
            "full_excess_t": fu.get("excess_t"),
            "mean_ic": ic_mean,
            "coverage": te.get("coverage"),
            # ── 2026-10-05 补：诊断「t 对 ρ 的响应被压平」────
            # ⚠ 首跑实测 t(1.0)=22.2 而 t(0.03)=20.2（IC 差 40 倍，t 只差 1.1 倍）
            #   ⇒ 两种互斥解释必须分开：(a) 估计量本身**尺度不变**（mean 与 std 同比例）
            #      ⇒ 那么 `|t|>2` 是一道只分「有/无信号」的退化闸；(b) 读数有伪影。
            #   分开它们只需把**分子(mean)与分母(std)分别打出来**。
            "test_excess_std": te.get("excess_std"),
            "test_t_naive": te.get("excess_t_naive"),
            "test_n_eff": te.get("n_eff"),
            "test_top_ret": te.get("top_ret"),
            "test_bench_ret": te.get("bench_ret"),
        }
        rows.append(rec)
        print(f"[{time.time()-ts:7.1f}s] rho={rho:<5} "
              f"test_t={rec['test_excess_t']}  full_t={rec['full_excess_t']}  "
              f"mean_IC={ic_mean:.4f}  n_days={rec['n_days_all']}", flush=True)
        print(f"            超额mean={_f(rec['test_excess'])}  std={_f(rec['test_excess_std'])}  "
              f"naive_t={_f(rec['test_t_naive'])}  n_eff={rec['test_n_eff']}  "
              f"top={_f(rec['test_top_ret'])}  bench={_f(rec['test_bench_ret'])}", flush=True)
        del r, res

    print("-" * 78)
    print("功效曲线（检出 = |test excess_t| > 2）")
    print(f"{'rho':>6} | {'test_t':>9} | {'full_t':>9} | {'mean_IC':>8} | 检出")
    detected = 0
    for rec in rows:
        tt = rec["test_excess_t"]
        hit = tt is not None and abs(tt) > 2.0
        detected += int(hit)
        print(f"{rec['rho']:>6} | {tt!s:>9} | {rec['full_excess_t']!s:>9} | "
              f"{rec['mean_ic']:>8.4f} | {'✅' if hit else '—'}")
    print("-" * 78)

    # 数出来的闸必须断言【下界】（否则它塌到 1 也全绿）
    n = len(rows)
    print(f"评测到的 rho 点数 = {n}（下界 {N_MIN_RHO_POINTS}）")
    if n < N_MIN_RHO_POINTS:
        print("⛔ 点数不足下界 ⇒ 不构成功效曲线，本次读数不足以作答", file=sys.stderr)
        return 3

    # ρ=1 的 plumbing 自检：IC 必须接近 1
    rho1 = next((x for x in rows if x["rho"] >= 1.0), None)
    if rho1 is None:
        print("⚠ 未评测 rho=1.0 ⇒ 缺 plumbing 自检", file=sys.stderr)
    else:
        ok = rho1["mean_ic"] > 0.99 and (rho1["test_excess_t"] or 0) > 2.0
        print(f"plumbing 自检（rho=1.0 ⇒ mean_IC≈1 且 test_t>2）: "
              f"{'✅ 通过' if ok else '⛔ 未通过 ⇒ 先查管线，别解释因子'}")

    rho0 = next((x for x in rows if x["rho"] <= 0.0), None)
    if rho0 is not None:
        tt0 = rho0["test_excess_t"]
        tag = "✅ 干净" if (tt0 is not None and abs(tt0) <= 2.0) else "⚠ 噪声段也超阈"
        print(f"内置负控（rho=0.0 ⇒ 纯噪声）: test_t={tt0}  {tag}")

    # ── 尺度不变性诊断（2026-10-05 加）──────────────────────────────────
    # ⚠ 判据会不会恒真（准则06）：若 t 对 ρ 的响应被压平，则 `|t|>2` 只分「有/无信号」，
    #    ⛔ 不能用来比较信号强弱。分开 (a) 尺度不变 vs (b) 伪影，看【分子 mean】与【分母 std】。
    nz = [x for x in rows if x["rho"] > 0.0]
    if len(nz) >= 2:
        hi = max(nz, key=lambda x: x["rho"])
        lo = min(nz, key=lambda x: x["rho"])
        def _ratio(a, b):
            if a is None or b is None or b == 0:
                return None
            return a / b
        r_ic = _ratio(hi["mean_ic"], lo["mean_ic"])
        r_mean = _ratio(hi["test_excess"], lo["test_excess"])
        r_std = _ratio(hi["test_excess_std"], lo["test_excess_std"])
        r_t = _ratio(hi["test_excess_t"], lo["test_excess_t"])
        # ⚠ 第三项：`t ≈ (mean/std)·√n_eff` 里的 √n_eff —— 2026-10-05 实测它【反向】动
        r_neff = _ratio(hi["test_n_eff"], lo["test_n_eff"])
        print("-" * 78)
        print(f"尺度不变性诊断（ρ={hi['rho']} 对 ρ={lo['rho']} 的比值）")
        print(f"  IC 比   = {_f(r_ic, 4)}   ← 信号强度真比")
        print(f"  超额mean比 = {_f(r_mean, 4)}   ← 分子")
        print(f"  超额std比  = {_f(r_std, 4)}   ← 分母")
        print(f"  n_eff 比   = {_f(r_neff, 4)}   ← 有效独立观测数（⚠ 它【反向】动）")
        print(f"  t 比       = {_f(r_t, 4)}   ← 期望 ≈ mean比（若 std 不随信号动）")
        if r_t is not None and r_ic is not None and r_ic > 4 and r_t < 2:
            print("  ⚠ t 比≈1 而 IC 比≫1 ⇒ ⭐ **估计量在信号强度上被压平**。")
            print("     ⚠ 机制 = **三项**（2026-10-05 实测）—— ⛔ 不是「mean 与 std 同比例」"
                  "那一句简写：")
            print(f"        分子 mean 比 = {_f(r_mean, 3)} ↑ · 分母 std 比 = {_f(r_std, 3)} ↑ · "
                  f"n_eff 比 = {_f(r_neff, 3)} ↓")
            print("        t ≈ (mean/std)·√n_eff ⇒ 三项【方向相反】几近抵消 ⇒ t 被压平。")
            print(f"     ⟹ 本读数**能**答 (甲)/(乙)（0.024 量级 IC 可达 |t|>2）；")
            print(f"     ⛔ **不能**把本表当「|t| 随信号强度单调」的标定，"
                  f"⛔ 也不能把某个 ρ 称为**标定过的**检出下限 ρ*。")
        elif r_mean is not None and r_t is not None and abs(r_t - r_mean) / max(r_mean, 1e-9) > 0.5:
            print("  ⚠ t 比与 mean 比差 >50% ⇒ 分母(std)也随信号动 ⇒ 解释前先查 std 那条")
        else:
            print("  ✅ t 比≈mean 比 ⇒ 估计量按预期随信号放大")

    print(f"总耗时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
