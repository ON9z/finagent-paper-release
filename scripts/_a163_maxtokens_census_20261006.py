# -*- coding: utf-8 -*-
"""账本 `#163` 的**枚举量具**：全仓 `max_tokens` 位点普查（⛔ 只读 · ⛔ 不是闸）。

⚠ 这是 `scripts/` 下的一次性测量件（同族：`_ask_deepseek_coldstart_budget_20260929.py`）。
  ⭐ 它**从 `logs/tmp/` 搬进来** —— 因为账本 `#163` 的完成判据产物
  `docs/audit-20261006/163-maxtokens-per-site-20261006.md` 要在 §7 给出**可复跑的**命令，
  ⚠ 而 `logs/` 被 `.gitignore`（`git check-ignore` 实测 rc=0）⇒ 住在那里 = **不在库里**。

⚠ 为什么不用裸 grep：本条自己记过两次「手抄清单 ⇒ 漏 4 处 / 多 1 处」（准则 02）。
  ⇒ 本支【以 AST 为准】，再用与旧记录同一把尺子的正则做**对账**，
     并把两边的差逐条打出来（差的应该是【注释 / docstring】）。

⭐ 作用域与 `tests/test_llm_chat_call_sites_pass_task.py::SCOPE_DIRS` **同一把尺子**
  （`src/` · `scripts/` · `evals/` · 仓根 `*.py`；⛔ 排除 `tests/` `logs/`）。

⚠⚠ **`ROOT` 深度是本支最容易静默坏掉的一格**（2026-09-29 实伤的同型）：
  原版住在 `logs/tmp/_s1/` ⇒ `parents[3]` = 仓根；**搬进 `scripts/` 后必须改成 `parents[1]`**，
  ⚠ 否则 ROOT 漂成 `C:/Users/<USER>` ⇒ 「仓根 *.py」= 0 处 ⇒ 而它**静默报 0、不报错**。
  ⇒ ⭐ 本支因此带一条**下界断言**（见文件末）：命中 0 处 ⇒ 打印 ⚠⚠ 并 `exit 3`，
     ⛔ 不让「量具塌了」看起来像「成功」。

跑法：`python -X utf8 scripts/_a163_maxtokens_census_20261006.py`
"""
from __future__ import annotations

import ast
import collections
import io
import pathlib
import re
import sys
import tokenize

ROOT = pathlib.Path(__file__).resolve().parents[1]   # ⚠ 见 docstring：本文件住在 scripts/
SCOPE_DIRS = ("src", "scripts", "evals")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__",
             ".pytest_cache", "logs", "tests", "build", "dist"}

RX = re.compile(r"max_tokens\s*[=:]\s*(\d+)")


def files() -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for d in SCOPE_DIRS:
        out += sorted((ROOT / d).rglob("*.py"))
    out += sorted(ROOT.glob("*.py"))
    keep = []
    for p in out:
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        keep.append(p)
    return keep


def qualname_index(tree: ast.AST) -> dict[int, str]:
    idx: dict[int, str] = {}

    def walk(node: ast.AST, prefix: str) -> None:
        for ch in ast.iter_child_nodes(node):
            name = None
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = ch.name
            if name is not None:
                q = prefix + "." + name if prefix else name
                idx[id(ch)] = q
                walk(ch, q)
            else:
                if id(ch) not in idx:
                    idx[id(ch)] = prefix
                walk(ch, prefix)

    walk(tree, "")
    return idx


def noncode_spans(src: str):
    """COMMENT 与 STRING 的 (row, col) 区间 —— 用来判「这个命中是不是非代码」。"""
    spans = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type in (tokenize.COMMENT, tokenize.STRING):
                spans.append((tok.start[0], tok.start[1], tok.end[0], tok.end[1]))
    except tokenize.TokenError:
        pass
    return spans


def in_span(spans, row: int, col: int) -> bool:
    for r0, c0, r1, c1 in spans:
        if r0 == r1 == row and c0 <= col < c1:
            return True
        if r0 < row < r1:
            return True
        if r0 == row and r1 > row:
            return True
    return False


def main() -> int:
    rows = []
    regex_hits = []
    n_files = 0
    for p in files():
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        try:
            src = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        n_files += 1
        lines = src.splitlines()
        spans = noncode_spans(src)
        for m in RX.finditer(src):
            row = src[: m.start()].count("\n") + 1
            col = m.start() - (src.rfind("\n", 0, m.start()) + 1)
            regex_hits.append((rel, row, col, int(m.group(1)),
                               lines[row - 1].strip(), in_span(spans, row, col)))
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        qi = qualname_index(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            kw = {k.arg: k for k in node.keywords if k.arg}
            if "max_tokens" not in kw:
                continue
            k = kw["max_tokens"]
            val = k.value.value if (isinstance(k.value, ast.Constant)
                                    and isinstance(k.value.value, int)) else None
            try:
                fn = ast.unparse(node.func)
            except Exception:
                fn = "<?>"
            rows.append({
                "rel": rel, "row": k.value.lineno, "call_row": node.lineno,
                "val": val, "fn": fn, "qual": qi.get(id(node), "?"),
                "has_task": "task" in kw, "kwargs": sorted(kw),
                "line": lines[k.value.lineno - 1].strip(),
            })

    ast_rows = sorted(rows, key=lambda r: (r["rel"], r["row"]))
    print("ROOT = %s" % ROOT)
    print("扫描文件 %d 个" % n_files)
    print("=" * 108)
    print("① AST 权威枚举：`max_tokens=` 关键字实参（作用域 = %s + 仓根 *.py）" % "/".join(SCOPE_DIRS))
    print("=" * 108)
    print("命中 %d 处\n" % len(ast_rows))
    hdr = "%-46s %-6s %-7s %-6s %s"
    print(hdr % ("文件", "行", "值", "task?", "限定函数名 ← 被调对象"))
    for r in ast_rows:
        print(hdr % (r["rel"], r["row"], r["val"], "✓" if r["has_task"] else "✗",
                     "%s   ←  %s()" % (r["qual"], r["fn"])))

    print()
    print("=" * 108)
    print("② 与【旧尺子】正则对账（差 = 非代码：注释 / docstring）")
    print("=" * 108)
    ast_keys = {(r["rel"], r["row"], r["val"]) for r in ast_rows}
    rx_only = [h for h in regex_hits if (h[0], h[1], h[3]) not in ast_keys]
    print("正则命中 %d · AST 命中 %d · 正则独有 %d" % (len(regex_hits), len(ast_rows), len(rx_only)))
    print()
    for rel, row, col, val, txt, nc in sorted(set(rx_only)):
        print("  %-46s :%-5d %-7s %s" % (rel, row, val, "【非代码 ✓】" if nc else "⚠⚠ 疑似真位点 ⇒ 必须人看"))
        print("        | %s" % txt[:150])
    n_bad = sum(1 for _, _, _, _, _, nc in set(rx_only) if not nc)
    print("\n  ⇒ 正则独有里【不是】注释/docstring 的 = %d 处" % n_bad)

    print()
    print("=" * 108)
    print("③ 分档")
    print("=" * 108)

    def band(v):
        if v is None:
            return "非字面量"
        if v < 200:
            return "<200"
        if v < 600:
            return "[200,600)"
        if v < 1000:
            return "[600,1000)"
        return ">=1000"

    bs = collections.Counter(band(r["val"]) for r in ast_rows)
    for k in ("<200", "[200,600)", "[600,1000)", ">=1000", "非字面量"):
        print("  %-12s %d" % (k, bs.get(k, 0)))
    print()
    for label, pred in (
            ("⭐ 处方关心的档（≤999）", lambda v: v is not None and v <= 999),
            ("  对照（>999 或非字面量）", lambda v: v is None or v > 999)):
        print("  %s：" % label)
        for r in ast_rows:
            if pred(r["val"]):
                print("    %-46s :%-5d %-7s task=%s  %s" % (
                    r["rel"], r["row"], r["val"], "✓" if r["has_task"] else "✗", r["qual"]))
        print()

    # ── ⭐ 下界断言（2026-09-29 教训：「数出来的闸必须断言下界」，否则塌到 0 也全绿）──
    if n_files == 0 or len(ast_rows) == 0:
        print("⚠⚠⚠ 量具塌了：扫描文件 %d 个 · AST 命中 %d 处。"
              "⛔ 这**不是**「全仓没有 max_tokens」，而是【ROOT 或作用域错了】。"
              "先核 `ROOT = %s` 是不是仓根。" % (n_files, len(ast_rows), ROOT))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
