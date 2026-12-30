# -*- coding: utf-8 -*-
"""N3 守卫测试: reverify jsonl 的**口径签名**必须参与「已跑完」判定。

缺陷原状(09-19 实测): `reverify_split_0.7.py` 的续跑判据只有 `"error" not in r`,
⇒ 09-16 落盘的 10 行(无 `cost_model`/`split`)被当「已跑完」**跳过**, 但其口径无从确认。
`reverify_nw_t.py` 早在 #366 已修(`_row_caliber_key`), 本文件当时漏修。

⛔ 只读: 本测试不读生产 jsonl 内容做断言(避免依赖易变数据), 只测**判据函数**本身。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]

import sys  # noqa: E402

sys.path.insert(0, str(_ROOT))
from src.agent import factor_backtester as fb  # noqa: E402


def _load(name: str, rel: str):
    """`reverify_split_0.7` 含点号, 不能常规 import —— 按文件路径加载。"""
    spec = importlib.util.spec_from_file_location(name, _ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def split07():
    return _load("rev_split07_t", "scripts/reverify_split_0.7.py")


@pytest.fixture(scope="module")
def nwt():
    return _load("rev_nwt_t", "scripts/reverify_nw_t.py")


# ── 判据本身 ─────────────────────────────────────────────────────────────────
def test_missing_signature_is_none_not_a_key(split07):
    """缺 cost_model / split 任一 ⇒ None(**不可确认**), 绝不能默认成当前口径。"""
    assert split07._row_caliber_key({"factor": "pb", "test_net": -0.003}) is None
    assert split07._row_caliber_key({"cost_model": {"pre": 0.0015}}) is None      # 缺 split
    assert split07._row_caliber_key({"split": 0.7}) is None                       # 缺 cost_model
    assert split07._row_caliber_key({"cost_model": {}, "split": 0.7}) is None     # cost_model 空


def test_wellformed_row_returns_canonical_tuple(split07):
    """签名正确的行 ⇒ 读回**等于**当前签名。

    ⚠ 2026-09-20 #107 订正: 本测试原写 `len(k) == 6`(并直接把 tuple 下标 0..5
      摊进 cost_model)。#107 把签名扩到 `fb.COST_CALIBER_FIELDS` 全量 + dynamic_cost
      + cost_scale(共 10)后, **那个断言本身编码了缺陷**(它要求签名永远只有 6 项)。
      ⇒ 已改为**用 `row_cost_model()` 构造行**, 与生产写入方同源, 不再手写字段名 ——
      这样以后再扩签名, 本测试**自动跟上**, 不会被同一件事绊第二次。
    """
    cur = split07._caliber_key()
    r = {"cost_model": split07.row_cost_model(), "split": fb.SPLIT_TUNE,
         "dynamic_cost": True, "cost_scale": 1.0}
    k = split07._row_caliber_key(r)
    assert k == cur
    assert len(k) == len(fb.COST_CALIBER_FIELDS) + 2  # +dynamic_cost +cost_scale


def test_other_caliber_row_is_not_current(split07):
    """旧成本/旧 split 的行必须判为异口径 ⇒ 不被跳过。"""
    cur = split07._caliber_key()
    r = {"cost_model": {"pre": 0.002, "post": 0.001, "cutoff": cur[2],
                        "illiq": 0.002, "cap": 0.015}, "split": 0.6}   # 旧 2× 高估 + 0.6 split
    assert split07._row_caliber_key(r) != cur


def test_two_scripts_share_the_same_caliber_semantics(split07, nwt):
    """两个 reverify 脚本的签名必须**同构** —— 否则两文件的收口不可比。

    ⚠ 2026-09-20 #107 订正: 原断言写死 `== 6`, 且两脚本**各自手写** 6 项
      (split_0.7 的 docstring 还写「与 reverify_nw_t 同构」来保证一致 —— 靠人抄得一样)。
      那正是 `work-style-flip-same-caliber` 描述的漂移源。现两处都调
      `fb.cost_caliber_signature()`, 本断言改为**与单一事实源比**, 而不是比长度。
    """
    assert split07._caliber_key() == nwt._caliber_key() == fb.cost_caliber_signature()
    # 同一行喂给两边, None 判定必须一致
    no_sig = {"factor": "pb"}
    assert split07._row_caliber_key(no_sig) is None
    assert nwt._row_caliber_key(no_sig) is None


# ── 已知坏版本对照(work-style-guard-must-fail-on-known-bad) ──────────────────
def test_KNOWN_BAD_old_resume_predicate_would_skip_unsigned_rows(split07):
    """已知坏版本判据 = `"error" not in r`(本文件修前的原判据)。

    对 **09-16 落盘的 10 行的真实形状**(有 test_net 等字段, 无 cost_model/split)
    两者结论必须**不同** —— 证明新守卫确有区分度, 不是恒真空断言。
    """
    real_old_row = {"factor": "pb", "direction": "low", "h": 20,
                    "test_excess": -0.0003629677088830985,
                    "test_excess_t": -0.6, "test_net": -0.0029913094387939076,
                    "test_net_t": -0.6132, "verdict": "FAIL",
                    "failed_gates": [], "pbo": None,
                    "regime_worst": None, "regime_warning": None}

    old_predicate_counts_as_done = "error" not in real_old_row
    new_predicate_counts_as_done = (
        split07._row_caliber_key(real_old_row) == split07._caliber_key())

    assert old_predicate_counts_as_done is True        # 坏判据: 跳过它
    assert new_predicate_counts_as_done is False       # 新判据: 强制重跑
    assert old_predicate_counts_as_done != new_predicate_counts_as_done


def test_verified_row_is_still_skipped(split07):
    """守卫不能矫枉过正: 签名正确的行必须仍被跳过, 否则每次运行都白重跑。"""
    ok_row = {"factor": "size", "direction": "low", "h": 20,
              "cost_model": split07.row_cost_model(), "split": fb.SPLIT_TUNE,
              "dynamic_cost": True, "cost_scale": 1.0}
    assert split07._row_caliber_key(ok_row) == split07._caliber_key()


def test_KNOWN_BAD_six_item_signature_is_rejected(split07):
    """自证(#107): **修前的 6 项签名行**必须被判为「不可确认同口径」⇒ 强制重跑。

    这条断言的作用是把「6 项不够」钉死: 若哪天有人把签名缩回去(或让旧行蒙混过关),
    本测试会 FAIL。同时它记录了**代价** —— 09-17 落盘的 99 + 10 行正是这个形状,
    ⇒ 扩签名后它们会被强制重跑（安全方向, 但必须可见)。
    """
    cur = split07._caliber_key()
    old_shape_row = {
        "factor": "size", "direction": "low", "h": 20,
        "cost_model": {"pre": cur[0], "post": cur[1], "cutoff": cur[2],
                       "illiq": cur[3], "cap": cur[4]},   # 只有 5 个 cost 字段
        "split": cur[5],
    }
    assert split07._row_caliber_key(old_shape_row) is None, \
        "旧形状(5 cost 字段)被当成同口径 ⇒ 会静默跳过旧口径行"
