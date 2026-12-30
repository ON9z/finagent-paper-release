# -*- coding: utf-8 -*-
"""备份 manifest 的**稳定 id**（账本 `A119`）—— ⛔ 只读、⛔ 不跑备份。

## 本条要的是什么（⭐ 引自 `A119` 自己的两句话）

`A119`（= `#134` 的后半）说的是：⭐ **`manifest.json` 的 key 是中文备注串**，
⇒ ⭐ **程序依赖不了它** ✓ 而它自己列了两条路：
**甲** 改成稳定英文 key（⚠ 代价 = 动到「人会读的」那份可读性）、
**乙** 保留中文 key、**另加稳定 id 字段** ⇒ ⭐ **两全** ✓
⇒ ⭐ **2026-09-30 用户授权裁 ⇒ 本仓取【乙】** ✓

## ⚠⚠ 一条【不能碰】的东西（⭐ 是本笔读码才发现的，⛔ 不是照抄）

本文件 `:138-139` 逐字写着：「`items` 的形态**一个字没动**，因为 **`cleanup_old` 的守卫
正是读它的 `… MB` 尾部**」—— ⭐ 实测那个守卫在 `:202`：
`ok = [k for k, v in results.items() if str(v).endswith(" MB")]` ✓
⇒ ⭐ **`items` 的形状是有消费者的** ⇒ ⛔ **不许改** ⇒ ⭐ **本笔因此只【增】一个顶层
`item_ids`**（⭐ 同 `src_bytes` / `produced_bytes` 的先例）✓

⚠ **并记一处措辞张力**（⭐ ⛔ 不是矛盾）：`:144` 说「**零程序消费者**」——
⭐ 那句话的判据是「字符串 `manifest.json` 在 `src/`+`scripts/` 的引用为空」，
⚠ 而 `cleanup_old` 读的是**内存里的 `results`**（`:223/:227` 传 `results=results`）
⇒ ⭐ **两句都对，但只有后者决定形状** ✓
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import backup_data as B  # noqa: E402  ⚠ 它有 `__main__` 保护 ⇒ import 不跑备份


def test_every_item_has_a_stable_id():
    """⭐ 每一项都要有第 4 个元素（稳定 id），且**非空**。"""
    assert len(B.BACKUP_ITEMS) >= 4, "⛔ 清单塌到 4 项以下 ⇒ 先查清单是不是被改了"
    for it in B.BACKUP_ITEMS:
        assert len(it) == 4, f"⛔ {it!r} 不是 4 元组（缺稳定 id）"
        assert isinstance(it[3], str) and it[3].strip(), f"⛔ id 为空：{it!r}"


def test_ids_are_unique_and_ascii():
    """⭐ id 的唯一性 + **英文/ASCII**（⚠ 中文 id 就等于没解决本条要解决的问题）。"""
    ids = [it[3] for it in B.BACKUP_ITEMS]
    assert len(set(ids)) == len(ids), f"⛔ 稳定 id 有重复：{ids}"
    for i in ids:
        assert i.isascii(), f"⛔ id 含非 ASCII（={i!r}）⇒ 本条要的『程序可依赖』没达成"


def test_items_shape_is_untouched():
    """⛔⛔ **反向断言**：`items` 那个字典的【形状】不许被本笔动到 ——
    ⭐ 因为 `cleanup_old` 的守卫读它的 `… MB` 尾部（`backup_data.py:202`）✓
    ⚠ 判据 = **每一次 `results[...] = …` 的右值都不是【dict/list/set 字面量】**
      （⭐ 即：它必须仍是「一个状态串」，⛔ 不许变成结构化对象）✓

    ⚠⚠ **本测试的第一版是【文本扫描】，而它当场误报**（2026-09-30 实伤）：
      它要求右值以 `f"` / `"` / `'` 开头，⛔ 而 `:133` 是 `(f"…" + …)`
      —— **带括号的字符串拼接** ⇒ ⭐ **被误判成"非字符串"** ✓
      ⇒ ⭐ 本版改用 **AST**（⭐ 本仓明训：**作用域/形状一律用 ast，⛔ 不用文本启发式**）✓
    """
    import ast
    tree = ast.parse((ROOT / "backup_data.py").read_text(encoding="utf-8"))
    BAD = (ast.Dict, ast.List, ast.ListComp, ast.DictComp, ast.Set, ast.SetComp)
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Subscript) and getattr(t.value, "id", "") == "results"
                   for t in node.targets):
            continue
        if isinstance(node.value, BAD):
            hits.append(ast.unparse(node)[:90])
    assert not hits, (
        "⛔ `results[...]` 被赋成了结构化对象 ⇒ 会破坏 `cleanup_old` 读的 `… MB` 形状：\n  "
        + "\n  ".join(hits))

