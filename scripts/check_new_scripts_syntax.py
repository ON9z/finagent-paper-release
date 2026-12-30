# -*- coding: utf-8 -*-
"""⭐ 本仓脚本的【语法预检】—— ⚠ 治我自己反复犯的一类错。

## 为什么有它（⚠ 同类错我犯了 4 次）
现象：在**中文句子里嵌 ASCII 双引号**，例如
    print("… 已非"零交易"）")
⇒ ⛔ `SyntaxError: invalid syntax`（Python 把内层引号当字符串结束）
⭐ 而我每次都是**跑起来才发现** —— 浪费一轮往返 ✓
⇒ ⭐ 本器 = **写完立刻查**，把这类错在提交前挡住 ✓

## 用法
    python -X utf8 scripts/check_new_scripts_syntax.py            # 查 scripts/ 全部
    python -X utf8 scripts/check_new_scripts_syntax.py f1.py f2.py
"""
from __future__ import annotations

import ast
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        files = [pathlib.Path(a) for a in args]
    else:
        files = sorted((ROOT / "scripts").glob("*.py"))
    bad = []
    for p in files:
        if not p.exists():
            bad.append((p, "文件不存在"))
            continue
        try:
            ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError as e:
            bad.append((p, "行 %s: %s" % (e.lineno, e.msg)))
        except Exception as e:                                 # noqa: BLE001
            bad.append((p, type(e).__name__ + ": " + str(e)[:60]))
    print("语法预检：%d 个文件 · 失败 %d" % (len(files), len(bad)))
    for p, msg in bad:
        print("  ⛔ %-46s %s" % (p.name, msg))
    if not bad:
        print("  ✅ 全部可解析")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
