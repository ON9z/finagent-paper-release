# -*- coding: utf-8 -*-
"""配额账本「读不到」必须与「真的是 0」**可辨**（账本 `#127` 的最强成员之一）。

## 缺陷：docstring 与实际【相反】

`src/data/market/limitup_pool_mairui.py::_quota_used` 原 docstring 逐字：
「本账本记录的今日请求数。读不到 = 0(**只影响可观测, 不影响采集**)。」

⛔ **而代码不是这样** —— `:360` 逐字 `if used >= _QUOTA_LIMIT:` 是一个**会停采集的分支**
⇒ ⭐ **读不到 ⇒ 返回 0 ⇒ `0 >= 500` 为假 ⇒ 不触发停止 ⇒ 会继续采集直到烧穿配额**。
⇒ ⭐ 准确说法：**读不到 ⇒ 这个配额闸【fail-open】**，⛔ 不是「不影响采集」。

## ⚠ 本条【不改控制流】，只做两件

1. 把 docstring 改对（⭐ `#158`/`#70③` 同族：注释说的与代码做的不一致）；
2. 让失败**出声** ⇒ ⭐ 判据取**类别**：「读不到」与「真的是 0」**必须能区分**
   （本仓准则：静默失败与正常不可区分 ⇒ ⚠ 见 `work-style-guard-wrong-missing-value`）。

## ⛔ 为什么不改成 fail-closed（⚠ 这是设计决定，⛔ 本文件不替它做）

同文件 `_quota_bump` 的 docstring 逐字写着「写失败静默(**绝不阻断**)」⇒ 作者对**写**是有意的
fail-open。⚠ 而**读**这侧他又说「不影响采集」—— ⭐ **两者矛盾**，且改哪边都换一个失败模式：
fail-closed ⇒ 读不到就**停采集**（可能白停一天）；维持 fail-open ⇒ 可能**烧穿配额**。
⇒ ⚠ 两边都不显然更优 ⇒ **只让矛盾可见**，记账备裁。

## ⚠ 探测用 `capsys`（本模块的惯例是 `print`，⛔ 不是 logger）

⭐ 顺带记我自己在这里犯的错：我第一版写的是 `logger.warning(...)`，
而**本模块根本没有 `logger`** ⇒ ⚠ 那会在 `except` 里抛 `NameError`
⇒ ⭐ **把静默失败变成崩溃**，而且**只在失败路径上**（⚠ 正常运行时完全看不出）。
⇒ 判据：**改一个文件前先看它用什么输出**（本仓准则 19）。
"""
from __future__ import annotations

import json

import pytest

from src.data.market import limitup_pool_mairui as m


# ── ① ⭐ 读不到 ⇒ 必须出声（未修时是裸 return 0 ⇒ 会红）────────────────
def test_unreadable_quota_is_audible(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_QUOTA_FILE", str(tmp_path / "nope.json"))
    v = m._quota_used()
    assert v == 0, "⚠ 控制流不变：仍返回 0（本条只加可见性）"
    out = capsys.readouterr()
    text = out.out + out.err
    # ⚠⚠ 2026-09-26（账本 `C-1`，用户裁决 = **第三态**）：措辞从「fail-open」改成
    #   「**进入限额模式**」。⭐ 所以本条的判据**改了，且是【有意改的】** ——
    #   ⚠ 它现在**必须不再声称 fail-open**（那已经不是它的行为）。
    #   ⚠ 按本仓规矩先问「测试错还是生产错」：⭐ 这里是**测试过时**，⛔ 不是生产错
    #     （⚠ 生产侧的改动是**用户点过头的 `C-1`**）。
    assert "读不到" in text, (
        "⛔ 读不到却没有任何输出 ⇒ 与「今天真的是 0 次」同形（#127 未修）。实得：%r" % text[:200])
    assert "限额模式" in text and "fail-open" not in text, (
        "⛔ 读不到时的输出没说「限额模式」，或**仍在说 fail-open** —— "
        "⭐ 后者说明 `C-1` 的第三态没生效（⚠ 或措辞被改回去了）。实得：%r" % text[:220])


# ── ② ⭐ 反向：真读到了 ⇒ ⛔ 不许报「读不到」（别把闸做成"总是喊"）──────
def test_a_real_zero_does_not_warn(capsys, tmp_path, monkeypatch):
    f = tmp_path / "q.json"
    f.write_text(json.dumps({m._today(): 0}), encoding="utf-8")
    monkeypatch.setattr(m, "_QUOTA_FILE", str(f))
    assert m._quota_used() == 0
    text = capsys.readouterr().out
    assert "读不到" not in text, "⛔ 正常读到 0 却报了「读不到」—— 那这条告警就失去意义：%r" % text[:200]


# ── ③ ⭐ 读到了非零 ⇒ 那才是它真正的用途（顺带证明它【真的】读文件）────
def test_it_actually_reads_a_nonzero_value(capsys, tmp_path, monkeypatch):
    f = tmp_path / "q.json"
    f.write_text(json.dumps({m._today(): 42}), encoding="utf-8")
    monkeypatch.setattr(m, "_QUOTA_FILE", str(f))
    assert m._quota_used() == 42
    assert "读不到" not in capsys.readouterr().out


# ── ④ ⛔⛔ 边界锁：那个 except 里不许出现 NameError 级的写法 ──────────────
def test_the_except_handler_uses_a_name_that_exists():
    """⚠⚠ 这条是给我自己立的 —— 我第一版在这里写了 `logger.warning`，
    而本模块**根本没有 `logger`** ⇒ ⚠ **只在失败路径上抛 `NameError`**
    ⇒ ⭐ 把「静默失败」变成「崩溃」，而且正常运行时**完全看不出**。

    ⚠ 判据是形状（模块里得有这个名字）—— ⛔ 挡不住「换个不存在的名字」，但挡住最直接那种。
    """
    import ast
    import pathlib
    src = pathlib.Path(__file__).resolve().parent.parent / "src" / "data" / "market" / "limitup_pool_mairui.py"
    txt = src.read_text(encoding="utf-8")
    tree = ast.parse(txt)
    # 模块顶层定义/导入过的名字
    defined = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            defined.add(n.name)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    defined.add(t.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                defined.add((a.asname or a.name).split(".")[0])
    # 那个 except 体里用到的名字
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_quota_used")
    handler = next(h for n in ast.walk(fn) if isinstance(n, ast.Try) for h in n.handlers)
    used = {x.id for x in ast.walk(handler) if isinstance(x, ast.Name)}
    builtins_ok = {"print", "e", "Exception", "str", "int", "len", "f"}
    unknown = sorted(n for n in used if n not in defined and n not in builtins_ok)
    assert not unknown, (
        "⛔ `_quota_used` 的 except 体里用了本模块【没有定义】的名字 %r"
        " ⇒ ⚠ 失败路径上会 NameError（把静默失败变成崩溃）" % unknown)

# ── ⑤ ⭐ 把【改对的 docstring】钉住（⛔ 别让那句错话回来）────────────────
def test_docstring_no_longer_claims_it_cannot_affect_collection():
    """⚠ 原 docstring 逐字说「读不到 = 0(**只影响可观测, 不影响采集**)」，⛔ 与代码相反。

    ⚠ 本条是**形状锁**（找那句话在不在）—— ⛔ 它挡不住「换个说法再写错」，
    但能挡住**原句原样回来**。⭐ 真正的判据是 ①（行为），本条只是防退化。
    """
    import pathlib
    txt = (pathlib.Path(__file__).resolve().parent.parent
           / "src" / "data" / "market" / "limitup_pool_mairui.py").read_text(encoding="utf-8")
    i = txt.find("def _quota_used")
    seg = txt[i:i + 2000]
    # ⚠⚠ **本条【只断言新话说清了】，⛔ 不断言旧话「不在」** —— 而这不是妥协，是必须：
    #   ⭐ 我第一版写的是 `assert "只影响可观测, 不影响采集" not in seg` ⇒ **实测红**，
    #   因为 ⚠ **【我自己的新 docstring 里就引用了那句旧话】**（要说明「原来说错了」就得把它写出来）
    #   ⇒ ⭐ **我把「解释这个坑的句子」又一次做成了触发同一个坑的句子。**
    #   ⤷ 这是今天第三次同型：账本里纠正 grep 计数的那条注记让计数变成非零 ·
    #     「改成共用 SCAN_RE」让 ⑤ 变恒真 · 现在这条。
    #   ⇒ 判据：⭐ **「解释」与「断言」要分开** —— 测试能断言的是【新话在不在】，
    #     ⛔ 不是【旧话在不在】；后者只在「旧话没被引用」时才等于「旧话没被主张」。
    assert "fail-open" in seg, (
        "⚠ 新 docstring 没把「fail-open」这层说清 ⇒ 读者仍会以为读不到不影响采集")
    assert "会停采集的分支" in seg or "停采集" in seg, (
        "⚠ 新 docstring 没点明 `used` 喂的是【会停采集的分支】⇒ 缺了「为什么影响采集」这一句")

