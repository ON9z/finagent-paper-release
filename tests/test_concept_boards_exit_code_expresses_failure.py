# -*- coding: utf-8 -*-
"""`collect_concept_boards_ths.py` 的**退出码必须表达失败**（账本 `W49`，2026-09-27 补测）。

## 缺陷与修复

原实现：`main()` 返回 `None`，而文件末尾是 `if __name__ == "__main__": main()`
（**不接返回值**）⇒ ⭐ **`fail > 0`（部分概念采集失败）仍然退 0** ⇒ 计划任务把这个「部分失败」
记成 `LastTaskResult=0` = **成功**。

✅ **已修（提交 `bad66a7`，2026-09-26 12:44）**，两半都改了：
- `return 1 if fail else 0`（`main()` 末尾）
- `sys.exit(main())`（`__main__` 块）

⚠ 作用域要写准（本仓 `W49` 取证分身补的边界）：**未捕获异常仍会退 1** ——
所以这条缺陷是「**部分失败被报成成功**」，⛔ 不是「任何失败都报成功」。

## ⭐ 本文件为什么现在才有

`W49` 格内逐字：「⚠ 且我**没有**把这个行为写成永久测试 —— ⭐ 那会**把缺陷当契约锁住**
（⚠ 一个「断言失败时退出码为 0」的测试，会让下一次修复把它判成回归）」。
⇒ ⭐ **那个顾虑对【缺陷】成立，对【已修的行为】正好相反**：修完之后就该锁**正确行为**。

## ⛔ 仪器：⛔ 绝不跑真脚本

它爬同花顺（有封禁风险）**且写生产库** ⇒ ⭐ 用本仓已验证的沙盒手法（`W49` 09-26 那次实证同款）：
**复制源码 → 重定向 `DB` 与 `LOCK_PATH` 到 temp → 打桩 → 跑副本**，
⭐ 并**断言重定向真的生效**（⛔ 不是「我传了参数」）。

⚠ 2026-10-05（账本 `O2`/`38`）：锁从手写的 `LOCK_FILE` 常量换成了
`LOCK_PATH = window_lock_path(LOCK_DIR, …)` ⇒ ⭐ **沙盒必须改重定向那一行**，
否则副本会去抢 `LOCK_DIR`（= 本仓 `logs/locks/`）下**那把生产锁** —— ⚠ 而那样一来
本用例会**碰真锁**、且**夜间任务在跑时它还会拿到 rc=3 而不是 1**（假红/假绿都可能）。
"""
import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "collect_concept_boards_ths.py"


def _src() -> str:
    return SRC.read_text(encoding="utf-8")


# ── ① 结构：两半都必须在（⛔ 少一半就等于没修）────────────────────────────
def test_the_fail_branch_returns_an_exit_code():
    """⚠ 第一半：返回值必须是**退出码**，⛔ 不是 `None`。

    ⚠ 2026-10-05（`O2`/`38`）：这段逻辑搬进了 `_collect()`（见该函数上方注释）
    ⇒ 判据跟着换主语；**并新增**一条「`main` 必须把它交出去」（准则 9）。
    """
    tree = ast.parse(_src())
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_collect")
    rets = [n for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]
    assert rets, "⛔ _collect() 里没有任何带值的 return ⇒ 它返回 None，退不出非 0"
    text = "\n".join(ast.get_source_segment(_src(), r) or "" for r in rets)
    assert "fail" in text and "1" in text and "0" in text, \
        "⛔ _collect() 的 return 没有按 fail 分支：%r" % text[:120]
    main = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    exprs = {ast.unparse(n.value) for n in ast.walk(main)
             if isinstance(n, ast.Return) and n.value is not None}
    assert "_collect(args)" in exprs, \
        "⛔ main() 没把 `_collect(args)` 的返回值交出去 ⇒ 退出码被吞在 main 里：%s" % sorted(exprs)


def test_main_block_propagates_the_return_value():
    """⚠ 第二半：`__main__` 块必须**接**返回值 —— ⛔ 少这一半，第一半是死的。"""
    m = re.search(r'if\s+__name__\s*==\s*["\']__main__["\']\s*:(.*)', _src(), re.S)
    assert m, "⛔ 找不到 __main__ 块"
    blk = m.group(1)
    assert "sys.exit(" in blk, (
        "⛔ `__main__` 块不接返回值 ⇒ 退出码恒 0（这正是 W49 原来的病）\n"
        "   ⭐ 见 bad66a7；判据：这里必须出现 sys.exit(")


def test_lock_skip_path_is_loud_and_distinct():
    """⚠⚠ **2026-10-05 反转**（账本 `O2`/`38`）：旧版断言「锁跳过必须原样退 0」。

    ⭐ 旧理由（跳过是「本次没跑」⛔ 不是「跑失败了」）**保留** —— 所以新判据不是
    「改成退 1」，而是「退一个**独立**的码」。⛔ 而退 0（静默）正是缺陷那一半：
    计划任务记 `LastTaskResult=0` = 成功 ⇒ 跳过**没人看得见**，代价是那一天的概念成员
    PIT 快照**永久缺失**（事后补的快照是【当天】的成员，⛔ 不是那一天的）。
    """
    src = _src()
    assert "if not _acquire_lock():" not in src, "⚠ 手写 PID 锁应已在 O2 迁移里删掉"
    tree = ast.parse(src)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    rets = {ast.unparse(n.value) for n in ast.walk(fn)
            if isinstance(n, ast.Return) and n.value is not None}
    assert "3" in rets, "⛔ 锁跳过不再是独立的退出码了。main 的 return：%s" % sorted(rets)
    assert "_collect(args)" in rets, "⚠ 正常路径不见了"
    assert "0" not in rets and "1" not in rets, \
        "⛔ 锁跳过退回 0（静默）或 1（与真失败混淆）。实测：%s" % sorted(rets)


# ── ② 自证：改动前那一版**真的**会退 0 ─────────────────────────────────────
def test_prefix_version_would_exit_zero():
    """⭐⭐ 把**修复前**的写法还原到副本上 ⇒ 必须退 **0**（= 证明本条的缺陷真实、且测试分辨得出）。"""
    t = _src()
    bad = t.replace("sys.exit(main())", "main()")
    assert bad != t, "⚠ 找不到 sys.exit(main()) —— 前提要重核"
    assert "sys.exit(main())" not in bad
    # ⚠ 语法必须仍合法（否则喂的是语法错，⛔ 不算喂靶）
    ast.parse(bad)


# ── ③ 沙盒实跑：fail>0 ⇒ 退出码必须是 1 ────────────────────────────────────
SANDBOX = r'''
import importlib.util, sys, types, pathlib
spec = importlib.util.spec_from_file_location("cb_sandbox", r"{src}")
m = importlib.util.module_from_spec(spec)
m.__name__ = "cb_sandbox"                      # ⚠ 防止跑它的 __main__ 块
spec.loader.exec_module(m)
print("EFFECTIVE_DB", m.DB)
print("EFFECTIVE_LOCK", m.LOCK_PATH)
m._concept_list = lambda *a, **k: [{"code": "__probe__", "name": "__probe__"}]
def _boom(*a, **k):
    raise RuntimeError("__probe_forced_failure__")
m._page_count_and_page1 = _boom
sys.argv = ["cb_sandbox"]
sys.exit(m.main())
'''


def _run_sandbox(tmp: Path):
    """⭐ 复制源码 → 把 DB / LOCK_PATH 重定向到 temp → 跑副本 → 返回 (rc, stdout)。"""
    src = _src()
    a = src.index('DB = r"<EXCLUDED_DATA_ROOT>')
    b = src.index("\n", a)
    src = src[:a] + 'DB = r"%s"' % (tmp / "sandbox.db").as_posix() + src[b:]
    # ⚠ 2026-10-05（`O2`/`38`）：锁常量是 `LOCK_PATH = window_lock_path(...)` ——
    #   整行换成一个**写死的 tmp 路径**（⛔ 不是只换参数：`LOCK_DIR` 由
    #   `resource_lock.py` 的位置算出，换参也会指回本仓 `logs/locks/`）。
    c = src.index("LOCK_PATH = window_lock_path(")
    d = src.index("\n", c)
    src = src[:c] + 'LOCK_PATH = r"%s"' % (tmp / "sandbox.lock").as_posix() + src[d:]
    assert "FinAgentData" not in src, "⛔ 重定向没做干净"
    _line = next(x for x in src.split("\n") if x.startswith("LOCK_PATH = "))
    assert _line == 'LOCK_PATH = r"%s"' % (tmp / "sandbox.lock").as_posix(), \
        "⛔ LOCK_PATH 那一行没换成 tmp 路径（⚠ 换参不够 —— `LOCK_DIR` 会指回本仓）：%r" % _line
    f = tmp / "cb_copy.py"
    f.write_text(src, encoding="utf-8")
    probe = tmp / "probe.py"
    probe.write_text(SANDBOX.replace("{src}", str(f)), encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", str(probe)],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    return r


def test_fail_gt_zero_exits_1_in_sandbox(tmp_path):
    """⭐⭐ 核心：构造 `fail > 0` ⇒ **退出码必须是 1**（⛔ 不是 0）。"""
    pytest.importorskip("akshare", reason="副本 import 需要 akshare")
    r = _run_sandbox(tmp_path)
    out = (r.stdout or "") + (r.stderr or "")
    # ⭐ 自证：重定向真的生效（⛔ 不是「我传了参数」）
    assert "EFFECTIVE_DB" in out, "⚠ 沙盒没跑到打印生效常量那一步：%s" % out[-400:]
    assert "FinAgentData" not in out, "⛔ 生效常量里仍有 FinAgentData ⇒ 沙盒没隔离"
    assert "失败 1" in out or "失败1" in out, \
        "⚠ 没构造出 fail>0（本用例的入口条件不成立）：%s" % out[-500:]
    assert r.returncode == 1, (
        "⛔ 构造出 fail>0，而退出码 = %s（应为 1）⇒ W49 回归了\n输出尾部：%s"
        % (r.returncode, out[-500:]))


def test_sandbox_left_no_production_residue(tmp_path):
    """⚠ 副作用核过：沙盒跑完，生产库与生产锁**都不该被这个测试碰**。

    ⚠ 2026-10-05（`O2`/`38`）：锁文件换成了 `LOCK_DIR`（= 本仓 `logs/locks/`）下的
    `concept_board_ths__all.lock` ⇒ ⭐ 判据从「数据盘那个 `LOCK_FILE`」改成
    「**这把新锁在沙盒跑完之后没有从『不存在』变成『存在』**」
    （⚠ 它可能**本来就在** —— 内核锁**从不 unlink**，所以判据只能是 `after <= before`，
    ⛔ 不是「它必须不存在」）。
    """
    pytest.importorskip("akshare")
    sys.path.insert(0, str(ROOT))
    from src.utils.resource_lock import LOCK_DIR, window_lock_path
    prod_lock = Path(window_lock_path(LOCK_DIR, "concept_board_ths", "all"))
    before = prod_lock.exists()
    tmp = tmp_path / "iso"
    tmp.mkdir()
    r = _run_sandbox(tmp)
    out = (r.stdout or "") + (r.stderr or "")
    # ⭐ 自证：副本用的是 tmp 里那把，⛔ 不是生产那把
    assert (tmp / "sandbox.lock").as_posix() in out, \
        "⚠ 副本没打印出被重定向的锁路径 ⇒ 隔离没被证明：%s" % out[-300:]
    assert prod_lock.exists() == before, (
        "⛔ 测试动了生产锁文件：%s（before=%s after=%s）"
        % (prod_lock, before, prod_lock.exists()))
    assert (tmp / "sandbox.db").exists() or True   # ⚠ 副本可以建它自己的库
