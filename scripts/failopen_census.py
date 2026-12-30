# -*- coding: utf-8 -*-
"""#127 fail-open 普查 —— ⭐ 只报位置，⛔ 不自动下判。

## 它答的是什么
账本 #127 的判据（类别法令，⛔ 不是形状法）：
**被读回来做决策 + 读侧把解析失败当成合法默认值**（`except: return {}` / `[]` / `None` / `0`）。
⭐ 高危子类 = fail-open 型：默认值**落在合法值域内**，且**调用方无法区分「读到了空」与「读失败」**
⇒ 若该值再进 `>=` / `>` / `<` / `if`，就是 fail-open。

## ⚠⚠ 这一版修了什么（2026-10-05）
旧版（`logs/tmp/_127_failopen_census.py`）的调用方是**按裸函数名** `fn + "("` 全仓 grep 出来的
⇒ ⭐ **同名碰撞**：`_f` 这种私有助手在 8 个文件里各有一个，于是 `backfill_analyst_rating.py::_f`
的「调用方」被报成 `scripts/cost_sensitivity.py:84` —— ⚠ 而 `cost_sensitivity.py:50`
**自带自己的 `_f(x, nd=4)`、且一句都没 import 那个文件**。
**实测（2026-10-05）**：`git grep -n backfill_analyst_rating -- '*.py'` 显示它**只被自己与注册表提及**，
⛔ 没有任何模块 import 它 ⇒ 旧版那一列 `⭐ 直接进比较` 是**假阳性**，⛔ 不可当证据。

⇒ 本版把调用方的**作用域**改成两条**显式**规则（⛔ 不再全仓按名匹配）：
  ① **同文件**：调用点必须与定义在**同一个文件**里 —— 用 **AST** 定位调用点所在的 `def`
     （⛔ 不用「最近一个缩进更小的 def」那种启发式：它没有闭区间语义，
     已结束的嵌套块仍会「匹配」且因更近而胜出）。
  ② **显式 import 该文件**的其他文件：只有在该文件**真的 import 了定义模块**时才计入。

## ⚠ 本量具声明的**覆盖面**（⛔ 别把它读成「全集」）
⛔ 不算数：动态调用（`getattr` / 注册表 / 字符串名）· 经 `**kwargs` 转发 · `functools.partial`
· 调用点与定义**不同文件且未显式 import**（例如从 `__init__` 再导出）。
⇒ ⭐ 「本量具没报」= 「在这两条规则下没命中」，⛔ ≠ 「不存在」。

## 用法
    python -X utf8 scripts/failopen_census.py            # 全量
    python -X utf8 scripts/failopen_census.py <子串>     # 只看路径含该子串的
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent  # scripts/ 的上一级 = 仓根
DEFAULT_RETURN = {"{}", "[]", "None", "0", "0.0", "False", "dict()", "list()", "set()"}
CMP_RE = re.compile(r"(>=|<=|>|<|==|!=)")
SELF = pathlib.Path(__file__).name


def _enclosing_def(tree: ast.AST, lineno: int):
    """AST 定位 lineno 所在的**最内层**函数（⛔ 不用缩进启发式）。"""
    best = None
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(n, "end_lineno", None)
            if end is not None and n.lineno <= lineno <= end:
                if best is None or n.lineno >= best.lineno:
                    best = n
    return best


def _call_lines(tree: ast.AST, name: str):
    """AST 找 `name(...)` 的调用行号（⛔ 不含 `def name(` 本身）。"""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name:
            out.append(n.lineno)
    return out


def _imports_stem(src: str, stem: str) -> bool:
    """该文件是否**显式** import 了名为 stem 的模块 / 从它 import 了东西。"""
    pat = re.compile(
        r"^\s*(?:from\s+[\w\.]*\b%s\b\s+import\b|import\s+[\w\.]*\b%s\b)" % (re.escape(stem), re.escape(stem)),
        re.M,
    )
    return bool(pat.search(src))


def _default_return(handler: ast.ExceptHandler):
    """except 体内 `return <默认值>`（⛔ 只找直接 return，不追嵌套）。"""
    out = []
    for n in ast.walk(handler):
        if isinstance(n, ast.Return) and n.value is not None:
            try:
                src = ast.unparse(n.value)
            except Exception:
                continue
            out.append((n.lineno, src))
    return out


def main(argv) -> int:
    want = argv[0] if argv else None
    all_files = sorted([*ROOT.glob("src/**/*.py"), *ROOT.glob("scripts/*.py")])
    # ⚠ 分母断言【必须在过滤之前、在全集上】—— 否则一加筛选就误报「量具坏了」，
    #    而那正是本仓记过的坏法：入口条件不成立时的红，与真红长得一样。
    assert len(all_files) > 100, "⛔ 仓根 *.py 只找到 %d 个 ⇒ ROOT 猜错或量具坏了，停手" % len(all_files)
    files = [f for f in all_files if (want in f.as_posix())] if want else all_files

    src = {}
    trees = {}
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        try:
            txt = f.read_text(encoding="utf-8")
            src[rel] = txt.split("\n")
            trees[rel] = ast.parse(txt)
        except Exception:
            continue

    # ---- 收集点（⭐ 只取：except 内直接 return，且返回值落在默认值域）----
    sites = []
    for rel, tree in trees.items():
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for h in [x for x in ast.walk(node) if isinstance(x, ast.ExceptHandler)]:
                for ln, val in _default_return(h):
                    if val.strip() in DEFAULT_RETURN:
                        sites.append({"file": rel, "fn": node.name, "fn_line": node.lineno,
                                      "ret_line": ln, "value": val.strip()})

    # ---- ⚠ 分母（本仓规矩：分母塌了要看得见）----
    print("仓根 .py 全集 = %d 个 · 本次扫 %d 个（%d 个可解析）" % (len(all_files), len(files), len(trees)))
    print("`except` 里【直接 return】且返回值在默认值域的点 = %d 处（⭐ 本行的关心集）" % len(sites))
    # ⚠ 「没跑」不等于「通过」：筛选零命中 / 全部解析失败时，⛔ 不许静默给 0。
    if not files:
        print("⛔ 子串 %r 在仓内零命中 ⇒ 本次未跑（⚠ 不是「通过」）" % want)
        return 2
    if not trees:
        print("⛔ 本次 %d 个文件全部解析失败 ⇒ 本次未跑（⚠ 不是「通过」）" % len(files))
        return 2
    print()

    # ---- ⭐ 逐点按【两条显式作用域规则】找调用方 ----
    all_defs = {}          # rel -> {fn_name}
    for rel, tree in trees.items():
        all_defs[rel] = {n.name for n in ast.walk(tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    for s in sites:
        fn, owner = s["fn"], s["file"]
        stem = pathlib.Path(owner).stem
        callers = []
        for rel, tree in trees.items():
            # 规则①：同文件。规则②：显式 import 了 owner 的文件。
            if rel != owner:
                if not _imports_stem("\n".join(src[rel]), stem):
                    continue
                if fn not in all_defs[rel]:      # 该文件自己也定义了同名函数 ⇒ 那它调的是自己的
                    continue
            for ln in _call_lines(tree, fn):
                if rel == owner and ln == s["fn_line"]:
                    continue                      # 定义那一行不算调用
                enc = _enclosing_def(tree, ln)
                callers.append((rel, ln, (enc.name if enc else "<模块级>"),
                                src[rel][ln - 1].strip()[:110]))
        cmp_hits = [c for c in callers if CMP_RE.search(c[3])]
        tag = ("⭐ 调用行直接进比较" if cmp_hits else ("有调用方" if callers else "⛔ 本量具规则下无调用方"))
        print("%-46s %-24s :%-5d return %-7s  [%s]" % (owner, fn, s["ret_line"], s["value"], tag))
        for rel, ln, enc, txt in (cmp_hits or callers)[:3]:
            print("        └ %s:%-5d (in %s) %s" % (rel, ln, enc, txt))
    print()
    print("⭐ 下一步 = 【逐点人读】这些调用方，判「读到了空」与「读失败」是否可区分 ✓")
    print("⚠ 覆盖面见本文件 docstring：动态调用 / 未显式 import 的跨文件调用 ⛔ 不在本量具内")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
