# -*- coding: utf-8 -*-
"""G-4 walk-forward runner 的纯函数守卫 —— 只测 `make_windows / describe`。

用户 2026-10-18 裁决逐字：「h≥20 长周期族改用滚动窗口（walk-forward）检验」。
⚠ 这些断言**在自动通路上**（pytest），比 `--selftest` 更难被忘掉。
⛔ 不测「几窗为正才算过」—— 那是口径，本件不替它定。
"""
from __future__ import annotations

import importlib.util as _ilu
from pathlib import Path

_p = Path(__file__).resolve().parent.parent / "scripts" / "g4_walkforward.py"
_spec = _ilu.spec_from_file_location("g4_walkforward", _p)
g4 = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(g4)


def test_windows_are_exact_non_overlapping_and_drop_the_tail():
    dates = [f"D{i:03d}" for i in range(10)]
    assert g4.make_windows(dates, months=1, days_per_month=3) == [
        ("D000", "D002"), ("D003", "D005"), ("D006", "D008")]
    w = g4.make_windows(dates, months=1, days_per_month=3)
    assert all(a[1] < b[0] for a, b in zip(w, w[1:])), "窗口重叠了"


def test_no_partial_window_and_no_negative_count():
    assert g4.make_windows([f"D{i}" for i in range(2)], months=1, days_per_month=3) == []
    assert g4.make_windows([], months=6, days_per_month=21) == []


def test_window_count_shrinks_as_the_window_grows():
    """⚠ 反向对照：若 make_windows 恒返回同一数量，上两条仍绿 —— 这一条会红。"""
    dates = [f"D{i:04d}" for i in range(252)]
    n = [len(g4.make_windows(dates, months=m, days_per_month=21)) for m in (3, 6, 12)]
    assert n == [4, 2, 1], n


def test_describe_detects_sign_flip_and_sign_consistency():
    same = g4.describe([{"net": 0.01, "t": 2.5}, {"net": 0.02, "t": 3.0}])
    flip = g4.describe([{"net": 0.01, "t": 2.5}, {"net": -0.02, "t": -3.0}])
    assert same["sign_consistent"] is True and same["n_pos"] == 2
    assert flip["sign_consistent"] is False and flip["n_pos"] == 1 and flip["n_neg"] == 1


def test_describe_empty_says_so_instead_of_claiming_consistency():
    d = g4.describe([])
    assert "sign_consistent" not in d and d["note"]


# ── 判决口径（用户 2026-10-18 逐字裁定）───────────────────────────────────
def _w(net, t, start="a", end="b"):
    return {"start": start, "end": end, "net": net, "t": t}


def test_mde80_is_zero_wide_and_undefined_is_none():
    """MDE80 = Z×|net|/|t|；t=0 / 缺值 ⇒ None（⛔ 不许当 0，否则「测不出」会变成「很容易测出」）。"""
    assert abs(g4.mde80(0.01, 2.0) - g4.Z_TWO_SIDED * 0.005) < 1e-12
    assert g4.mde80(0.01, 0) is None
    assert g4.mde80(None, 2.0) is None
    assert g4.mde80(0.01, None) is None


def test_judgeable_boundary_uses_le_not_lt():
    """MDE 恰好 = δ_econ ⇒ 可判（≤）；MDE 略大于 δ ⇒ 不可判。⛔ 反向实现（>=）会在这里红。"""
    eq = g4.judge_windows([_w(0.01, g4.Z_TWO_SIDED), _w(0.01, g4.Z_TWO_SIDED)])
    gt = g4.judge_windows([_w(0.01, g4.Z_TWO_SIDED / 1.0001),
                           _w(0.01, g4.Z_TWO_SIDED / 1.0001)])
    assert eq["n_judgeable"] == 2 and gt["n_judgeable"] == 0


def test_verdict_pass_requires_every_judgeable_window_net_positive_and_t_ge_2():
    ok = g4.judge_windows([_w(0.004, 2.5, "a", "b"), _w(0.003, 2.2, "c", "d")])
    bad_t = g4.judge_windows([_w(0.004, 2.5, "a", "b"), _w(0.001, 1.5, "c", "d")])
    bad_net = g4.judge_windows([_w(0.004, 2.5, "a", "b"), _w(-0.001, 2.5, "c", "d")])
    assert ok["verdict"] == "PASS"
    assert bad_t["verdict"] == "FAIL" and bad_net["verdict"] == "FAIL"


def test_inconclusive_is_not_fail():
    """⚠ 反向对照：一条「判不了就判 FAIL」的实现会通过上面所有 PASS/FAIL 断言 —— 这条会红。"""
    one = g4.judge_windows([_w(0.004, 2.5, "a", "b"), _w(0.09, 2.0, "c", "d")])
    none = g4.judge_windows([_w(0.09, 2.0, "a", "b"), _w(0.09, 2.0, "c", "d")])
    assert one["verdict"] == "INCONCLUSIVE" and one["n_judgeable"] == 1
    assert none["verdict"] == "INCONCLUSIVE" and none["n_judgeable"] == 0
    assert one["verdict"] != "FAIL" and none["verdict"] != "FAIL"


def test_empty_window_list_is_inconclusive_not_pass():
    j = g4.judge_windows([])
    assert j["verdict"] == "INCONCLUSIVE" and j["n_judgeable"] == 0
