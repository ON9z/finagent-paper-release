# -*- coding: utf-8 -*-
"""`collect_concept_boards_ths.main` 的退出码语义（账本 `W49`）。

## 缺陷

原来 `main()` 返回 `None`，而文件尾是 `if __name__ == "__main__": main()`
—— **不接返回值** ⇒ ⭐ **`fail > 0`（部分概念采集失败）仍然退 0**
⇒ 计划任务把这个「部分失败」记成 `LastTaskResult=0` = **成功**。

⚠ **作用域要写准**（取证分身补的边界）：**未捕获异常仍会退 1**
⇒ 本条缺陷是「**部分失败被报成成功**」，⛔ 不是「任何失败都报成功」。

## ⛔⛔ 本文件【绝不调用】`main()`

⚠ 它会**真的联网采集 + 写生产库**。
⭐ 本仓教训「重活函数不要直接调 —— 先量它能不能在合理时间内返回」。
⇒ ⭐ **只用 `ast` 读源码**，⛔ 连 import 都不做（该模块顶层会 import akshare 等重依赖）。

## ⚠ 所以本文件的判据是【静态】的，它的限度必须说清

它断言的是「**源码里有那个 return**」与「**文件尾接了返回值**」——
⛔ 不是「真跑一次 `fail>0` 得到 rc=1」（那要联网+写库，本条做不到）。
⭐ 判断能区分修与未修：**未修版本里那个 `return` 根本不存在** ⇒ 断言必红。
⚠ 它看不见的是「return 的表达式被改成别的」—— ⭐ 所以 ③ 专门盯那个表达式。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

SRC = pathlib.Path(__file__).resolve().parent.parent / "collect_concept_boards_ths.py"


def _tree() -> ast.Module:
    return ast.parse(SRC.read_text(encoding="utf-8"))


def _fn(name: str) -> ast.FunctionDef:
    for n in _tree().body:
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return n
    pytest.fail("⛔ 找不到 %s()" % name)


def _main_fn() -> ast.FunctionDef:
    return _fn("main")


# ⚠ 2026-10-05（账本 `O2`/`38`）：`fail ⇒ 退出码` 那段**搬到了 `_collect()`**（见该函数上方
#   的注释：唯一的理由是把 `resource_lock` 这个 contextmanager 包住全程）。
#   ⇒ ⭐ 本文件的三条判据跟着**换主语**，⛔ 不是放宽 —— 并**新增**一条「`main` 必须把
#   `_collect` 的返回值原样交出去」，否则搬完之后退出码会在 `main` 那里被吞掉（准则 9）。
_COLLECT = "collect_concept_boards_ths.py 里承载 `fail ⇒ 退出码` 的那个函数（迁移后是 _collect）"


# ── ① ⭐ 已知坏样本：main 的返回注解必须是 int（未修时是 None ⇒ 会红）──────
def test_main_is_annotated_as_returning_int():
    fn = _main_fn()
    ann = ast.unparse(fn.returns) if fn.returns else "None"
    assert ann == "int", "⛔ main() 的返回注解是 %r（未修时是 'None'）" % ann


# ── ② ⭐ `fail > 0` 必须变成退出码 ─────────────────────────────────────
def test_the_fail_branch_still_returns_an_exit_code():
    """⭐ 判据（口径写死）：**`fail > 0` ⇒ 1**，⛔ 不留隐式阈值。

    ⚠ 与取证报告一致：若将来要容忍偶发单只失败，**必须显式给常量并说明理由** ——
    本测试会在那时一起改，⛔ 不会静默放过。
    """
    fn = _fn("_collect")
    tail = [n for n in fn.body if isinstance(n, ast.Return)]
    assert tail, "⛔ %s 的函数体末尾没有 return（W49 未修）" % _COLLECT
    expr = ast.unparse(tail[-1].value)
    assert expr == "1 if fail else 0", (
        "⛔ 末尾 return 的表达式是 %r，期望 '1 if fail else 0'" % expr)
    # ⚠ 这里原本还有一句 `assert (1 if 3 else 0) == 1 and (1 if 0 else 0) == 0`，
    #   ⛔ **已删** —— 分片复核时指出它测的是 **Python 条件表达式语义**，
    #   不是本仓任何工件 ⇒ ⭐ **任何输入下都不会红**（判据「在什么输入下为假」答不出）
    #   ⇒ 对判据**零贡献**，只是噪声。（⭐ 口径本身由上面那句 AST 断言盯着。）


# ── ②b ⭐ 接线：`main` 必须**把那个退出码交出去**（准则 9：接线 ≠ 生效）──────
def test_main_hands_the_collect_return_value_out():
    """⚠ 2026-10-05 新加：把计算搬进 `_collect()` 之后，**退出码是在 `main` 那里被丢掉**的。

    ⇒ 所以「`_collect` 里还算得对」**不足以**保证外部看得见 —— 必须同时断言
    `main` 的返回表达式**就是** `_collect(args)`（⛔ 不是 `0`、⛔ 不是 `None`）。
    """
    fn = _main_fn()
    exprs = {ast.unparse(n.value) for n in ast.walk(fn)
             if isinstance(n, ast.Return) and n.value is not None}
    assert "_collect(args)" in exprs, (
        "⛔ main() 没有把 `_collect(args)` 的返回值交出去 ⇒ 退出码被吞在 main 里。\n"
        "   实测到的 return 表达式：%s" % sorted(exprs))


# ── ②c ⭐ `fail` 必须在 `_collect` 的 try 之前绑定 ──────────────────────


# ── ③ ⭐ `fail` 必须在 try 之前绑定（防御性；⚠ 见下面的可达性说明）────────
def test_fail_is_bound_before_the_try():
    """⚠⚠ **本条在【未修版上也红】，⛔ 而它红的理由与 `W49` 缺陷【无关】** —— 分片复核时点名的。

    ⇒ ⛔ **别把「未修版 4 红」读成「4 个缺陷」**（⚠ 我自证时就是这么少报/误报的：
    我写「三条断言全红」，实测 4 红，多出来的正是本条）。
    ⭐ 它红是因为：我**额外**做了「`fail = 0` 前置」这个**防御性**改动
    （旧代码的 `fail = 0` 本来就在 `try` 内）⇒ 所以它量的是**那个防御性改动**，
    ⛔ 不是 W49 缺陷本身。

    ⚠⚠ **并订正一个曾被写进账本的假警报**：分片原报告说「`fail` 绑在 `try` 内 ⇒
    末尾的 `return` 会 `UnboundLocalError`」。⭐ **分片自己后来做了对照实验并主动订正**：
    按处方给的放置法（`return` 在 `try/finally` **之外**），异常会**照常传播**、
    末尾那句 `return` **根本不执行** ⇒ ⛔ **没有 `UnboundLocalError`**；
    只有把 `return` 写进 `finally` **内部**才会。⇒ ⭐ **本函数 docstring 里
    「我不在修一个真实的 UnboundLocalError」这句话是对的，不必改。**
    """

    fn = _fn("_collect")
    tri = [n for n in fn.body if isinstance(n, ast.Try)]
    assert tri, "⛔ %s 里没有 try（结构变了？复核本测试）" % _COLLECT
    first_try_lineno = tri[0].lineno
    binds = [n.lineno for n in fn.body
             if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "fail" for t in n.targets)]
    assert binds, "⛔ 找不到 `fail = ...` 的绑定"
    assert min(binds) < first_try_lineno, (
        "⛔ `fail` 的绑定（行 %d）在 try（行 %d）之后 ⇒ 未达到防御目的"
        % (min(binds), first_try_lineno))


# ── ④ ⭐ 文件尾必须**接**返回值 ────────────────────────────────────────
def test_dunder_main_exits_with_the_return_value():
    """⚠ 我第一版拿 `ast.unparse(n.test) == '__name__ == "__main__"'` 比 ⇒ **实测红**：
    `unparse` 给的是**单引号**（`__name__ == '__main__'`）⇒ ⚠ 比的是**引号风格**，
    ⛔ 不是语义。⇒ 改成按 `ast` 节点结构比（`Compare(Left=Name('__name__'), …)`），
    ⭐ 这样引号怎么写都不影响。
    """
    mod = _tree()
    blk = None
    for n in mod.body:
        if not isinstance(n, ast.If):
            continue
        t = n.test
        if (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name)
                and t.left.id == "__name__" and len(t.comparators) == 1
                and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value == "__main__"):
            blk = n
    assert blk is not None, "⛔ 找不到 `if __name__ == '__main__':`"
    src = "\n".join(ast.unparse(s) for s in blk.body)
    assert "sys.exit(main())" in src, (
        "⛔ 文件尾没有把返回值交给 sys.exit ⇒ main 的 return 会被丢掉（W49 未修）：%r" % src)


# ── ⑤ ⭐ 锁跳过：必须**看得见**，但 ⛔ 不许被记成「跑失败了」 ──────────────
def test_lock_skip_is_visible_but_not_the_failure_code():
    """⚠⚠ **本条 2026-10-05 被反转了 —— 记下为什么，别把它读成「放宽」。**

    ⭐ 旧版（`O2` 迁移**之前**）逐字断言：`if not _acquire_lock(): sys.exit(0)` 原样保留。
    它当时的理由是对的：锁跳过在语义上是「**本次没跑**」，⛔ 不是「跑失败了」
    ⇒ 不许把它变成 `1`（那会和 `fail>0` 那个真失败**混成一个码**）。

    ⛔ **但那份「保留」正是被修掉的那个缺陷的另一半**：退出码 0 = 计划任务记
    `LastTaskResult=0` = **成功** ⇒ ⭐ **跳过是静默的**（本脚本日志里逐字有那行
    `[锁] … 本次退出。`），而代价是**那一天的概念成员 PIT 快照永久缺失**。

    ⇒ ⭐ 用户 2026-10-05 总授权 + 外部复核同条要求：「迁移时必须**同时**让『跳过』变响」。
    ⭐ **保留下来的意图**（⛔ 不是「跳过=失败」）由下面两条新断言承担：
    **它是一个与 `1`、与 `0` 都不同的码** —— 看得见，且不与真失败混淆。
    """
    fn = _main_fn()
    # ⚠ 用 `ast.walk`（⛔ 不是 `fn.body`）：这两条 return 都在 `with` 块里。
    rets = {ast.unparse(n.value) for n in ast.walk(fn)
            if isinstance(n, ast.Return) and n.value is not None}
    assert "3" in rets, (
        "⛔ 锁跳过那条不再退一个【独立】的码了。实测 main 的 return 表达式：%s\n"
        "   ⭐ 期望它退 3（看得见、且 ≠ 0 的成功、≠ 1 的部分失败）" % sorted(rets))
    assert "0" not in rets and "1" not in rets, (
        "⛔ 锁跳过退回 0 或 1 了 —— 0 = 静默（O2 的缺陷本体）、1 = 与真失败混淆。实测：%s"
        % sorted(rets))
    # ⭐ 反向（⛔ 别把闸收成「永远拒绝」）：正常路径必须**照常**把 `_collect` 交出去。
    assert "_collect(args)" in rets, "⚠ 正常路径不见了 ⇒ main 永远退不出成功"
    txt = SRC.read_text(encoding="utf-8")
    assert "if not _acquire_lock():" not in txt, \
        "⚠ 手写 PID 锁还在？它应在 2026-10-05 的 O2 迁移里被删掉"
