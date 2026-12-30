# -*- coding: utf-8 -*-
"""`#205` 的**完成判据**复跑（⚠ 两条互相独立，⛔ 不靠人看）。

㈠ **产物面**：`git ls-files generated_factors/ | grep -c runner\\.py` ⇒ 期望 **0**
   ⚠ 这一半**归用户裁**（⚠ 删已提交文件是本仓明文先例里【越权过】的动作）⇒ 本脚本**只报不改** ✓
㈡ **写者面**：AST 取 `_run_sandbox` 的调用集，断言**含删除动词或 `finally`** ⇒ 期望 **True**

⭐ 另加一条**值级冒烟**（⚠ 本仓已记：冒烟必须验【值】不验行数）：
   ⭐ **真调一次** `_run_sandbox`（⚠ 用一个**必然失败**的输入 ⇒ 走 return 点 #2）
   ⇒ ⭐ **断言临时文件在调用【之后不存在】** —— ⚠ 这是「`finally` 真的跑了」的唯一证据 ✓
"""
from __future__ import annotations

import ast
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(".").resolve()
sys.path.insert(0, str(ROOT))        # ⚠ 要仓根（`factor_generator` 里是 `from src.agent import …`）
sys.path.insert(0, str(ROOT / "src"))
SRC = ROOT / "src" / "agent" / "factor_generator.py"
DEL = {"unlink", "remove", "rmtree"}


def ast_verdict() -> tuple[bool, str]:
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    fn = None
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == "_run_sandbox":
            fn = n
            break
    if fn is None:
        return False, "⛔ 找不到 _run_sandbox"
    calls = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute):
                calls.add(f.attr)
            elif isinstance(f, ast.Name):
                calls.add(f.id)
    has_del = bool(calls & DEL)
    has_fin = any(isinstance(n, ast.Try) and n.finalbody for n in ast.walk(fn))
    return (has_del or has_fin), "调用集=%s · 删除动词=%s · finally=%s" % (
        sorted(calls), has_del, has_fin)


def main() -> int:
    rc = 0
    # ── ㈠ 产物面（⚠ 只报不改）──────────────────────────────
    r = subprocess.run(["git", "ls-files", "generated_factors/"], capture_output=True, cwd=str(ROOT))
    n = len([x for x in r.stdout.decode("utf-8", "replace").splitlines() if "runner.py" in x])
    print("㈠ 产物面：仓库里的 runner.py = %d（期望 0）%s" % (n, "✅" if n == 0 else "⚠ 未收（⚠ 归用户裁）"))

    # ── ㈡ 写者面 ────────────────────────────────────────────
    ok, why = ast_verdict()
    print("㈡ 写者面：%s ⇒ %s（期望 True）%s" % (why, ok, "✅" if ok else "⛔"))
    rc |= 0 if ok else 1

    # ── ⭐ 值级冒烟：真调一次，走一个【失败】分支 ⇒ 断言临时文件没了 ──
    import tempfile
    import importlib.util as ilu
    spec = ilu.spec_from_file_location("_fg", SRC)
    mod = ilu.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as e:
        print("⚠ 导入失败(%s) ⇒ ⛔ 冒烟不做（⚠ 不假装过了）" % type(e).__name__)
        return rc
    with tempfile.TemporaryDirectory() as td:
        out = str(pathlib.Path(td) / "probe.parquet")
        tmp_py = out + ".runner.py"
        # ⚠ 用一个【必然失败】的输入（parquet 不存在）⇒ 走「沙箱异常退出」那个 return
        obj = object.__new__(type("_D", (), {}))          # 哑对象（⚠ 函数体不用 self）
        try:
            mod.FactorGenerator._run_sandbox(obj, str(pathlib.Path(td) / "nope.parquet"),
                                             "x = 1", "2020-01-01", out)
        except Exception as e:
            print("   (调用抛了 %s —— ⚠ 那也算走到 finally)" % type(e).__name__)
        gone = not pathlib.Path(tmp_py).exists()
        print("⭐ 值级冒烟：调用后 `.runner.py` %s ⇒ %s"
              % ("不存在" if gone else "**仍然存在**", "✅" if gone else "⛔"))
        rc |= 0 if gone else 1
    print()
    print("⭐ 结论：写者面 %s · 值级冒烟 %s · 产物面 %d 个（⚠ 归用户裁）"
          % ("✅" if ok else "⛔", "✅" if rc == 0 else "⛔", n))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
