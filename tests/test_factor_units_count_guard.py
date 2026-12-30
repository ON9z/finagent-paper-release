# -*- coding: utf-8 -*-
"""`factor_units.render()` 的成功消息**不得硬编码因子数**（2026-09-19）。

## 修的缺陷：会误导人的绿

`render()` 的违规分支是动态的（由 `_integrity()` → `fl.FACTORS` 全集得出），
但成功分支写死：

```python
lines.append("✅ 完整性自检: 28 因子均声明 unit+inputs")   # ← 字面量 28
```

⇒ 自检**真的检查了全部**因子，却在消息里报一个**陈旧数字**。
实测：`len(FACTORS)` 已是 **44**，这条消息仍说 **28**（它经历 28→33→44 一路没跟上）。
=> 属**「状态代时长」**，且因带 ✅ 而更容易被信任。

⇒ 修：改 `f"✅ 完整性自检: {len(fl.FACTORS)} 因子均声明 unit+inputs"`。

## 为什么本测试必须存在

`work-style-guard-must-fail-on-known-bad`：「新写的守卫必须拿**已知坏版本**喂一遍
证明它会 FAIL」。**已知坏版本 = 上面那个字面量 28**（当时 `len(FACTORS)=33`，
本测试断言消息必须含 `str(len(FACTORS))` ⇒ 28 ≠ 33 ⇒ 会 FAIL）。

即：**这条测试在 09-16（FACTORS=33）就会红**，只是当时没人写它。
"""
from __future__ import annotations

from src.agent import factor_units as fu
from src.agent.factor_library import FACTORS


def _empty_rep() -> dict:
    """最小 rep：只走成功分支，不载任何数据（本测试必须快）。"""
    return {"integrity_violations": [], "stats": [], "mismatch": [],
            "domination": [], "multi_input": [], "domination_err": None}


def test_success_message_reports_live_factor_count():
    """**已知坏版本会 FAIL**：消息里的数字必须等于 `len(FACTORS)`。

    硬编码 28 时（而 FACTORS=33/44）⇒ 断言失败 ⇒ 正是要抓的。
    只禁 28 是不够的（换个别的陈旧数就漏），故断言**相等**而非「不含 28」。
    """
    out = fu.render(_empty_rep())
    n = len(FACTORS)
    assert f"✅ 完整性自检: {n} 因子均声明 unit+inputs" in out, (
        f"成功消息里的因子数 != len(FACTORS)={n}（又硬编码了？）:\n{out}")


def test_count_follows_a_changed_library(monkeypatch):
    """**同类守卫（守类别不守形状）**：库变大时消息必须跟着变。

    上一版守卫的写法会影响这里 —— 若有人改成「数字 > 20 就算过」，
    本测试用一个人为改小的库把它抓出来。
    """
    monkeypatch.setattr(fu.fl, "FACTORS", {k: FACTORS[k] for k in list(FACTORS)[:3]})
    out = fu.render(_empty_rep())
    assert "✅ 完整性自检: 3 因子均声明 unit+inputs" in out, (
        f"库被改成 3 个因子，消息却没跟着变:\n{out}")


def test_violation_branch_takes_precedence(capsys):
    """对照：有违规时**走 ❌ 分支**，不得同时打出成功消息（防两分支都输出）。"""
    rep = _empty_rep()
    rep["integrity_violations"] = ["ret: 缺 unit"]
    out = fu.render(rep)
    assert "❌ 完整性自检" in out and "ret: 缺 unit" in out
    assert "✅ 完整性自检" not in out, f"有违规却同时打了成功消息:\n{out}"
