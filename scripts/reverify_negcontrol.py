r"""F4-③ 负控收尾（1/3 → 3/3 + 汇总）—— 只读；⛔ 不改任何运行期行为。

⛔ 这不是新闸、不是新机制：它是 `docs/audit-20261005/LLM-AGENT-LANDING-VERDICT-20261005.md`
   §4 停止条件三件套里的第 ③ 件（判据逐字：「**负控 3/3 汇总落盘**」）。纯离线评估。

定义（出处逐字）
----------------
`docs/audit-staleness-20260925/deepseek-factor-llm-loop-20260928.md` §(5)：
> 「**负控：按日打乱横截面收益，重跑 N 候选，若仍有"通过"则评估/FDR 坏(a)**」

⚠ **本仓已落地的实现打乱的是【因子值】而不是【收益】**（`logs/tmp/_negative_control_v2.py`，09-28）
   ⇒ ⭐ 为使 3/3 与已落地的 1/3 **可比**，本脚本沿用【打乱因子值】口径。
   （两者都是合法零假设；打乱因子值更干净：`fwd_ret` 保持原样，只断开「因子秩 → 收益」的配对。）

已落地的 1/3（⛔ 不重跑，只对照）
-------------------------------
`logs/tmp/_negctrl_run.out` + `_negctrl_v2.out` 逐字：
    `短期反转 ret`（dir=low）⇒ **2 轮打乱后最大 |t| = 1.278** < 2 ⇒ 方向成立；
    而同因子正控值 = **1.119** ⇒ 打乱后比真因子还大 ⇒ 噪声与信号同量级。
⛔ 未跑：`size` 与 `amihud_illiq`（两次都因内存被杀）⇒ 本脚本补上 = 3/3。

⚠⚠ 为什么重写而不是复用 v2
--------------------------
v2 的 `fv = fv0[order]`（`order = np.lexsort((key, date_codes))`）**只有当 df 的行本来就按
`date` 分块时才等于「按日打乱」**。⚠ 若 df 是按 (code, date) 排的，则 `fv[0..n0-1]` 拿到的是
**最早那天**的因子值，却被贴在**别的日子**的行上 ⇒ **因子与日期整体错位**，而
⛔ 结果看起来完全正常（照常返回行、照常给 t）。
⭐ 而 v2 的自证（`np.lexsort` 跑一个 8 元素玩具数组）**对这个错法是瞎的** —— 它永远打印 ✅。
⇒ ⭐ 本脚本用**与行序无关**的构造（`shuffle_within_day`），并配**非玩具**的自证（见 `_self_test`）。

⚠⚠ 首跑订正（2026-10-05，20:12→20:17）
--------------------------------------
本脚本**第一次跑**，自检①就红了 —— ⭐ 而根因是**我自己的比较器**，⛔ 不是构造、⛔ 也不是那份 v2：
我用逐日 `(sum, sum², n)` 指纹 + `DataFrame.equals()` 去证明「只在日内重排」，
而**浮点求和是顺序相关的** ⇒ 日内重排会改掉最后几个 bit（实测最大**相对**差 2.8e-15），
逐位比较**必然**红（**假红**）。⚠ 实测复现：`logs/tmp/_repro_fp.py`
（每日多重集 `True` / `.equals()` `False` / `allclose(rtol=1e-12)` `True`）。
⇒ ⭐ 已换成**定义级、与顺序无关、无容差**的判据 `_day_multiset_key`（按 (日,值) 排序后逐位比较）。
⚠ 同一把尺子用在**两处**（自检① + 每轮运行期核对）—— ⭐ **两处都已改**（准则 17：只改一处
= 把看得见的噪声换成看不见的污染）。
⭐ 教训：**自检抓到的不一定是你以为的那个东西** —— 那次它抓的是**量具**，⛔ 不是被测物。

⚠⚠ 二跑订正（2026-10-05，20:2x）—— 同一个「比较器」坑的**第三种形态**
--------------------------------------------------------------------
换掉 `DataFrame.equals()` 之后**再跑**，自检①**仍然红** —— ⚠ 而根因**换了一个**：
`np.array_equal(a, b)` **默认下只要数组含任一 NaN 就返回 `False`**（实测：**同一数组自比**也 `False`）。
⭐ 真实面板的 `ret` 因送转断点置 NaN（`_load_qfq` 报 **2603 行**）⇒ 判据在真实数据上是坏的。

⇒ ⭐⭐ **最贵的那一半是它的反面**：② 「跨日打乱 ⇒ 判据有牙」在 NaN 下**恒 True** ⇒
   ⭐ **②是一条【假绿】** —— 而 ① 是假红。⚠ 同一个 `equal_nan` 缺失，在**两处方向相反**：
   一处把「没坏」显示成「坏了」，一处把「没牙」显示成「有牙」（准则 05：单向断言对放松方向失明）。

⚠⚠ **为什么我上一轮的"验证"没抓到**：`logs/tmp/_verify_fix.py` 用的是**自己造的合成数组（无 NaN）**
   ⇒ ⭐ **它证明的是「在没有 NaN 的数据上成立」，而真实数据的判别特征恰恰是 NaN**
   ⇒ 那次验证**什么都没证明**（准则 10：喂的样本必须带上真实数据的关键特征）。

⚠⚠ **第三处更贵**：运行期那条（`_day_multiset_key(fv_arr,…)` vs `_day_multiset_key(f_real…)`）
   同样缺 `equal_nan` ⇒ 对**每一个**候选都恒红 ⇒ ⭐ 每个候选都会被误判「构造坏了」而**作废**
   ⇒ ⭐ **即使让它跑完，也会对全部候选中止**（所以当时主动停掉是对的）。

✅ 修法：`equal_nan=True` 加在**三处**（自检① · 自检② · 运行期核对），⛔ 不是只加红的那一处
   （准则 17/23：修一类要全文复查，且要枚举"这条尺子该用在哪几处"）。
⭐ 自证：`logs/tmp/_verify_nanfix.py` —— **甲**含 NaN ⇒ ①真绿 · ②真红；**乙**去掉 NaN（换掉共因）
   ⇒ ②**也**红 ⇒ 分清「红是跨日造成的」· **丙**独立通路逐日 nan-aware 复核 ① · **丁**运行期那条绿
   ⇒ 四条全过才判「订正成立」。

怎么读
------
· 每个候选**先跑真因子**（未打乱）⇒ 与 09-28 正控记录对照（**已知答案点**，判据见
  `TOL_KNOWN_REL`：**符号相同** 且 **|Δ|/|记录| ≤ 25%**）
  ⇒ ⛔ 出带 ⇒ **量具未通过自检 ⇒ 打乱结果不可用**（本脚本会照实标出来，⛔ 不静默继续当没事）。
  ⚠ 原判据是「逐位复现（`2e-3`）」，**首跑即红**而根因**不是量具坏**：09-28 的记录与本次
  相隔 **7 天**，面板已延长（现到 `2026-09-30`）⇒ test 段边界移动 ⇒ 同一条代码路径本来就
  **不该**逐位复现 ⇒ ⭐ 这是「**用旧观测当现状**」那条教训的一个实例，已改相对带。
· 打乱后 `|test excess_t|` 应 < 2。有 ≥1 个超线 ⇒ **评估/FDR 坏 = (a)**。
· ⚠ 本设计是**方向性**检查，⛔ **不是标定过的 FDR 检验**：3 候选 × N 轮 = 3N 个零抽样，
  期望假阳性 ≈ 3N × 0.046 ⇒ **看到 0 个不构成「FDR 已校准」的证明**，
  只能说「**没观察到凭空造出的 alpha**」。⛔ 别把这句话写成更强的断言。

只读承诺
--------
⛔ 不写库 · ⛔ 不改被跟踪文件（打乱只在内存里）· ⛔ 不碰 `factor_trial_count.json`
（⛔ **不调 `bt.backtest()`** —— 它内含 `_increment_trial_count()`，会污染试验计数）。

用法
----
    <PY311> -X utf8 scripts/reverify_negcontrol.py [--shuffle 3]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ── 冻结口径（⚠ 与 ① 正控 / ② 合成正控逐字一致，⛔ 不许事后调）────────────
SINCE = "2018-01-01"
HORIZON = 20
SELECTION = 0.10
N_SHUFFLE = 3
SEED0 = 20260928          # ⚠ 与已落地的 1/3 同一起点 ⇒ 前 2 轮可与 1.278 逐字对照
# ⚠ 已知答案点容差（2026-10-05 改）：原为 2e-3「同代码路径 ⇒ 应几乎逐位复现」——
#   ⛔ **那个假设是错的**，且是首跑当场抓到的（`ret` |Δ|=3.26e-2，阈值 2e-3）。
#   根因：09-28 的 ① 记录与本次运行**相隔 7 天**，面板已延长（现在到 2026-09-30）
#   ⇒ OOS test 段（后 30%）的边界随之移动 ⇒ ⭐ 同一条代码路径**本来就不该**逐位复现。
#   ⭐ 改成**相对带 + 符号**：符号必须相同 且 |Δ|/|记录| ≤ 25%。
#   ⚠ 仍有牙：换条因子 / 换个 params 会差出**量级**，⛔ 不会落在 25% 里。
#   ⚠⚠ **一层无法排除的口径差**：09-28 记录**没写** `ret` 的 `params`（本脚本按 `{"days": 20}` 跑）
#      ⇒ 若当时用的是别的 days，这个 2.9% 的差里就有一部分是**参数差**，⛔ 我判不了 ⇒ 如实标「未核」。
TOL_KNOWN_REL = 0.25

# (中文名, factor_library 名, params, direction, 09-28 正控记录的 test excess_t)
CASES = [
    ("短期反转", "ret",          {"days": 20}, "low",  1.119),
    ("规模",     "size",         {},           "low",  1.759),
    ("非流动性", "amihud_illiq", {},           "high", 1.668),
]

OUT_TXT = ROOT / "docs" / "audit-20261005" / "F4-negcontrol-20261005.txt"
OUT_JSONL = ROOT / "logs" / "tmp" / "_negcontrol_rounds.jsonl"

# 数出来的闸必须断言【下界】（否则它塌到 1 也全绿，而它自己不知道）
MIN_CASES = 3
MIN_ROUNDS = 2


def _r6(x) -> str:
    if x is None:
        return "None"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    return "nan" if v != v else f"{v:.6f}"


def shuffle_within_day(f: np.ndarray, date_codes: np.ndarray, seed: int) -> np.ndarray:
    """把 `f` **在每一天内部**随机重排；⭐ 与 df 的行序无关（⛔ 不假设 df 已按日期排序）。

    ⭐ 构造：两个 `lexsort` 都以 `date_codes` 为**主键**（`np.lexsort` 里**最后一个键是主键**）
       o_idx = lexsort((arange(n), date_codes))     # 按日分组、日内按原位置升序
       order = lexsort((rng.random(n), date_codes)) # 按日分组、日内随机
       ⇒ ⭐ **两者的分日块边界必然一致**（同主键）⇒ `fv[o_idx] = f[order]` 即「日内随机重排」✓
    """
    n = f.shape[0]
    rng = np.random.default_rng(seed)
    o_idx = np.lexsort((np.arange(n), date_codes))
    order = np.lexsort((rng.random(n), date_codes))
    fv = np.empty(n, dtype=f.dtype)
    fv[o_idx] = f[order]
    return fv


def _day_multiset_key(v: np.ndarray, date_codes: np.ndarray) -> np.ndarray:
    """「只在日内重排」的**定义级**判据：按 (日, 值) 排序后的数组必须**逐位相同**。

    ⭐ 为什么⛔ 不用逐日 (sum, sum², n) 指纹（本脚本 2026-10-05 首跑的原版）：
      **浮点求和是顺序相关的** ⇒ 日内重排会把 sum 的最后几个 bit 改掉
      （实测最大**相对**差 2.8e-15），而 `DataFrame.equals()` 是**逐位**比较
      ⇒ **构造完全正确却报红**（假红）。⚠ 实测复现：`logs/tmp/_repro_fp.py`
      （每日多重集=True / `.equals()`=False / `allclose(rtol=1e-12)`=True）。
    ⭐ 本判据**精确且与顺序无关**：同一天内**相等的值可互换** ⇒ 排序后数组必然逐位相同；
      **跨日**打乱则必然不同 ⇒ ⭐ **双向都有牙**，且⛔ **不引入任何容差**
      （容差会给「放松」方向开一个口子 —— 而那正是判据要防的方向）。
    """
    # ⚠ `np.lexsort` 里**最后一个键是主键** ⇒ 这里按 (day 主, value 次) 排
    return v[np.lexsort((v, date_codes))]


def _self_test(date_codes: np.ndarray, f: np.ndarray) -> bool:
    """⭐ 喂已知【坏】样本，证明「日内」这个判据真的会红（准则10：机制要能自证）。"""
    ok = True
    ref = _day_multiset_key(f, date_codes)

    # 好样本：日内打乱 ⇒ 逐日多重集必须【逐位不变】
    # ⚠⚠ `equal_nan=True` **必须给**（2026-10-05 实测）：`np.array_equal` 默认下
    #    **只要数组含任一 NaN 就返回 False**（同一数组自比也 False）⇒ ① 会【假红】。
    #    真实面板的 `ret` 因送转断点置 NaN（`_load_qfq` 2603 行）⇒ 该判据在真实数据上是坏的；
    #    而合成数据**无 NaN** ⇒ 自检看不出来（这正是它第一遍在合成集上"全绿"的原因）。
    good = shuffle_within_day(f, date_codes, SEED0 + 999)
    same = np.array_equal(ref, _day_multiset_key(good, date_codes), equal_nan=True)
    print(f"   ① 日内打乱 ⇒ 逐日多重集逐位不变: {'✅ 是' if same else '⛔ 否（判据/构造坏了）'}")
    ok &= same

    # 坏样本：**跨日**打乱（全局随机）⇒ 必须【变红】
    rng = np.random.default_rng(SEED0 + 998)
    bad = f[rng.permutation(f.shape[0])]
    # ⚠⚠ 同一处坑的**反面**（⚠ 比 ① 的假红更危险）：不给 `equal_nan` 时，含 NaN 的两个数组
    #    **恒不等** ⇒ `changed` 恒 True ⇒ ②「判据有牙」是**白拿的假绿**。
    #    ⇒ ①②必须用**同一把** NaN 语义的尺子，否则一处假红、一处假绿，方向相反。
    changed = not np.array_equal(ref, _day_multiset_key(bad, date_codes), equal_nan=True)
    print(f"   ② 跨日打乱 ⇒ 逐日多重集**变红**: {'✅ 是（判据有牙）' if changed else '⛔ 否 ⇒ 恒真，判据无效'}")
    ok &= changed

    # 分日块边界一致性（o_idx 与 order 的日序必须逐位相同）
    n = f.shape[0]
    rng2 = np.random.default_rng(SEED0 + 997)
    o_idx = np.lexsort((np.arange(n), date_codes))
    order = np.lexsort((rng2.random(n), date_codes))
    bnd = bool((date_codes[o_idx] == date_codes[order]).all())
    print(f"   ③ 两个 lexsort 的分日块边界一致: {'✅ 是' if bnd else '⛔ 否'}")
    ok &= bnd

    # 打乱确实改了内容（⛔ 不做恒等置换）
    not_ident = not np.array_equal(good, f, equal_nan=True)
    print(f"   ④ 打乱非恒等置换: {'✅ 是' if not_ident else '⛔ 否'}")
    ok &= not_ident
    return ok


def _run(bt, df, fv: pd.Series, direction: str):
    """⛔ 不走 `bt.backtest()`（它写 `factor_trial_count.json`）；与 ① / ② 逐字同路。"""
    r, raw, _audit, _contract = bt._backtest_series(
        df, fv, SINCE, direction, SELECTION, HORIZON)
    res = bt._summarize_rows(r, raw, lags=HORIZON)
    te = res.get("test") if isinstance(res, dict) else None
    if not isinstance(te, dict) or "excess_t" not in te:
        return None
    return {"t": te.get("excess_t"), "ic": te.get("ic_mean"),
            "excess": te.get("excess_per_horizon"), "n_dates": te.get("n_dates")}


def main() -> int:
    n_shuffle = N_SHUFFLE
    if "--shuffle" in sys.argv:
        n_shuffle = int(sys.argv[sys.argv.index("--shuffle") + 1])

    import src.agent.factor_library as fl
    from src.agent.factor_backtester import FactorBacktester

    log = []

    def emit(s: str = "") -> None:
        print(s, flush=True)
        log.append(s)

    emit("=" * 78)
    emit("F4-③ 负控收尾（按日打乱因子值；重跑 N 候选）—— 只读")
    emit("=" * 78)
    emit(f"冻结口径: since={SINCE} · horizon={HORIZON} · selection={SELECTION} "
         f"· N_SHUFFLE={n_shuffle} · seed0={SEED0}")
    emit("-" * 78)

    t0 = time.time()
    bt = FactorBacktester(horizon=HORIZON)
    df = bt._data()["df"]
    emit(f"[{time.time()-t0:7.1f}s] 面板载入: shape={df.shape} "
         f"日期 {df['date'].min()} .. {df['date'].max()}")
    date_codes = df["date"].astype("category").cat.codes.to_numpy()
    emit(f"           日期分组数 = {int(date_codes.max()) + 1}")

    # ⚠ 信息性：df 是否按日期分块（v2 的隐患来源；本脚本不依赖它）
    sorted_by_date = bool((np.diff(date_codes) >= 0).all())
    emit(f"           df 行是否已按日期分块 = {sorted_by_date}"
         f"（⚠ 仅信息；本脚本的构造与行序无关）")

    emit("-" * 78)
    emit("自检（⭐ 喂已知坏样本，证明「日内」判据会红）")
    st_ok = _self_test(date_codes, fl.compute_factor(df, CASES[0][1], CASES[0][2]).to_numpy())
    emit(f"   自检总判: {'✅ 通过' if st_ok else '⛔ 未通过（下面的数不可用）'}")
    emit("-" * 78, )

    results = []
    instrument_ok = True
    for label, fac, params, direction, known_t in CASES:
        if fac not in fl.FACTORS:
            emit(f"⛔ {label} / {fac}: FACTORS 里没有 ⇒ 跳过（⛔ 不计入 3/3）")
            continue
        t1 = time.time()
        f_real = fl.compute_factor(df, fac, params)
        if not isinstance(f_real, pd.Series):
            f_real = pd.Series(np.asarray(f_real, dtype="float64"), index=df.index)
        rec = {"label": label, "factor": fac, "direction": direction,
               "known_t_0928": known_t, "rounds": []}

        got = _run(bt, df, f_real, direction)
        if got is None:
            emit(f"⛔ {label}: 真因子取不到 test.excess_t ⇒ 跳过")
            continue
        dev = abs(float(got["t"]) - known_t)
        rel = dev / max(abs(known_t), 1e-12)
        same_sign = (float(got["t"]) > 0) == (known_t > 0)
        ok_known = bool(rel <= TOL_KNOWN_REL and same_sign)
        instrument_ok &= ok_known
        rec["real_t"] = got["t"]
        rec["real_ic"] = got["ic"]
        rec["known_ok"] = ok_known
        rec["known_rel_dev"] = rel
        emit(f"[{time.time()-t1:6.1f}s] {label:<8s} {fac:<13s} dir={direction:<4s} "
             f"**真因子** t={_r6(got['t'])}  （09-28 记录 {known_t}，|Δ|={dev:.2e} "
             f"相对={rel:.1%} 同号={same_sign} "
             f"{'✅ 落在 25% 相对带内' if ok_known else '⛔ 出带 ⇒ 量具可疑'}）")

        for k in range(n_shuffle):
            t2 = time.time()
            fv_arr = shuffle_within_day(f_real.to_numpy(), date_codes, SEED0 + k)
            # ⭐ 每次打乱都当场核「只在日内动」（⚠ 与自检①【同一把尺子】—— 改一处必须两处都改）
            # ⚠⚠ `equal_nan=True` 同样**必须给**：真实因子含 NaN（`ret` 送转断点 2603 行）
            #    ⇒ 不给它这条检查对**每一个**候选都恒红 ⇒ ⛔ 每个候选都会被误判「构造坏了」而作废。
            if not np.array_equal(_day_multiset_key(fv_arr, date_codes),
                                  _day_multiset_key(f_real.to_numpy(), date_codes),
                                  equal_nan=True):
                emit(f"   ⛔ {label} 第 {k+1} 轮：逐日多重集变了 ⇒ 构造坏了，本候选作废")
                rec["rounds"] = []
                break
            g = _run(bt, df, pd.Series(fv_arr, index=df.index), direction)
            if g is None:
                emit(f"   ⛔ {label} 第 {k+1} 轮：取不到 test.excess_t")
                rec["rounds"] = []
                break
            rec["rounds"].append({"k": k + 1, "seed": SEED0 + k, "t": g["t"],
                                  "ic": g["ic"], "excess": g["excess"]})
            emit(f"   [{time.time()-t2:6.1f}s] {label} 第 {k+1} 轮打乱: "
                 f"t={_r6(g['t'])}  ic={_r6(g['ic'])}  （应 ≈0）")

        rs = rec["rounds"]
        if rs:
            rec["max_abs_t_all"] = max(abs(float(x["t"])) for x in rs)
            rec["max_abs_t_first2"] = max(abs(float(x["t"])) for x in rs[:2])
            rec["max_abs_ic"] = max(abs(float(x["ic"])) for x in rs if x["ic"] is not None) \
                if any(x["ic"] is not None for x in rs) else None
            rec["pass_flag"] = rec["max_abs_t_all"] > 2.0
        results.append(rec)
        emit("")

    # ── 汇总 ────────────────────────────────────────────────────────
    emit("=" * 78)
    emit("汇总（打乱后 |test excess_t| 应 < 2）")
    emit(f"{'候选':<10s} {'dir':<5s} {'真因子t':>9s} {'打乱max|t|(all)':>16s} "
         f"{'前2轮':>9s} {'打乱max|IC|':>12s}  超线?")
    n_eval = 0
    n_flag = 0
    for rec in results:
        if "max_abs_t_all" not in rec:
            continue
        n_eval += 1
        n_flag += int(bool(rec["pass_flag"]))
        emit(f"{rec['label']:<10s} {rec['direction']:<5s} {_r6(rec['real_t']):>9s} "
             f"{rec['max_abs_t_all']:>16.3f} {rec['max_abs_t_first2']:>9.3f} "
             f"{_r6(rec['max_abs_ic']):>12s}  {'⚠ 超线!' if rec['pass_flag'] else '✅'}")
    emit("-" * 78)
    emit(f"评测到的候选数 = {n_eval}（下界 {MIN_CASES}）· 打乱轮数/候选 = {n_shuffle}"
         f"（下界 {MIN_ROUNDS}）")
    if n_eval < MIN_CASES or n_shuffle < MIN_ROUNDS:
        emit("⛔ 未达下界 ⇒ **不构成 3/3 汇总**，本次读数不足以作答")
    emit(f"⭐ 负控超线 {n_flag} / {n_eval}")
    total_null = sum(len(r.get("rounds", [])) for r in results)
    emit(f"⚠ 判读：{total_null} 个零抽样里期望假阳性 ≈ {total_null * 0.046:.2f} 个 ⇒ "
         f"看到 0 个**不构成**「FDR 已校准」，只能说「未观察到凭空造出的 alpha」")
    if n_flag >= 1:
        emit("⛔ 有 |t|>2 ⇒ **评估/FDR 坏 = (a)**")
    emit(f"量具自检（① 已知答案点复现 ∩ ② 非玩具自检）: "
         f"{'✅ 通过' if (instrument_ok and st_ok) else '⛔ 未通过 ⇒ 本表的数不可信'}")
    emit(f"总耗时 {time.time()-t0:.1f}s")

    OUT_TXT.parent.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(log) + "\n", encoding="utf-8")
    with OUT_JSONL.open("w", encoding="utf-8") as fh:
        for rec in results:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"✅ 落盘 {OUT_TXT.name}（{len(OUT_TXT.read_bytes())} 字节）"
          f" · {OUT_JSONL.name}（{len(results)} 行）")
    return 0 if (st_ok and instrument_ok) else 4


if __name__ == "__main__":
    raise SystemExit(main())
