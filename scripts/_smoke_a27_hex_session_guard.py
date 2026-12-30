# -*- coding: utf-8 -*-
"""冒烟（双向，准则 10）：`defect_claim_gate._record_decision` 对【生产日志】拒收非 hex session。

账本 `A27`③（S1 片已授权）。治的失败：手工喂靶脚本（`FIRETEST-…`/`CAPTEST-…`）忘了设
`FCG_REC_PATH` ⇒ 直写生产判定日志 ⇒ 污染 A27 要审计的那条通道。

不加载真闸的环境：把 `_PROD_REC_PATH` / `_REC_PATH` 都指到 tmp（⚠ 影子生产路径，⛔ 绝不碰真
logs/defect_claim_gate_decisions.jsonl），再拿 `CAPTEST-27ca32` 喂 `_record_decision`。

* 修复版（工作区）  ⇒ 非 hex 不写 ⇒ 文件不存在/空     ⇒ max=[None]
* 修复前（git HEAD） ⇒ 非 hex 照写 ⇒ 有行             ⇒ 已知坏样本真的会红

用法：python -X utf8 scripts/_smoke_a27_hex_session_guard.py
"""
from __future__ import annotations
import importlib.util
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
GATE_REL = "scripts/defect_claim_gate.py"


def _load(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _written(mod, tmpdir: pathlib.Path) -> str:
    """把该版本当「生产闸」用：写盘路径钉到 tmp，喂一个【夹具】session，看写没写。"""
    prod = tmpdir / "shadow_prod.jsonl"
    mod._PROD_REC_PATH = prod          # 影子生产路径
    mod._REC_PATH = prod
    mod.STATE = tmpdir / "fired.json"
    mod._record_decision("pass", "pass_clean", "CAPTEST-27ca32", [], "夹具")
    if not prod.exists():
        return None
    txt = prod.read_text(encoding="utf-8").strip()
    return txt or None


def main() -> int:
    fixed = _load(ROOT / GATE_REL, "g_fixed")
    head_src = subprocess.run(
        ["git", "show", f"HEAD:{GATE_REL}"],
        cwd=str(ROOT), capture_output=True, text=True).stdout
    assert head_src, "无法从 git HEAD 取修复前版本"
    with tempfile.NamedTemporaryFile("w", suffix="_gate_head.py", delete=False,
                                     encoding="utf-8") as tf:
        tf.write(head_src)
        head_path = pathlib.Path(tf.name)
    old = _load(head_path, "g_head")

    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        (d / "f").mkdir(); (d / "o").mkdir()
        w_fixed = _written(fixed, d / "f")
        w_old = _written(old, d / "o")

    print("[FIXED  ] 非 hex 写入结果 = %r" % w_fixed)
    print("[PRE-FIX] 非 hex 写入结果 = %r" % w_old)
    ok = (w_fixed is None and w_old is not None)
    print("PASS: 修复版拒收、修复前照写（双向）" if ok
          else "FAIL: fixed=%r(期望 None) · pre-fix=%r(期望 非空)" % (w_fixed, w_old))
    head_path.unlink(missing_ok=True)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
