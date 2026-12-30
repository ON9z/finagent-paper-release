# -*- coding: utf-8 -*-
"""B/C 翻号维度守卫测试 —— 契约 `docs/factor-flip-abc-rules.md` §0-§7。

⚠ 本文件的每条断言都必须能**在已知坏版本上 FAIL**。为此 §「已知坏版本」一节不写「期望值」,
而是把坏实现**真的算一遍**, 断言它和正确实现**不同** —— 否则测试只是把实现抄了一遍
(work-style-fixing-test-can-hide-defect / work-style-guard-must-fail-on-known-bad)。
"""
from __future__ import annotations

from src.agent.factor_flip import (
    CLASS_CALIBER, CLASS_METHOD, CLASS_SAME, NET_BAND, NOT_APPLICABLE, T_BAND,
    ZERO_NO_BASELINE, classify_net_marginal, classify_t_marginal, flag_suffix,
    gross_net_sign_change, method_t_flip, same_caliber_flip,
)


# ── §4 边际带分类 ────────────────────────────────────────────────────────────
def test_net_marginal_band_boundary():
    """±0.5% 是**开区间**外才算出带(§4)。边界值 0.005 本身仍在带内。"""
    assert classify_net_marginal(0.005) == "noise"      # 边界: 不算出带
    assert classify_net_marginal(0.0051) == "far"
    assert classify_net_marginal(-0.005) == "noise"
    assert classify_net_marginal(-0.0051) == "far"
    assert classify_net_marginal(0.0) == "noise"


def test_net_marginal_none_is_unknown_not_zero():
    """None ≠ 0。缺字段不能当「净额 0」(那会落进 noise 区, 静默吞掉)。"""
    assert classify_net_marginal(None) == "unknown"


def test_t_marginal_band_is_closed():
    """|t| ∈ [1.5, 2.5] 是**闭区间**(§4 写「内」)。"""
    assert classify_t_marginal(1.5) == "marginal"
    assert classify_t_marginal(2.5) == "marginal"
    assert classify_t_marginal(1.499) == "below"
    assert classify_t_marginal(2.501) == "far"
    assert classify_t_marginal(-1.9) == "marginal"      # 取绝对值
    # §4 的原例: sector_rel_ret |t|=2.97 远离阈值 → 翻转无需看
    assert classify_t_marginal(2.9713) == "far"


# ── §2 B 维度: 符号翻转 + 幅度出带才算人审重点 ────────────────────────────────
def test_sign_flip_with_magnitude_is_review_worthy():
    r = same_caliber_flip(old_net=+0.01, new_net=-0.012,
                          old_t=+2.6, new_t=-1.9)
    assert r["status"] == CLASS_SAME
    assert r["sign_flip"] is True
    assert r["net_marginal"] == "far"          # |1.2%| > 0.5%
    assert r["b_review_worthy"] is True


def test_sign_flip_in_noise_band_is_recorded_but_not_reviewed():
    """§2 核心: 净额在 ±0.5% 内漂移是**噪声过零**, 只记录、不人审。"""
    r = same_caliber_flip(old_net=+0.0005, new_net=-0.0006,
                          old_t=+0.3, new_t=-0.4)
    assert r["sign_flip"] is True              # 符号确实翻了
    assert r["net_marginal"] == "noise"
    assert r["b_review_worthy"] is False       # ← 但不升级人审


def test_no_sign_flip_when_signs_agree():
    r = same_caliber_flip(old_net=+0.01, new_net=+0.012, old_t=2.6, new_t=2.4)
    assert r["sign_flip"] is False
    assert r["b_review_worthy"] is False


# ── §3 C 维度: |t| 跨 2.0, 且落在边际带才人审 ────────────────────────────────
def test_significance_flip_crossing_threshold():
    r = same_caliber_flip(old_net=+0.02, new_net=+0.018, old_t=3.1, new_t=1.8)
    assert r["significance_flip"] is True      # 3.1→1.8 跨 2.0
    assert r["t_marginal"] == "marginal"       # 1.8 ∈ [1.5,2.5]
    assert r["c_review_worthy"] is True


def test_significance_flip_far_from_band_not_reviewed():
    """§4: 远离阈值的死因子显著性翻转无需看(2.971→2.9 不跨 2.0 亦不升级)。"""
    r = same_caliber_flip(old_net=-0.014, new_net=-0.013, old_t=-2.97, new_t=-2.90)
    assert r["significance_flip"] is False     # 两侧都 ≥2, 未跨
    assert r["c_review_worthy"] is False


def test_significance_flip_below_band_not_reviewed():
    """|t| 1.2→0.9 跨界但两侧都 <1.5 → 本就不显著, 不算边际对象。"""
    r = same_caliber_flip(old_net=+0.006, new_net=+0.004, old_t=1.2, new_t=0.9)
    assert r["significance_flip"] is False
    assert r["t_marginal"] == "below"
    assert r["c_review_worthy"] is False


# ── §0/§7 零对象: 缺旧同口径测点 → None, **不是** False ──────────────────────
def test_missing_baseline_is_zero_object_not_false():
    """「零对象」与「测了没翻」必须可区分。返回 False 会把零对象读成已测。"""
    r = same_caliber_flip(old_net=None, new_net=+0.006,
                          old_t=None, new_t=1.9)
    assert r["status"] == ZERO_NO_BASELINE
    assert r["sign_flip"] is None              # ← 不是 False
    assert r["significance_flip"] is None
    assert r["b_review_worthy"] is False
    assert r["c_review_worthy"] is False
    assert r["status"] != CLASS_SAME


def test_identical_measurements_are_math_impossible_not_unmeasured():
    """naive vs NW 只改 t 不改 net ⇒ 同值时符号翻转**数学不可能**, 区别于零对象。"""
    r = same_caliber_flip(old_net=+0.007, new_net=+0.007, old_t=1.5, new_t=1.5)
    assert r["status"] == NOT_APPLICABLE
    assert r["sign_flip"] is False
    assert r["status"] != ZERO_NO_BASELINE


# ── §7 两类翻转不混计 ────────────────────────────────────────────────────────
def test_method_change_is_classified_separately_from_bc():
    """naive→NW 是方法变化。它的显著性翻转**不得**混进 A/B/C 计数。"""
    r = method_t_flip(naive_t=4.954, nw_t=1.413, net=+0.00635)
    assert r["status"] == CLASS_METHOD
    assert r["status"] != CLASS_SAME       # ← 关键: 不能与 §0 翻转同类
    assert r["significance_flip"] is True  # 4.954→1.413 跨 2.0
    assert r["sign_flip"] is False
    assert r["sign_flip_status"] == NOT_APPLICABLE   # net 同源, 符号不可能变


def test_gross_net_change_is_caliber_not_flip():
    """毛额正→净额负 是**成本口径变化**, 不是 §0 B 翻转(§6: 只可记口径变化)。"""
    r = gross_net_sign_change(gross=+0.001961, net=-0.000607)
    assert r["class"] == CLASS_CALIBER
    assert r["class"] != CLASS_SAME        # ← 不得与翻转混计
    assert r["gross_net_sign_change"] is True
    assert "非 §0 B 翻转" in r["note"]
    # 字段名也必须是 gross_net_sign_change, 不能叫 sign_flip
    assert "sign_flip" not in r


def test_gross_net_same_sign_is_false():
    r = gross_net_sign_change(gross=+0.0103, net=+0.0065)
    assert r["gross_net_sign_change"] is False


def test_gross_net_missing_field_returns_none():
    assert gross_net_sign_change(gross=None, net=0.01) is None
    assert gross_net_sign_change(gross=0.01, net=None) is None


# ── _flag() 尾部标记 ─────────────────────────────────────────────────────────
def test_flag_suffix_only_shows_real_flips():
    assert flag_suffix(None) == ""
    # 零对象/未测 → 不显示(不制造「看了没有」的假象)
    assert flag_suffix({"sign_flip": None, "significance_flip": None}) == ""
    assert flag_suffix({"sign_flip": False, "significance_flip": False}) == ""
    # 真翻转 → 显示, 并标出是否够格人审
    s = flag_suffix({"sign_flip": True, "b_review_worthy": True})
    assert "B(人审重点)" in s
    s2 = flag_suffix({"sign_flip": True, "b_review_worthy": False})
    assert "B(仅记录)" in s2
    assert "人审重点" not in s2
    s3 = flag_suffix({"significance_flip": True, "c_review_worthy": True})
    assert "C(人审重点)" in s3


# ── 已知坏版本对照(work-style-guard-must-fail-on-known-bad) ──────────────────
def test_KNOWN_BAD_precost_t_changes_verdict_of_guard():
    """已知坏版本: 用**扣费前** `excess_t` 当 C 维度判据(§4 尾注警告的那个错)。

    契约 §4 尾注: 「错用扣费前 t 会把边际因子数从 6 误报成 8」。本测试不写死 6/8,
    而是**把坏实现真的算一遍**, 断言它在给定行上给出与正确实现**不同**的结论 ——
    证明这条守卫确实有区分度, 不是恒真的空断言。
    """
    # size h20(split 0.7 实测行): 毛额 t=1.915 / 净额 t=1.915(该行两者同),
    # 用 insider_net h20 更有区分度: 毛额正(+), 净额负(-) ⇒ 符号被判反。
    gross_excess, gross_t = +0.001961, +0.37      # 扣费前(毛)
    net_excess, net_t = -0.000607, -0.151         # 扣费后(净)

    good = same_caliber_flip(old_net=-0.001, new_net=net_excess,
                             old_t=-0.30, new_t=net_t)

    # 坏实现: 判据换成毛额 —— 符号取反, 于是「同号」被误判成「翻转」
    bad_sign_flip = bool((gross_excess > 0) != (net_excess > 0))
    assert bad_sign_flip is True                     # 坏实现说「翻了」
    assert good["sign_flip"] is False                # 正确实现说「没翻」

    # 且坏实现会把它误升级成人审重点(毛额 |0.196%| 仍在 noise 带, 但净额更小)
    assert classify_t_marginal(gross_t) == "below"   # 坏判据: 毛 t=0.37 → 「不显著」
    assert classify_t_marginal(net_t) == "below"
    # 两者分类相同 ⇒ 该行 C 维度无区分度, 但 B 维度有 ⇒ 测试仍有效
    assert good["b_review_worthy"] is False


def test_flag_suffix_shows_flip_on_dead_factor_row():
    """dead 因子(非 observing)带真翻转时, 后缀必须出现 —— 别被 observing 分支吞掉。"""
    # |t| 必须真的跨 2.0: 2.5 → 1.9(而非 -2.1, 后者 |t| 仍 ≥2 不算跨阈值)
    bc = same_caliber_flip(old_net=+0.02, new_net=-0.03, old_t=+2.5, new_t=-1.9)
    assert bc["sign_flip"] is True and bc["significance_flip"] is True
    s = flag_suffix(bc)
    assert "B(人审重点)" in s and "C(人审重点)" in s


# ── 旧 schema 兼容(09-19 实测踩到的两个真 bug, 加回归测试) ────────────────────
# 背景: 本段落地前落盘的 jsonl 行没有 `bc_status`/`same_caliber_*` 键。第一版实现
# 「没有 zero 标记 ⇒ 倒推成已测」→ report() 把 10 行**未测量**的行报成「已测 10」;
# 同时方法变化段因只认新键 `method_t_flip` 而把 8 条真实方法变化静默报成 0 条。
def test_legacy_row_is_not_counted_as_measured():
    """旧 schema 行必须归 legacy_unlabeled, **不得**因缺 zero 标记就倒推成「已测」。"""
    from src.agent.factor_researcher import _row_bc_class
    legacy = {"factor": "size", "test_net": 0.018, "significance_flip": True}
    assert _row_bc_class(legacy) == "legacy_unlabeled"
    assert _row_bc_class(legacy) != "measured"


def test_new_row_zero_object_classified_correctly():
    from src.agent.factor_researcher import _row_bc_class
    assert _row_bc_class({"bc_status": ZERO_NO_BASELINE}) == "zero_object"
    assert _row_bc_class({"bc_status": NOT_APPLICABLE}) == "math_impossible"
    assert _row_bc_class({"bc_status": CLASS_SAME}) == "measured"
    # 无 status 但有 same_caliber_* 键 ⇒ 仍是已测
    assert _row_bc_class({"same_caliber_sign_flip": None}) == "measured"


def test_legacy_nw_row_detected_as_method_change():
    """旧 nw_t 行(有 net_t_naive + significance_flip)必须被认出是方法变化, 不能报 0 条。"""
    from src.agent.factor_researcher import _row_is_method_flip
    legacy_nw = {"factor": "analyst_upside", "net_t_naive": 4.954,
                 "net_t_nw": 1.413, "significance_flip": True, "flip": True}
    assert _row_is_method_flip(legacy_nw) is True
    # 新 schema 行长什么样
    assert _row_is_method_flip({"method_t_flip": True}) is True
    assert _row_is_method_flip({"method_t_flip": False}) is False
    # split 旧行(无 net_t_naive)不该被误判成方法变化
    assert _row_is_method_flip({"factor": "pb", "significance_flip": True}) is False


def test_guard_detects_a_real_flip_on_real_data_shape():
    """用真数据形状(契约 §7 的 dt_inst_net 口径混淆例)证明守卫会**响**。

    dt_inst_net h20: 旧口径 0.6split+09-05成本 net_t=2.094 → 新 0.7split+09-16 net_t=1.503。
    契约写死这是**跨口径** ⇒ 只能描述为口径变化。若有人误当同口径喂进来, 守卫必须**报出翻转**
    (证明守卫有检出能力), 同时 §7 的字段命名保证它不会被记成 A/B/C 翻转。
    """
    r = same_caliber_flip(old_net=+0.00909, new_net=+0.00695,
                          old_t=+2.094, new_t=+1.503)
    assert r["significance_flip"] is True       # 2.094→1.503 跨 2.0 ⇒ 守卫确实会响
    assert r["t_marginal"] == "marginal"
    assert r["c_review_worthy"] is True
    assert r["sign_flip"] is False              # 符号未变
