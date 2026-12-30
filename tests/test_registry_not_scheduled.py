"""`A22` 的**回归锁** —— 「零调度引用」降级为一条**被钉住的既定状态**（用户 2026-09-25 裁决）。

## 背景：这条为什么是【锁】而不是【缺陷】

`data_source_registry` 的**到期告警能力**长期「**没有任何东西跑它**」——这正是 itick 到期 4 天后
才被发现的原因。2026-09-23 的修法**不是**给它新建一个调度入口（准则 09「别新建入口」），
而是**挂到已有通道**：`check_pending.py` 的 `check_source_expiry()`（SessionStart 钩子每会话跑）。

⇒ 于是 `A22` 的**剩余状态**是**刻意的**：「**调度面仍然零引用**」。
⭐ 用户 2026-09-25 裁决：**按实质判为已解、可关**，但
  ① **补齐「没人跑它」与「已无必要」的证据**（本文件把「没人跑它」钉成断言）
  ② ⭐ **把「零调度引用」降级为回归锁**（本文件）
  ③ ⚠ 若某天有人**真的**把它接进调度 ⇒ **本锁会红**，逼他先读这段注释、再决定。

## 双向判据（⚠ 两半都要，只测一半的断言是单向的）

  ① **唯一的自动调度入口走不到它**：`backup_task.bat` 调 `check_pending.py` 时**带 `--llm-only`**，
     而 `main()` 在该分支**早退**（`return 0`）**早于** `check_source_expiry()` 那句
     ⇒ ⭐ **调度面 0 引用**（这是刻意的，不是遗漏）。
  ② **但它确实有人跑**：`main()` 的**无参**路径**必须**调用 `check_source_expiry()`
     （SessionStart 钩子就是无参调用）⇒ ⛔ 别把这条锁读成「它又没人跑了」。

## ⚠ 防恒真（本文件自带已知坏样本）

`test_lock_is_not_vacuous` 会把「早退」**摘掉**再造一份源码 ⇒ 断言**必须变红**。
⛔ 一旦那一格绿了，说明这个锁已经不会红了（`work-style-vacuous-criterion-census`）。
"""
from __future__ import annotations

import ast
import pathlib
import re

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_PENDING = _ROOT / "scripts" / "check_pending.py"
_BATCH = _ROOT / "backup_task.bat"


def _main_ast(src: str) -> ast.AST:
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == "main":
            return n
    raise AssertionError("check_pending.py 里找不到 main()")


def _llm_only_return_lineno(main_fn: ast.AST) -> int | None:
    """`if "--llm-only" in sys.argv:` 那个 if 里，**最早** `return` 的行号。"""
    for n in ast.walk(main_fn):
        if not isinstance(n, ast.If):
            continue
        txt = ast.unparse(n.test)
        if "--llm-only" in txt:
            rets = [x.lineno for x in ast.walk(n) if isinstance(x, ast.Return)]
            return min(rets) if rets else None
    return None


def _call_lineno(main_fn: ast.AST, name: str) -> int | None:
    hits = [n.lineno for n in ast.walk(main_fn)
            if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == name]
    return min(hits) if hits else None


SRC = _PENDING.read_text(encoding="utf-8")
MAIN = _main_ast(SRC)


def test_scheduled_entry_cannot_reach_registry():
    """① 唯一自动入口（`backup_task.bat` 带 `--llm-only`）**早退**，走不到 `check_source_expiry()`。

    ⚠ 这条断言 **红** 的含义 = **有人把注册表接进调度了** ⇒ 请先读本文件顶部的注释。
    """
    llm_ret = _llm_only_return_lineno(MAIN)
    call = _call_lineno(MAIN, "check_source_expiry")
    assert llm_ret is not None, "找不到 `--llm-only` 分支里的 return ⇒ 判据失效（⛔ 别当通过）"
    assert call is not None, "main() 里找不到 check_source_expiry() 调用 ⇒ 判据失效"
    assert llm_ret < call, (
        f"⭐ `--llm-only` 的早退在第 {llm_ret} 行，**晚于** check_source_expiry() 第 {call} 行 "
        f"⇒ 那个唯一被调度的入口现在会跑注册表了 ⇒ A22 的降级前提变了，请更新 A22 与本锁")


def test_unscheduled_path_DOES_run_it():
    """② **反问那一半**：无参路径**必须**调用它 —— ⛔ 别把 ① 读成「它又没人跑了」。"""
    assert _call_lineno(MAIN, "check_source_expiry") is not None, (
        "main() 的无参路径不再调用 check_source_expiry() ⇒ 到期告警**又**没人跑了（A22 复发）")


def test_scheduled_entry_passes_llm_only():
    """①的前提：`backup_task.bat` 调它时**确实**带 `--llm-only`（否则 ① 不成立）。

    ⚠ 用**行级**匹配（`check_pending.py` 与 `--llm-only` 同一行），⛔ 不用「文件里出现过」——
    后者对「同一文件里另有一处不带参数的调用」失明。
    """
    lines = [l for l in _BATCH.read_text(encoding="utf-8", errors="replace").splitlines()
             if "check_pending.py" in l and not l.strip().startswith("REM")]
    assert lines, "backup_task.bat 里找不到调用 check_pending.py 的行"
    assert all("--llm-only" in l for l in lines), (
        f"⭐ 有调用没带 `--llm-only` ⇒ 那条路径会走到注册表: {lines}")


def test_lock_is_not_vacuous():
    """⚠⚠ **自证**：把「早退」摘掉，① 必须变红 —— ⛔ 否则这个锁是恒绿的。"""
    mutant = SRC.replace('        return 0                                       # 只报告，不阻断（同其它哨兵）',
                         '        pass  # 变体：摘掉早退', 1)
    if mutant == SRC:
        # ⚠ 注释被改过也不许静默跳过 ⇒ 改用正则摘掉该 if 块里的第一个 return
        mutant = re.sub(r'(if "--llm-only" in sys\.argv:\n(?:.*\n)*?)        return 0',
                        r'\1        pass', SRC, count=1)
    assert mutant != SRC, "造不出变体 ⇒ 本自证失效（⚠ 注释若改了请同步这里）"
    m_main = _main_ast(mutant)
    llm_ret = _llm_only_return_lineno(m_main)
    call = _call_lineno(m_main, "check_source_expiry")
    assert llm_ret is None or llm_ret >= call, (
        "摘掉早退后 ① 竟然还是绿的 ⇒ 这个锁不会红，等于没有")
