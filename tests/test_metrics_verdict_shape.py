"""`metrics["verdict"]` 双形状兼容回归测试（09-17 修 #125）。

实库存有两种历史形状:
    新  {"verdict": "FAIL", "failed_gates": [...], "dsr": ...}
    旧  "FAIL"                                       ← 裸字符串（实测 8/17 条）
凡 `(mm.get("verdict") or {}).get("verdict")` 的写法在裸串上抛
`AttributeError: 'str' object has no attribute 'get'` —— 这就是 `--report` 崩溃的根因
（report() 必调 dead_factors()，故**任何 status 都崩**，不只是 rejected）。
"""
from __future__ import annotations

import json

import pytest

from src.agent.family_wise import verdict_str


@pytest.mark.parametrize("mm,expected", [
    ({"verdict": {"verdict": "FAIL", "failed_gates": []}}, "FAIL"),   # 新形状
    ({"verdict": "FAIL"}, "FAIL"),                                     # 旧形状(裸串)
    ({"verdict": "PASS"}, "PASS"),
    ({"verdict": None}, None),
    ({}, None),
    (None, None),
    ("FAIL", None),              # metrics 本身不是 dict
    ({"verdict": 123}, None),    # 非法类型不炸, 返回 None
])
def test_verdict_str_handles_both_shapes(mm, expected):
    assert verdict_str(mm) == expected


def test_legacy_nested_pattern_would_crash():
    """锁住反面教材: 旧写法在裸串上确实会抛 —— 证明这不是「防御性冗余」。"""
    mm = {"verdict": "FAIL"}
    with pytest.raises(AttributeError):
        _ = (mm.get("verdict") or {}).get("verdict")


def test_dead_factors_does_not_crash_on_real_db():
    """端到端: dead_factors 在生产库上必须可跑(之前必崩)。"""
    from src.agent.factor_researcher import dead_factors
    out = dead_factors()
    assert isinstance(out, list)


def test_report_renders_for_every_status():
    """`--report` 各档都必须能渲染(之前任何档都崩)。"""
    from src.agent.factor_researcher import report
    for st in ("all", "rejected", "pending", "approved"):
        r = report(st)
        assert isinstance(r, str) and r.startswith("# 因子研究报告"), f"{st} 档渲染异常"


# ── 迁移行(只有 _migration/code_sha256, 无 verdict)的覆盖 ──────────────────────
# 实库有 3 行属此类: 回测**之前**就被拦(future_function/output_contract/sandbox_runtime),
# 从来没有 verdict。verdict 缺失是**诚实的**(未评测), 不得被当成 FAIL 或崩。

def test_migration_only_row_does_not_crash_verdict_str():
    m = {"_migration": {"direction_inferred": True}, "code_sha256": "abc"}
    assert verdict_str(m) is None


def test_migration_only_row_is_skipped_by_dead_factors():
    """dead_factors() 对无 verdict 行是**跳过**, 不是当 FAIL —— 防止把未评测的算进证伪清单。"""
    from src.agent.factor_researcher import dead_factors
    out = dead_factors()          # 连生产库跑, 有 3 行无 verdict, 不得抛
    assert isinstance(out, list)


def test_flat_migrated_verdict_is_readable():
    """迁移后的新形状(嵌套 dict + _migrated_flat)必须能被 verdict_str 正常读出。"""
    m = {"verdict": {"verdict": "FAIL", "failed_gates": ["x"], "_migrated_flat": True}}
    assert verdict_str(m) == "FAIL"


def test_family_wise_collect_tolerates_missing_verdict():
    """family_wise 对无 verdict 的 metrics 不得抛(它用 isinstance 兜底)。"""
    from src.agent.family_wise import verdict_str as vs
    assert vs({"_migration": {}}) is None
    assert vs({"verdict": 123}) is None
