"""`SCHEDULE` 里的每个事件，**都必须在 dispatcher 里有真分支**（2026-09-23，总账 A16 连带）。

## 为什么要有这个文件

`scheduler.py` 有一条分支：**事件没有 handler 时，把它记成 `"ok"`**：

    else:
        self._mark(event_name, today_str, "ok", "no handler")   # ← 原样

⚠ 「ok」的定义是「跑完了」，而那条路径上**什么都没跑**。

**实测（09-23 枚举 `SCHEDULE` vs `web_server.on_schedule_event` 的分支）：当时 13/13 全对上**
⇒ **这条路径当前不是活的**。所以本文件**不是**在守一个正在发生的故障 ——
它守的是**将来**：往 `SCHEDULE` 加一个事件、忘了加 dispatcher 分支
⇒ 该事件**静默地什么都不做，并显示 `ok`**。

⚠ 这正是 `mairui_ztgc`「调度已接线但未生效」（A14）的**同形状**：
   那次是靠**人眼**发现的，不是靠机制。

## ⚠ 为什么用 AST 而不是 grep

准则：「`grep` 命中 ≠ 代码存在（**注释也命中**）」。
`web_server.py` 里有大段中文注释，里面出现 `event_name == "..."` 是**完全可能的**
⇒ 用正则扫源码会把**注释里的假分支**算成真分支 ⇒ 这道闸会在该红的时候绿。
**AST 读的是语法结构，注释根本不进 AST。**

## ⚠ 双向（准则 05）

  - **方向 A**：`SCHEDULE` 里有、dispatcher 里没有 ⇒ **该事件永不执行却显示 ok**（危险方向）
  - **方向 B**：dispatcher 里有、`SCHEDULE` 里没有 ⇒ **死分支**（无害但是噪声，
    且会掩盖「有人改过名字」这件事）
  只断言 A 的版本，对 B 完全失明 ⇒ 两个方向都断言。

## ⚠ 自证（准则 10）

下面 `test_extractor_ignores_comments_and_finds_real_branches` 拿**已知坏样本**喂提取器：
一段**注释里有 `event_name == "幽灵"`**、**真分支只有 `"真事件"`** 的源码。
若提取器把注释算进去 ⇒ 它返回 2 个 ⇒ 断言红。
**这条是这道闸的自证**：它证明「提取器不会把注释当真分支」。
"""

from __future__ import annotations

import ast
import pathlib as P
import sys

import pytest

ROOT = P.Path(__file__).resolve().parent.parent
WEB = ROOT / "src" / "web_server.py"
DISPATCH_FUNC = "on_schedule_event"


def _branches_from_source(src: str, func_name: str = DISPATCH_FUNC) -> set[str]:
    """从**源码字符串**里提取 dispatcher 能处理的事件名集合（AST，忽略注释）。

    认**两种真分支**形态：
      · `event_name == "X"`         —— `ast.Eq` + 字符串字面量
      · `event_name in ("X", "Y")`  —— `ast.In` + **字面量** Tuple
    ⚠ **不认**（取不出成员的，宁可漏也不能编）：
      · `event_name in <变量>`      —— 成员来自变量，静态取不出来
      · `event_name not in (...)`   —— `ast.NotIn`，那是**排除**、语义相反
    ⚠ 2026-10-14 实伤（goal①）：`mairui_dtgc`/`mairui_zbgc` 就是用 `in (...)` 接的线
      （`web_server.py:2633`），而本函数**只认 `==`** ⇒ 闸报**假警报**（说它们没分支，其实有）。
      危险面：闸的报错文案建议「从 SCHEDULE 里删掉该事件」⇒ 照做会**静默砍掉数据拉取**。

    ⚠ 单独抽成纯函数是为了**可喂靶**：测试可以把人造源码喂进来，不必改生产文件
      （教训 `work-style-self-proof-must-not-touch-prod`）。
    """
    tree = ast.parse(src)
    out: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name != func_name:
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Compare):
                continue
            if not (isinstance(sub.left, ast.Name)
                    and sub.left.id == "event_name"):
                continue
            for op, comp in zip(sub.ops, sub.comparators):
                if isinstance(op, ast.Eq) and isinstance(comp, ast.Constant) \
                        and isinstance(comp.value, str):
                    out.add(comp.value)
                elif isinstance(op, ast.In) and isinstance(comp, ast.Tuple):
                    for elt in comp.elts:
                        if isinstance(elt, ast.Constant) \
                                and isinstance(elt.value, str):
                            out.add(elt.value)
    return out


def _scheduled_from_source(src: str) -> set[str]:
    """从 `scheduler.py` 源码里取 `SCHEDULE` 的事件名。

    ⚠ 用 AST 而不是 `import` —— 避免为了一个名单去加载整个 agent 包
      （重依赖 + 可能有副作用）。同时也让它可喂靶。
    """
    tree = ast.parse(src)
    out: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if "SCHEDULE" not in names:
            continue
        for elt in getattr(node.value, "elts", []):
            if isinstance(elt, ast.Tuple) and elt.elts:
                first = elt.elts[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    out.add(first.value)
    return out


# ─────────────────────── 自证：提取器必须忽略注释 ───────────────────────

_KNOWN_BAD_SRC = '''
def on_schedule_event(event_name, description):
    # 注释里的假分支： event_name == "幽灵事件"  ← 绝不能算进去
    """docstring 里的也: event_name == "幽灵2" """
    if event_name == "真事件":
        pass
'''


def test_extractor_ignores_comments_and_finds_real_branches() -> None:
    """**本文件的自证**：注释/docstring 里的假分支不算，真分支算。

    ⚠ 若把这一条删掉，上面两个断言就变成「没被证明过会红」的断言
      —— 而这个项目已经栽过：「新守卫必须拿已知坏版本喂一遍证明它会 FAIL」。
    """
    got = _branches_from_source(_KNOWN_BAD_SRC)
    assert got == {"真事件"}, (
        f"提取器把注释/docstring 里的假分支算进来了：{got} —— "
        "这道闸会在该红的时候绿")
    # ⚠ 反向：**它必须真的能提取到东西** —— 防「返回空集也通过」（空满足）
    assert len(got) == 1, "提取器返回了意外的个数"


def test_extractor_reads_tuple_membership_branches() -> None:
    """`event_name in ("X", "Y")` 是**真分支**，必须提取到（2026-10-14 补的维度）。

    ⚠ 喂的是**已知好样本**（准则 10）：一个 `==` 分支 + 一个 `in (...)` 分支。
      ⛔ 若不提取元组成员 ⇒ 闸对用这种写法接的线报**假警报**（叫你去删 SCHEDULE 项）。
    ⚠ 反向对照：`not in` 是**排除**、语义相反 ⇒ ⛔ 绝不能算成分支
      （否则闸会对「明确排除的事件」判绿）。
    """
    src = (
        'def on_schedule_event(event_name, description):\n'
        '    if event_name == "甲":\n'
        '        pass\n'
        '    elif event_name in ("乙", "丙"):\n'
        '        pass\n'
    )
    got = _branches_from_source(src)
    assert got == {"甲", "乙", "丙"}, f"漏了元组成员：{got} —— 闸会对这类分支报假警报"

    # 反向：`not in` 不算，且「变量成员」取不出（宁可漏也不编）
    neg = (
        'def on_schedule_event(event_name, description):\n'
        '    if event_name not in ("戊",):\n'
        '        pass\n'
        '    if event_name in EVENTS:\n'
        '        pass\n'
    )
    assert _branches_from_source(neg) == set(), (
        f"`not in`/变量成员被误算成分支：{_branches_from_source(neg)}")


def test_scheduled_extractor_works() -> None:
    """同一个自证，对 `SCHEDULE` 那一侧。"""
    got = _scheduled_from_source(
        'SCHEDULE = [("a", 1, "x"), ("b", 2, "y")]\n# ("c", 3, "注释里的")\n')
    assert got == {"a", "b"}, f"SCHEDULE 提取器不对：{got}"


# ─────────────────────── 真断言（双向）───────────────────────

def _load() -> tuple[set[str], set[str]]:
    if not WEB.exists():
        pytest.skip(f"{WEB} 不在（非本机环境）")
    sch = _scheduled_from_source((ROOT / "src" / "agent" / "scheduler.py")
                                 .read_text(encoding="utf-8", errors="replace"))
    br = _branches_from_source(WEB.read_text(encoding="utf-8", errors="replace"))
    # ⚠ 反向自证：两侧都**不许为空** —— 空了说明提取器坏了，
    #   而空集会让下面的差集断言**全部变成空满足 ⇒ 假绿**。
    assert sch, "SCHEDULE 提取为空 ⇒ 提取器坏了（不是『没有事件』）"
    assert br, "dispatcher 分支提取为空 ⇒ 提取器坏了（不是『没有分支』）"
    return sch, br


def test_no_scheduled_event_without_a_dispatch_branch() -> None:
    """方向 A（危险方向）：`SCHEDULE` 里有、dispatcher 里没有 ⇒ 永不执行却显示 ok。"""
    sch, br = _load()
    missing = sorted(sch - br)
    assert not missing, (
        f"这些事件在 SCHEDULE 里，但 web_server.{DISPATCH_FUNC} 里**没有分支**：{missing}\n"
        "⇒ 它们到点会被标记成『已执行』，而**什么都没跑**。\n"
        "⇒ 修法：在 dispatcher 里加分支，或从 SCHEDULE 里删掉该事件。"
    )


def test_no_dispatch_branch_without_a_scheduled_event() -> None:
    """方向 B：dispatcher 里有、`SCHEDULE` 里没有 ⇒ 死分支（会掩盖改名的痕迹）。"""
    sch, br = _load()
    dead = sorted(br - sch)
    assert not dead, (
        f"这些分支在 web_server.{DISPATCH_FUNC} 里，但 SCHEDULE 里**没有该事件**：{dead}\n"
        "⇒ 死代码；也可能是事件被改名后分支没跟着改。"
    )


def test_THIS_GATE_goes_red_on_a_known_bad_source() -> None:
    """⚠⚠ **本文件的真·自证**（准则 10）：拿**已知坏版本**喂这道闸，证明它**真的会红**。

    ⚠ 为什么不能只靠上面那两条断言「跑过了 = 好」：
      「没跑」不等于「通过」；而一条**恒真**的断言（比如两个集合都提取成空）也能"通过"。
      ⇒ 必须**造一个已知会失败的输入**，看它是否真红。

    做法：把**生产源码读成字符串**，在**内存里**挖掉 dispatcher 的一个真分支
      ⇒ 那个事件就变成「在 SCHEDULE 里、dispatcher 里没有」= 已知坏状态
      ⇒ 上面方向 A 的判据必须为**假**。
    ⚠ 全程只动字符串，**不碰任何生产文件**（教训 `work-style-self-proof-must-not-touch-prod`）。
    """
    web_src = WEB.read_text(encoding="utf-8", errors="replace")
    sch_src = (ROOT / "src" / "agent" / "scheduler.py").read_text(
        encoding="utf-8", errors="replace")
    sch = _scheduled_from_source(sch_src)
    assert sch, "前提不成立：SCHEDULE 提取为空，这条自证无从谈起"

    victim = sorted(sch)[0]
    # 挖掉 `event_name == "<victim>"` 这个比较 → 换成永不成立的字面量
    bad_src = web_src.replace(f'event_name == "{victim}"',
                              'event_name == "__DELIBERATELY_REMOVED__"')
    assert bad_src != web_src, (
        f"没能从 web_server.py 里挖掉 {victim!r} 的分支 ⇒ "
        "这条自证**没有真的构造出坏样本**（它自己空转了）")

    br_bad = _branches_from_source(bad_src)
    assert victim not in br_bad, "挖掉之后仍能提取到该分支 ⇒ 替换没生效"
    missing = sorted(sch - br_bad)
    assert missing == [victim], (
        f"**这道闸在该红的时候没有红** —— 挖掉 {victim!r} 后，"
        f"方向 A 的差集应恰为 ['{victim}']，实际为 {missing}\n"
        "⇒ 上面那条 `assert not missing` 是**恒真**的，它守不住任何东西。")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
