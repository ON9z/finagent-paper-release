# -*- coding: utf-8 -*-
"""预注册台账**读失败**时绝不许覆盖写入（账本 `#127` 的成员）。

## 缺陷：一次读失败会静默抹掉全部预注册

`constraint_judge._load_prereg()` 原来**两个失败分支都 `return []`**
（JSON 损坏 / OSError），而 `preregister()` 逐字是：

    recs = _load_prereg()
    recs.append(rec)
    _save_prereg(recs)          # ← 用 recs 覆盖整个文件

⇒ ⭐ **台账 JSON 一旦损坏（或一次瞬时 OSError）⇒ 读回 `[]` ⇒ 保存时【只写新那一条】**
⇒ ⛔⛔ **此前【全部】预注册记录被**静默**抹掉。**

## ⚠ 为什么这比一般的数据丢失更严重

`constraint_judge.py` 的 docstring 逐字说明这个台账是**时序承诺**：
> `promote` 硬查：存在预注册且 `preregistered_at < trial.attempted_at`（**机制先于结果**）。
> 这是**人审纪律的系统化**（代码不能阻止人「看完结果再补写」，但能让「补写」**无法通过时间序核验**）。

⇒ ⭐ **它的全部意义就是「记录不可被事后改写」** —— 而被一次读失败静默抹掉，
**恰好把它要防的那件事（不可核验）变成了常态**：抹掉之后 promote 那边看到的
是「没有预注册」，于是**「先写再看」与「看完再补」再也分不出来**。

## 修法（三处，方向各不同）

| 处 | 改法 | 方向 |
|---|---|---|
| `_load_prereg()` | `list[dict]` → `list[dict] **或 None**`（`None` = **未知**）+ 出声 | ⭐ 让「读不到」与「确实为空」可区分 |
| `preregister()` | 读到 `None` ⇒ ⛔ **拒绝写入**，返回 `{"error": ...}` | ⭐ **防销毁**（本条的缺陷本体）|
| `_find_prereg()` | 读到 `None` ⇒ **仍返回 `None`** | ✅ **fail-closed 本来就安全**（时序硬查会拒），只由上面出声说明原因 |

## ⚠ 本文件不碰真实台账

`_set_prereg_path()` 是本模块自带的注入点 ⇒ 每个用例都用 `tmp_path`。
"""
from __future__ import annotations

import json

import pytest

from src.agent import constraint_judge as cj


@pytest.fixture
def prereg(tmp_path, monkeypatch):
    """把台账指到 tmp_path（⚠ 用模块自带的 `_set_prereg_path`，⛔ 不 monkeypatch 私有模块属性）。"""
    p = tmp_path / "prereg.json"
    cj._set_prereg_path(str(p))
    yield p
    cj._set_prereg_path(cj._PREREG_PATH)      # ⚠ 还原，⛔ 别污染别的用例


# ⚠⚠ 必须用【真实登记过】的 constraint_id —— 我第一版用了假的 `"C1"`，
#   ⚠ 而 `preregister` 会在 `C.CONSTRAINT_REGISTRY` 那一步**提前返回** `{"error": "约束…未登记"}`
#   ⇒ ⭐ **根本走不到 `_load_prereg()`** ⇒ 用例量不到要量东西（第一条还因此在「出声」上红了）。
#   ⇒ 判据：**喂靶的对象必须能走到你真正想测的那一步**（本仓「判据先校准」的同族）。
_CID = next(iter(cj.C.CONSTRAINT_REGISTRY))     # ⭐ 从注册表里取，⛔ 不写死名字


def _rec(**kw):
    d = {"constraint_id": _CID, "factor_id": "F1", "direction": "high", "param": 1.0,
         "mechanism": "m", "falsifies_if": "f", "preregistered_at": "2026-01-01 00:00:00",
         "approver": "a"}
    d.update(kw)
    return d


# ── ① ⭐⭐ 核心：台账【损坏】时 preregister 必须拒绝，⛔ 不许覆盖 ──────────
def test_corrupt_ledger_is_never_overwritten(prereg, capsys):
    prereg.write_text("[{this is not json", encoding="utf-8")
    before = prereg.read_text(encoding="utf-8")
    r = cj.preregister(_CID, "F1", "high", 1.0, "falsifies-if")
    after = prereg.read_text(encoding="utf-8")
    assert after == before, (
        "⛔⛔ 台账损坏时被【覆盖】了 —— 此前全部预注册被静默抹掉（本条的缺陷本体）")
    assert isinstance(r, dict) and "error" in r, (
        "⚠ 应当返回 {error} 而不是一条正常记录（那会让调用方以为写成功了）：%r" % r)
    out = capsys.readouterr()
    assert "读失败" in (out.out + out.err), "⛔ 读失败没有出声"


# ── ② ⭐ 「读不到」与「确实为空」必须可区分（返回值层面）────────────────
def test_missing_file_is_empty_but_corrupt_is_unknown(prereg):
    assert cj._load_prereg() == [], "⚠ 文件不存在 ⇒ 应当是 []（确实没有），⛔ 不是 None"
    prereg.write_text("{bad", encoding="utf-8")
    assert cj._load_prereg() is None, "⛔ 损坏却返回了 [] ⇒ 未知与零同值"


# ── ③ ⭐ 反向：台账正常时照旧写入且**保留**已有记录（⛔ 别把闸做成"从不写"）──
def test_normal_write_appends_and_keeps_existing(prereg):
    prereg.write_text(json.dumps([_rec(factor_id="OLD")]), encoding="utf-8")
    r = cj.preregister(_CID, "F1", "high", 1.0, "falsifies-if")
    assert "error" not in r, "⚠ 正常台账被拒了：%r" % r
    recs = json.loads(prereg.read_text(encoding="utf-8"))
    assert [x["factor_id"] for x in recs] == ["OLD", "F1"], (
        "⛔ 没有保留已有记录（或没追加新的）：%r" % recs)


# ── ④ ⭐ `_find_prereg` 在未知时仍返回 None（fail-closed，⛔ 别改成返回东西）──
def test_find_prereg_is_fail_closed_on_unknown(prereg):
    """⚠ 方向很重要：**未知 ⇒ 当作「没有预注册」** ⇒ `promote` 的时序硬查会拒。
    ⛔ 千万不要改成「读不到就放行」—— 那会把这道闸变成 fail-open。"""
    prereg.write_text("{bad", encoding="utf-8")
    assert cj._find_prereg("C1", "F1", "high", 1.0) is None


# ── ⑤ ⭐ 形状锁：`preregister` 里那次保存**必须在 `None` 判断之后** ────────
def test_save_is_guarded_by_the_none_check():
    """⚠ 判据是形状（源码里 `if recs is None` 出现在 `_save_prereg` 之前）——
    ⛔ 挡不住「换个写法再犯」，但能挡住顺序被倒回去。"""
    import pathlib
    txt = (pathlib.Path(__file__).resolve().parent.parent
           / "src" / "agent" / "constraint_judge.py").read_text(encoding="utf-8")
    i = txt.find("def preregister(")
    seg = txt[i:i + 1600]
    i_none = seg.find("if recs is None:")
    i_save = seg.find("_save_prereg(recs)")
    assert i_none > 0 and i_save > 0, "⛔ 找不到那两句（改名了？复核本测试）"
    assert i_none < i_save, "⛔ `_save_prereg` 跑在 `None` 判断【之前】 ⇒ 又会覆盖"
