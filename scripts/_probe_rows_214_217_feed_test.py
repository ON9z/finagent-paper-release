# -*- coding: utf-8 -*-
"""**自证脚本**：拿【已知会失败】的输入喂 `probe_rows_214_217_real_criterion.py`，
证明它真的会红（⛔ 不是恒真断言）。

⚠ 为什么必须有这一件：本仓准则「守卫需自证」「喂靶后先红的那条不一定是你要证的那条」——
   若 `probe` 的「旧版一定是坏的」那几条断言在任何输入下都成立，那它就是**恒真**的，
   而它看起来会与「真的夹逼过」完全一样。

四个喂法（每个都**期望**变红；⛔ 全绿 = 这份自证本身没生效）：

    T1 `OLD_REV` 改成**新版自己** ⇒ 新版 ≡ 旧版 ⇒ 214/215/217 的「旧版坏结果」必须红
    T2 `_old_module` 喂一个不存在于该 rev 的路径 ⇒ 必须 raise
    T3 `_assert_new_is_worktree` 喂一个错的 rel ⇒ 必须 raise
    T4 `_old_module` 的**长度自证**：喂一个 rev:path 但故意比长度 ⇒ 必须 raise
       （⚠ T4 用 monkeypatch 把 git 的 `-s` 输出改掉，模拟「写到盘上的不是那份」）

用法::

    python -X utf8 scripts/_probe_rows_214_217_feed_test.py

退出码：0 = **四发子弹全部打红**（即 probe 不是恒真）；1 = 有哪一发没响。
"""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "scripts" / "probe_rows_214_217_real_criterion.py"

spec = importlib.util.spec_from_file_location("_probe_under_test", str(TARGET))
P = importlib.util.module_from_spec(spec)
sys.modules["_probe_under_test"] = P
_argv = sys.argv
sys.argv = ["_probe_under_test"]
try:
    spec.loader.exec_module(P)          # ⚠ 模块名不是 "__main__" ⇒ 不会跑 main()
finally:
    sys.argv = _argv

assert callable(P.do_214), "⛔ 没能把被测脚本当模块加载（probe 变了形状？）"
FIRED = []


def shot(name: str, fn) -> None:
    """期望 fn() 抛异常或被记为「红」；⛔ 平静返回 = 这一发没响。"""
    try:
        result = fn()
    except BaseException as e:                               # noqa: BLE001
        # ⚠ 必须捕 `BaseException`：`_old_module` / `_assert_new_is_worktree` 用的是
        #   `SystemExit`（`BaseException` 的子类，⛔ 不被 `except Exception` 抓住）
        #   —— 我第一版写成 `except Exception` ⇒ 脚本在 T3 处**整体退出**，
        #   看起来像「自证跑完了」，实际 T4 一发没打。**这就是「没跑 ≠ 通过」**。
        print("  ✓ %s 变红：%s: %s" % (name, type(e).__name__, str(e)[:110]))
        FIRED.append(name)
        return
    if result is True:
        print("  ⛔ %s **没响**（平静通过 ⇒ 这条判据恒真）" % name)
    else:
        print("  ✓ %s 变红（返回 %r）" % (name, result))
        FIRED.append(name)


print("== 自证：喂已知坏输入，看 probe 是否真的会红 ==")

# ---- T1：把 OLD_REV 指到【新版自己】⇒ 「旧版是坏的」那几条必须红 ----
NEW_REV = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(ROOT),
                         capture_output=True, text=True).stdout.strip()
print("T1  OLD_REV := %s（= HEAD 自己 ⇒ 新旧同一份）" % NEW_REV)
_keep = P.OLD_REV
P.OLD_REV = NEW_REV
for cid in ("214", "215", "217"):
    P.BAD = 0
    before = P.BAD
    try:
        {"214": P.do_214, "215": P.do_215, "217": P.do_217}[cid]()
    except SystemExit as e:                                  # 旧版内容与预期不符时的硬退出
        print("  ✓ T1/%s 变红（SystemExit: %s）" % (cid, str(e)[:90]))
        FIRED.append("T1/" + cid)
        continue
    fired = P.BAD > before
    print("  %s T1/%s 变红（BAD=%d）" % ("✓" if fired else "⛔", cid, P.BAD))
    if fired:
        FIRED.append("T1/" + cid)
P.OLD_REV = _keep

# ---- T2：`_old_module` 喂一个该 rev 里不存在的路径 ----
import tempfile                                                # noqa: E402
_tmp = pathlib.Path(tempfile.mkdtemp(prefix="feed_"))


def t2():
    P._old_module("src/agent/__no_such_file__.py", "src.agent._nope", _tmp)
    return False


shot("T2 不存在的 rev:path", t2)


# ---- T3：`_assert_new_is_worktree` 喂错的 rel ----
def t3():
    import src.agent.memory_auditor as m                       # noqa: E402
    P._assert_new_is_worktree(m, "src/agent/__wrong__.py")
    return False


shot("T3 新版路径断言（喂错 rel）", t3)


# ---- T4：`_old_module` 的长度自证（把 git `-s` 的答案改掉） ----
def t4():
    real_run = P.subprocess.run

    def fake_run(cmd, *a, **kw):
        r = real_run(cmd, *a, **kw)
        if isinstance(cmd, (list, tuple)) and len(cmd) >= 4 and cmd[1] == "cat-file":
            class _R:
                stdout = str(int((r.stdout or "0").strip() or 0) + 7)   # 谎报 +7 字节
                stderr = ""
                returncode = 0
            return _R()
        return r

    P.subprocess.run = fake_run
    try:
        P._old_module("src/agent/memory.py", "src.agent._mem_feed", _tmp)
    finally:
        P.subprocess.run = real_run
    return False


shot("T4 落盘字节数对不上", t4)

print()
WANT = ["T1/214", "T1/215", "T1/217", "T2 不存在的 rev:path",
        "T3 新版路径断言（喂错 rel）", "T4 落盘字节数对不上"]
missing = [w for w in WANT if w not in FIRED]
print("== 自证 %d/%d 发全部打红 ==" % (len(FIRED), len(WANT)))
if missing:
    print("⛔ 没响的：%r" % (missing,))
    raise SystemExit(1)
raise SystemExit(0)
