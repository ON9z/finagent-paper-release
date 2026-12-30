# -*- coding: utf-8 -*-
"""前向影子门禁的**判据测试 + 喂靶**（2026-09-24）。

## 本文件守的四条【设计约束】，不是"功能对不对"
1. **三值**：`观测 < 阈值` ⇒ **未定**，⛔ 不是拒绝（⚠ 短窗口 FNR 83–95%）
2. **`c_upper` 无默认值** ⇒ 不传即抛（⚠ D1：它由【配置】决定，硬编码 = 假设配置不变）
3. **单位 = 观测数** ⇒ 折算函数单独，⛔ 不把月份混进判据
4. **无消费者** ⇒ 有人接了会红并提醒「这是行为变更」
"""

from __future__ import annotations

import ast
import pathlib as P
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent.forward_shadow_gate import (  # noqa: E402
    OBS_PER_MONTH, Verdict, ShadowInput, calendar_floor_obs,
    judge, min_obs_required,
)


def _mk(**kw):
    base = dict(symbol="600000", c_upper="2024-09-17", freq="M", obs=100,
                ic=0.05, direction_agrees=True)
    base.update(kw)
    return ShadowInput(**base)


# ───────── ① 三值：这是本文件最重要的一条 ─────────

def test_below_threshold_is_UNDECIDED_not_REJECT() -> None:
    """⭐ **回归锁**：`观测 < 阈值` ⇒ **未定**，⛔ **不是拒绝**。

    ⚠ 依据（`docs/_digest/verify-temporal-gate.md`）：**12 个月窗口下 FNR = 83–95%**
      ⇒ 短窗口下「不显著」是**预期结果**。
    ⚠ 而本项目自己早就写对了：`scripts/prereg_flow_chase_correction.py`
      逐字「未来交易日 <466(main) ⇒ **只记录不判定**」。
    ⇒ ⚠ **若这条变红 ⇒ 门禁退化成"头 12 个月杀光一切"。**
    """
    v, why = judge(_mk(obs=10), threshold_obs=100)
    assert v is Verdict.UNDECIDED, f"短窗口被判成 {v} ⇒ 会把所有早期候选杀光：{why}"
    assert "未定" in why


def test_above_threshold_with_disagreement_is_REJECT() -> None:
    """反向：**够样本 + 方向相反** ⇒ **必须拒绝**（⛔ 不是"未定"，那样门禁永不拒绝）。"""
    v, _ = judge(_mk(obs=500, direction_agrees=False), threshold_obs=100)
    assert v is Verdict.REJECT


def test_above_threshold_agreeing_positive_ic_is_PASS() -> None:
    v, _ = judge(_mk(obs=500, ic=0.03), threshold_obs=100)
    assert v is Verdict.PASS


@pytest.mark.parametrize("bad,expect", [
    (dict(obs=500, direction_agrees=None), Verdict.UNDECIDED),   # 方向判不了
    (dict(obs=500, ic=None), Verdict.UNDECIDED),                 # IC 未算
    (dict(obs=500, ic=-0.01), Verdict.REJECT),                   # IC ≤0
    (dict(obs=500, ic=0.0), Verdict.REJECT),                     # IC ==0 也算 ≤0
])
def test_boundary_branches(bad, expect) -> None:
    """⚠ 边界：**「判不了」与「不一致」必须分开** —— 前者是【未定】，后者才是拒绝。"""
    v, _ = judge(_mk(**bad), threshold_obs=100)
    assert v is expect, f"{bad} ⇒ 得 {v}，期望 {expect}"


# ───────── ② c_upper 无默认值 ─────────

def test_missing_c_upper_raises() -> None:
    """⚠⚠ **D1 的结论写进代码**：`c_upper` 无默认值。

    ⚠ 理由：实测 `src/agent/orchestrator.py:258` 是
      `provider=llm_cfg.get("provider", "deepseek")` ⇒ **provider 取自配置**
      ⇒ 不同 provider 的 `C_upper` **差 7 个月以上**（2024-09-17 vs 2025-04-28）
      ⇒ **硬编码 = 假设"配置永不改变"，而那个假设不会被任何仪表看着。**
    """
    with pytest.raises(TypeError):
        ShadowInput(symbol="600000", freq="M", obs=10, ic=0.0, direction_agrees=True)  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="c_upper"):
        _mk(c_upper="")


# ───────── ③ 单位 = 观测数 ─────────

def test_calendar_floor_converts_by_frequency() -> None:
    """折算必须**按频率**：24 个月 ⇒ 日频 ≈484 · 周频 ≈104 · 月频 24。"""
    assert abs(calendar_floor_obs(24, "M") - 24.0) < 1e-9
    assert abs(calendar_floor_obs(24, "D") - 484.0) < 1e-6      # 24 × 242/12
    assert abs(calendar_floor_obs(24, "W") - 104.0) < 1e-6      # 24 × 52/12
    # ⚠ 反例：若按月算，日频会低估 20 倍
    assert calendar_floor_obs(24, "D") > 20 * calendar_floor_obs(24, "M")


def test_min_obs_grows_as_icir_shrinks() -> None:
    """⚠ ICIR 越小 ⇒ 所需观测数越大（⚠ 且是**平方**关系）。"""
    a = min_obs_required(1.0, "M")
    b = min_obs_required(0.5, "M")
    assert b > a * 3.9, f"ICIR 减半应使所需观测数约增 4 倍（实得 {a} → {b}）"
    # ⚠ 反例：ICIR ≤0 ⇒ 必须抛（否则所需观测数无穷，静默给个假数）
    with pytest.raises(ValueError):
        min_obs_required(0.0, "M")


def test_min_obs_ABSOLUTE_ANCHOR() -> None:
    """⭐⭐ **绝对值锚 + 跨频率不变式**。

    ⚠⚠ **本测试的来历（含一次假发现）**：2026-09-24 我先"发现" `min_obs_required`
      「多乘了一个 `per_year`、放大约 20×」—— ⚠ **那是错的**：
      两式 `((z·√py)/icir)²` 与 `(z/icir)² × py` **代数恒等**。
      真正的差**只来自 z 的口径**（单尾 1.6449 vs 双尾 1.96）。
      ⚠ 我的「20×」来自**手算时拿日频的 242 去套月频** —— ⇒ **错在手算，不在代码。**
      ⇒ 教训：**宣称"抓到 bug"之前，先拿【自己的代码】把那个数跑出来。**
      ⚠ 而**本测试第一版也自己算错了**（用 `n/(242/12)` 把月频的年数算错）——
      那次失败**是测试错不是生产错**（差 √242 倍，量级恰好暴露两种错法）。

    **锚**：证据页 `docs/_digest/verify-temporal-gate.md` 逐字「要 80% power 需 **7.8 年**（ICIR 1.0）」
      ⇒ `T年 = ((1.96+0.8416)/1)² = 7.85` ✔ 与它吻合。
    **不变式**：同一个 ICIR ⇒ **年数相同、观测数不同**（⚠ 这条最能抓量纲错）。
    """
    # ⚠⚠ 本测试第一版**自己算错了**：我用 `n_m / (242/12)` 把【月频】的 n 换成年数，
    #   而 242/12 是【日频】的"每月观测数" ⇒ 月频一年是 **12 个月**，应除以 **12**。
    #   ⇒ ⚠ 那次失败**不是公式错，是测试错**（教训：改测试前先问「测试错还是生产错」）。
    #   ⚠ 差 15.7 倍 ≈ √242 —— 恰好暴露两种错法的量级差。
    PER_YEAR = {"D": 242.0, "W": 52.0, "M": 12.0}    # ⚠ 一周 52 周/一月 12 月，别拿日频的去套
    for freq in ("D", "W", "M"):
        n = min_obs_required(1.0, freq)
        t_years = n / PER_YEAR[freq]
        assert 7.5 <= t_years <= 8.2, (
            f"ICIR=1.0（{freq}频）应需约 **7.8 年**（证据页），实得 {t_years:.2f} 年（n={n}）"
            " —— ⚠ 若约 124 年 ⇒ 公式多乘了；若约 0.4 年 ⇒ 测试把年数算错了")
    # ⭐ **跨频率的不变式**：同一个 ICIR ⇒ **年数相同、观测数不同**（⚠ 这条最能抓量纲错）
    ys = [min_obs_required(1.0, f) / PER_YEAR[f] for f in ("D", "W", "M")]
    assert max(ys) - min(ys) < 0.1, f"三频率的【年数】必须一致（实得 {ys}）"


def test_obs_per_month_sanity() -> None:
    """242 个交易日/年 ⇒ 月频 20.17 个交易日 ⇒ ⚠ 24 个月 = 484 个观测。"""
    assert abs(OBS_PER_MONTH["D"] * 12 - 242) < 1e-9


# ───────── ④ 无消费者（故意会红） ─────────

def test_module_has_no_production_consumer_AS_DESIGNED() -> None:
    """⚠ **本模块【故意】不接生产** —— 若有人接了，这条会红，**提醒他这是行为变更**。

    ⚠ 设计：D5 逻辑门禁要挂的正是「前向影子入口」，而那要等本模块的数据接入/悲观填充/
      涨停判定做完、**且用户点头** ⇒ 那时才该红（⚠ 而红是这个测试**要**的效果）。
    """
    hits = []
    for p in (ROOT / "src").rglob("*.py"):
        if p.name == "forward_shadow_gate.py":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        if "forward_shadow_gate" in t or "ShadowInput" in t:
            hits.append(str(p.relative_to(ROOT)))
    assert not hits, (
        f"⚠ 前向影子门禁被接进了这些文件：{hits} ⇒ 它是【行为变更】，"
        "必须先拿用户点头（总账决定表第 2/6 行）。")
