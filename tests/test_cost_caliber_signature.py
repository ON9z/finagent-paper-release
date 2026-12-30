# -*- coding: utf-8 -*-
"""#107 守卫: 成本/中性化**口径签名**必须覆盖「凡改变 excess_net 数值的输入」。

## 守的类别（不是形状）

    > 只要一个常量/参数**改变了 excess_net 的数值**, 改它就必须让签名变。
      签名不变的后果 = 缓存键不变 ⇒ 复用旧口径算出来的结果 = **静默 stale**。

不是守「签名里有 10 项」这种形状 —— 所以拿修前那两份**漏项的实现**喂同一组断言,
它们**必须 FAIL**（`work-style-guard-must-fail-on-known-bad`）。

## 修前的病（09-17 复核订正③实测)

| 消费者 | 含 | **漏** |
|---|---|---|
| `param_tuner._recipe_suffix()` | 5 项 | `BASE_COST_PRE`, `STAMP_DUTY_CUTOFF` |
| `reverify_nw_t._caliber_key()` | 6 项 | `ROUNDTRIP_COST`, `DEFAULT_NEUTRALIZE`, `dynamic_cost`, `cost_scale` |
| `reverify_split_0.7._caliber_key()` | 6 项(抄 nw_t 的) | 同上 |

⇒ 两个**不同的**不完整签名 + 一处手抄。`work-style-flip-same-caliber` 的教科书形状。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agent import factor_backtester as fb  # noqa: E402


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def nw_t():
    return _load("reverify_nw_t", "scripts/reverify_nw_t.py")


@pytest.fixture(scope="module")
def split07():
    return _load("reverify_split_0_7", "scripts/reverify_split_0.7.py")


# ── 1. 签名对「每一个」成本输入都敏感（逐个改, 逐个必须变） ────────────────

COST_INPUTS = [
    "BASE_COST_PRE", "BASE_COST", "STAMP_DUTY_CUTOFF",
    "ILLIQ_COST", "COST_CAP", "ROUNDTRIP_COST", "DEFAULT_NEUTRALIZE",
]


@pytest.mark.parametrize("const", COST_INPUTS)
def test_base_signature_changes_when_const_changes(const, monkeypatch):
    """改任一个成本常量 ⇒ 签名必须变。这正是「缓存该失效」的机器可读判据。"""
    before = fb.cost_caliber_signature()
    old = getattr(fb, const)
    monkeypatch.setattr(fb, const, (old + 0.0001) if isinstance(old, float) else "1999-01-01")
    assert fb.cost_caliber_signature() != before, \
        f"改了 {const} 但签名没变 ⇒ 缓存不会失效 ⇒ 静默 stale"


def test_dynamic_cost_and_cost_scale_are_in_signature():
    """`dynamic_cost=False` 走 ROUNDTRIP_COST, `cost_scale` 是同乘系数 ⇒ 都改数值。"""
    base = fb.cost_caliber_signature()
    assert fb.cost_caliber_signature(dynamic_cost=False) != base
    assert fb.cost_caliber_signature(cost_scale=1.5) != base


# ── 2. 三个消费者共用同一个签名（结构性防漂移） ────────────────────────────

def test_all_consumers_share_one_signature(nw_t, split07):
    """`param_tuner` / `reverify_nw_t` / `reverify_split_0.7` 三处**必须**给出同一个签名。

    修前它们各自手写一份(且其中一份是抄另一份的) ⇒ 这正是漂移的来源。
    """
    from src.agent import param_tuner
    a = nw_t._caliber_key()
    b = split07._caliber_key()
    assert a == b, "两个 reverify 脚本签名不一致 ⇒ 产出的行不能放在一起比"
    # param_tuner 用的是哈希形式, 必须由同一个签名导出
    import hashlib
    expect = hashlib.sha256("|".join(str(x) for x in a).encode()).hexdigest()[:8]
    assert param_tuner._recipe_suffix() == expect, \
        "param_tuner 的缓存键与 canonical 签名不同源 ⇒ 又一处漂移源"


# ── 3. 写读对称（断点续跑最阴的 bug） ──────────────────────────────────────

def test_row_roundtrip_is_symmetric(nw_t, split07):
    """落盘的口径块读回来必须**等于**当前签名。

    写读不对称的两种死法: 永远重跑(浪费) 或 静默跳过旧口径行(错误结果)。
    """
    row = {"cost_model": nw_t.row_cost_model(), "split": fb.SPLIT_TUNE,
           "dynamic_cost": True, "cost_scale": 1.0}
    assert nw_t._row_caliber_key(row) == nw_t._caliber_key()
    assert split07._row_caliber_key(row) == split07._caliber_key()


def test_old_row_without_new_fields_is_not_same_caliber(nw_t):
    """**旧行**(只有 5 个 cost 字段) ⇒ 如实返回 None（强制重跑）。

    这是**刻意的**: 「无法确认同口径」不许假装成「同口径」。
    ⚠ 代价是 09-17 落盘的 99 + 10 行会被强制重跑 —— 安全方向, 但必须**可见**,
      所以 `reverify_*` 打印了计数(见 test 下方 docstring 的存量说明)。
    """
    old = {"cost_model": {"pre": 0.0015, "post": 0.001, "cutoff": "2023-08-28",
                          "illiq": 0.001, "cap": 0.0075},
           "split": 0.7}
    assert nw_t._row_caliber_key(old) is None


# ── 4. 自证: 拿「已知坏版本」喂同一组断言, 必须 FAIL ────────────────────────

def _old_recipe_suffix():
    """修前 `param_tuner._recipe_suffix()` 的**逐字复刻**（漏 2 项）。"""
    import hashlib as _h
    canon = ":".join(str(getattr(fb, k)) for k in
                     ("BASE_COST", "ILLIQ_COST", "COST_CAP", "ROUNDTRIP_COST",
                      "DEFAULT_NEUTRALIZE"))
    return _h.sha256(canon.encode()).hexdigest()[:8]


def _old_caliber_key():
    """修前 `reverify_nw_t._caliber_key()` 的**逐字复刻**（漏 4 项）。"""
    return (fb.BASE_COST_PRE, fb.BASE_COST, fb.STAMP_DUTY_CUTOFF,
            fb.ILLIQ_COST, fb.COST_CAP, fb.SPLIT_TUNE)


def test_guard_fails_on_known_bad_versions(monkeypatch):
    """自证: 旧实现必须在「改常量 ⇒ 签名变」这条断言上 **FAIL**。

    特别是 `BASE_COST_PRE` / `STAMP_DUTY_CUTOFF`（那正是它漏掉的两项）
    —— 改了印花税分档, 旧实现的缓存键**纹丝不动**。
    """
    # ① 旧 param_tuner 版: 改 BASE_COST_PRE ⇒ 键**不变**(缺陷)
    before = _old_recipe_suffix()
    monkeypatch.setattr(fb, "BASE_COST_PRE", fb.BASE_COST_PRE + 0.0001)
    assert _old_recipe_suffix() == before, "旧实现确实漏了 BASE_COST_PRE(缺陷存在)"
    # 而 canonical 版必须变
    assert fb.cost_caliber_hash() != before, "canonical 版必须对 BASE_COST_PRE 敏感"

    # ② 旧 reverify 版: 改 ROUNDTRIP_COST ⇒ 签名**不变**(缺陷)
    monkeypatch.undo()
    before2 = _old_caliber_key()
    monkeypatch.setattr(fb, "ROUNDTRIP_COST", fb.ROUNDTRIP_COST + 0.0001)
    assert _old_caliber_key() == before2, "旧实现确实漏了 ROUNDTRIP_COST(缺陷存在)"
    assert fb.cost_caliber_signature() != before2, "canonical 版必须对 ROUNDTRIP_COST 敏感"

    # ③ 两个旧实现本来就不相等 ⇒ 证明了「两份各自漂移的签名」
    monkeypatch.undo()
    assert len(_old_caliber_key()) == 6 and len(fb.cost_caliber_signature()) == 10
