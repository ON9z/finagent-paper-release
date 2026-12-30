"""Gate 7 DSR 去膨胀试验次数 N 的回归测试（09-17 修 #8 · 2026-10-31 冻结）。

存在理由（两段）:
 ① **09-17 修 #8**：原实现用全局单调计数器 `_read_trial_count()` 作 N —— 每次 backtest() +1、只增不减。
    后果是**判决非确定性**: 同一因子同一口径, 判决随「历史上累计跑过多少次回测」漂移。实测 #366
    同一份「统一基线」文件里 98 行有 98 个不同的 T(286→386)。
 ② **2026-10-31 冻结（用户裁决「DSR 的 n_trials 冻结为批次常量」）**：修 #8 把 N 换成了
    `fl.independent_factor_count()` —— ⚠ 那是**活值**：库一长它就动（10-18 as-of 记录 T=**45**
    → 10-31 实测 T=**56**），而没有任何人裁决过。⇒ 本文件从今天起锁的是：N 是**字面量常量**，
    且必须等于**当年最新一条 as-of 记录**里的 T。

⭐⭐ 一条自证（写在这里是因为它决定本文件为什么改写）：旧断言
    `DSR_N_TRIALS == independent_factor_count()` 在常量**由该函数赋值**时是**恒真**的
    —— 它从 09-30 起一直在报绿，⛔ 却对「库变了几次」完全失明（判据恒真 = 没有判据）。
    下面换成读 as-of 记录，并配一条**已知坏样本**的负控。
"""
from __future__ import annotations

import inspect
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from src.agent import factor_backtester as fb
from src.agent.factor_library import FACTORS, NON_INDEPENDENT_FACTORS, independent_factor_count

_ASOF_PATH = Path(__file__).resolve().parents[1] / "docs" / "dsr-trials-asof.jsonl"


def _asof_records() -> list[dict]:
    """读 as-of 记录 —— 唯一产生者是 `scripts/record_dsr_trials_asof.py`（⛔ 不另写尺子）。"""
    assert _ASOF_PATH.exists(), f"⛔ 缺 as-of 记录文件 {_ASOF_PATH}"
    out = [json.loads(l) for l in _ASOF_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert out, f"⛔ {_ASOF_PATH} 是空的"
    return out


def _latest_for_year(records: list[dict], year: int) -> dict:
    rs = [r for r in records if int(r.get("year", -1)) == int(year)]
    assert rs, (
        f"⛔ {year} 年没有 DSR as-of 记录 —— 按用户 2026-10-18 批准的「每年 1 月重估」规则，"
        f"请跑 `python -X utf8 scripts/record_dsr_trials_asof.py --force`，再把该记录的 T 抄进 DSR_N_TRIALS"
    )
    return max(rs, key=lambda r: str(r.get("as_of", "")))


def _drift(frozen: int, ref: int) -> str | None:
    """漂移判据：None = 一致；否则返回**必须由人裁决**的说明。

    ⚠ 本文件只有这一把尺子：正控（当前年记录）与负控（已知坏样本）都走它。
    """
    if ref == frozen:
        return None
    dirn = "参照值大于冻结值" if ref > frozen else "参照值小于冻结值"
    return (
        f"DSR_N_TRIALS={frozen} 与参照值 T={ref} 不一致（{dirn}）⇒ 需要裁决："
        f"更新常量（并在台账记「为什么这次该动」），或说明为什么保持冻结"
    )


def test_drift_checker_detects_both_directions():
    """负控（准则「守卫要能自证」）：拿**已知坏样本**喂 `_drift`，两个方向都必须红。"""
    assert _drift(56, 56) is None
    assert _drift(56, 57) is not None, "⛔ 向上漂移漏判 —— 判据对「库增长」失明"
    assert _drift(56, 55) is not None, "⛔ 向下漂移漏判 —— 判据对「库缩小」失明"


def test_frozen_constant_is_not_a_live_readout():
    """结构性断言：常量必须是**整数字面量**，⛔ 不得再是 `fl.independent_factor_count()` 的别名。"""
    src = Path(fb.__file__).read_text(encoding="utf-8")
    m = re.search(r"^DSR_N_TRIALS\s*=\s*(.+)$", src, re.M)
    assert m, "⛔ 找不到 DSR_N_TRIALS 的赋值行"
    rhs = m.group(1).split("#", 1)[0].strip()
    assert rhs.isdigit(), (
        f"⛔ DSR_N_TRIALS 的右值不是整数字面量，而是 {rhs!r} —— "
        f"活值会让 T 随库增长自己漂移（2026-10-31 已裁决冻结）"
    )


def test_frozen_constant_matches_current_year_record():
    """常量必须等于**当年最新一条** as-of 记录里的 T（口径由冻结的计划文件决定，⛔ 不由 live 库决定）。"""
    rec = _latest_for_year(_asof_records(), datetime.now().year)
    note = _drift(fb.DSR_N_TRIALS, int(rec["T"]))
    assert note is None, note


def _lib_drift(recorded: int, live: int) -> str | None:
    """库漂移判据：None = 一致；否则返回**必须由人裁决**的说明。

    ⚠ 与 `_drift` 的分工（2026-10-31 加）：
      · `_drift` 比「常量 vs 记录的 `T`」—— 而记录的 `T` 是**常量的回声**（记录器 `:56` 读的就是常量）
        ⇒ 它只能抓「改了常量没重记」，⛔ 抓不到「库长了但没人重估」；
      · `_lib_drift` 比「记录里的**库快照** vs **今天的库**」⇒ 库一变就红。
    """
    if recorded == live:
        return None
    dirn = "库里多了" if live > recorded else "库里少了"
    return (
        f"as-of 记录里的 independent_factor_count={recorded} 与当前库 {live} 不一致"
        f"（{dirn} {abs(live - recorded)} 条）⇒ 需要一次显式裁决：重估并记一条 as-of，"
        f"或说明为什么不动 `DSR_N_TRIALS`"
    )


def test_lib_drift_checker_detects_both_directions():
    """负控（已知坏样本）：库漂移判据在**两个方向**上都必须红（准则 05：单向断言对放松方向失明）。"""
    assert _lib_drift(56, 56) is None
    assert _lib_drift(56, 57) is not None, "⛔ 库增长漏判 —— 判据对「加了因子」失明"
    assert _lib_drift(56, 55) is not None, "⛔ 库减少漏判 —— 判据对「删了因子/加了登记」失明"


def test_record_independent_count_matches_live_library():
    """⭐ 实质性判据（2026-10-31 加）：记录里的 `independent_factor_count` 必须等于**现在**的库。

    存在理由：`test_frozen_constant_matches_current_year_record` 比的是常量与记录里的 `T`，
    而 `T` 是**常量的回声** ⇒ 它对本文件的立身之本（「库变了几次」）**结构性失明**。
    这一条把比较对象换成两个**在不同时刻独立产生**的量：
      · 记录侧：`as_of` 那一刻的 `independent_factor_count`；
      · 现场侧：**此刻** `independent_factor_count()` 的返回值。
    """
    rec = _latest_for_year(_asof_records(), datetime.now().year)
    assert "independent_factor_count" in rec, (
        "⛔ 最新 as-of 记录缺 `independent_factor_count` 字段 ⇒ 本判据无法成立（⛔ 不是「通过」）")
    note = _lib_drift(int(rec["independent_factor_count"]), independent_factor_count())
    assert note is None, note


def test_non_independent_registry_is_sane():
    """⭐⭐ **反向断言**：登记表不许变成「永远允许」的空壳，也不许把库整个吃掉。

    ⚠ 这一条防的是**两个方向的腐烂**（准则 05）：
      · 表被清空 ⇒ 退化成旧口径 `len(FACTORS)` —— ⚠ 那就**不是**「独立假设数」了；
      · 表被乱填 ⇒ 独立数异常小 ⇒ ⚠ DSR 门槛被**悄悄放松**。
    """
    n_ind = independent_factor_count()
    assert len(NON_INDEPENDENT_FACTORS) > 0, (
        "⛔ 登记表空了 ⇒ 退化为 len(FACTORS)，不再是「独立假设数」（账本 `A13` 要的是 45 而非 48）")
    assert n_ind > 0, "⛔ 独立因子数算成了 0 ⇒ DSR 的 n_trials 无意义"
    assert n_ind < len(FACTORS), "⛔ 登记表把库整个吃掉了"
    # ⚠ 每条登记必须引一个**不同**的参考因子，且两者都真在库
    for f, (ref, why) in NON_INDEPENDENT_FACTORS.items():
        assert f != ref, f"⛔ {f} 的参考因子是它自己"
        assert f in FACTORS and ref in FACTORS, f"⛔ {f} 或 {ref} 不在库"
        assert why.strip(), f"⛔ {f} 缺依据（⛔ 不许登记无理由的非独立）"


def test_n_trials_is_a_constant_not_the_counter():
    """gate 里用的必须是常量, 不能再读全局计数器。

    以源码断言(而非直接调用 _verdict)是因为 _verdict 需要完整回测上下文;
    这里只锁「不变量」: `_read_trial_count` 不得再出现在 _verdict 的源码里。
    """
    src = inspect.getsource(fb._verdict)
    assert "_read_trial_count()" not in src, (
        "_verdict 又回退到全局单调计数器了 —— 判决将再次非确定性(修 #8 回归)"
    )
    assert "DSR_N_TRIALS" in src, "_verdict 未使用 DSR_N_TRIALS"


def test_counter_still_exists_but_is_not_the_dsr_input():
    """全局计数器保留(作为「跑过多少次回测」的统计量), 但不再是 DSR 的输入。"""
    assert callable(fb._read_trial_count)
    assert callable(fb._increment_trial_count)


def test_dsr_is_deterministic_across_calls():
    """同一输入连算两次必须同值(与「历史跑了多少次」无关)。"""
    kw = dict(sr=0.55, n_obs=60, skew=0.0, kurt=3.0)
    a = fb._deflated_sharpe(**kw, n_trials=fb.DSR_N_TRIALS)
    b = fb._deflated_sharpe(**kw, n_trials=fb.DSR_N_TRIALS)
    assert a == b


@pytest.mark.parametrize("n", [33, 99, 386])
def test_dsr_monotonic_in_n(n):
    """DSR 随 N 单调不增(试验越多、越该打折) —— 保证「过度惩罚」方向的判断成立。"""
    lo = fb._deflated_sharpe(sr=0.55, n_obs=60, skew=0.0, kurt=3.0, n_trials=n)
    hi = fb._deflated_sharpe(sr=0.55, n_obs=60, skew=0.0, kurt=3.0, n_trials=n * 4)
    assert lo >= hi


@pytest.mark.parametrize("n_trials", [33, 99, 386])
def test_dsr_returns_probability_in_range(n_trials):
    """返回值必须是合法概率或 None(数据不足) —— 防止公式被改出 NaN/越界。"""
    v = fb._deflated_sharpe(sr=0.55, n_obs=60, skew=0.0, kurt=3.0, n_trials=n_trials)
    assert v is None or 0.0 <= v <= 1.0

