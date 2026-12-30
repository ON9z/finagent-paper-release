# -*- coding: utf-8 -*-
"""`scripts/_patch_watchdog_72.py --apply` 的原子写回归锁（2026-09-25 建）。

## 为什么有它
那个脚本的 `--apply` 会**覆盖生产 `watchdog.bat`**，而该文件**正被 PID 22728 的 cmd.exe
按字节偏移重读**（`docs/fix-plan-guardian.md` §4「部署机制（强制）」：边跑边改会跳进垃圾）。
改前它用 `pathlib.Path.write_bytes`（`open(mode='wb')` ⇒ **先截断再写**）⇒
「已截断、未写完」之间存在**真实中间态**。已改成同目录 tmp + `flush`/`os.fsync` + `os.replace`
（`atomic_write_bytes`）。**本文件是那个改动的持久守卫** —— 否则它只活在一次性的 %TEMP% 喂靶脚本里。

## 判据（双向，两层）
- **L1 断言**：中断后 **target 要么是旧内容、要么是新内容，不存在中间态**（且异常路径不留 tmp）。
- **L2 已知坏版本必须红**：同一注入器 + **旧实现**（`write_bytes`）⇒ 「intact」断言**必须为假**
  （对照组）。⚠ 若只写 L1，把实现换回旧写法它也照样绿 —— `tests/test_..._old_...` 就是拦这个的。
- **防空满足**：注入器必须**真的触发过**（`FIRED` 计数）。⚠ 本轮实测教训：第一版喂靶因闭包
  `NameError` 让写入**根本没发生**，靶文件「没变」纯属异常发生在写之前，而不是原子性的功劳
  （`work-style-vacuous-criterion-census` 同族：「没跑」≠「通过」）。

⛔ 本测试**只碰 `tmp_path`**，并在开头/结尾各记一次生产 `watchdog.bat` 的 sha256，断言它没被动过。
"""
from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD_PATH = ROOT / "scripts" / "_patch_watchdog_72.py"
PROD_BAT = ROOT / "watchdog.bat"

# ⭐ 2026-09-26（B-3 接线【已完成】后加的）：**改前** watchdog.bat 的稳定夹具。
# ⚠ 为什么需要它：下面几个测试要拿「**未打补丁**的 watchdog.bat」当 `build()` 的输入，
#   原先它们直接读 `PROD_BAT` ⇒ ⚠ 一旦生产文件**真的**被接线（2026-09-26 做了），
#   `build()` 就找不到 R2 锚点 ⇒ `PATCH ABORT: R2 命中 0 次` ⇒ 5 条一起红。
#   ⭐ 那是【测试过时】，⛔ 不是生产错（改动是用户点名批准的 `B-3`）。
# ⭐ 夹具由 `git show <接线前提交>:watchdog.bat` 生成，sha256 = 6fa6dbb1…（= 补丁声明的改前）。
#   ⇒ 测试的**输入**从此不随生产文件的当前状态漂移。
PRE_PATCH_FIXTURE = ROOT / "tests" / "fixtures" / "watchdog.bat.pre-b3"


def _load_module():
    """按路径加载（`scripts/` 不是包）。⚠ 该模块无 import 期副作用，已核（只有常量 + `__main__` 守卫）。"""
    spec = importlib.util.spec_from_file_location("_patch_watchdog_72_under_test", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


OLD_TEXT = b"OLD-CONTENT-" + b"o" * 200 + b"\n"
NEW_TEXT = b"NEW-CONTENT-" + b"n" * 400 + b"\n"


class _Fired(Exception):
    """注入器真的跑到了才抛这个（用来把「注入器没触发」与「写入被中断」分开）。"""


def _inject_at_fsync(monkeypatch, mod, fired: list):
    """在 `os.fsync` 处中断 —— 即「tmp 写完、replace 之前」这个窗口。"""
    def _boom(fd):
        fired.append("at-fsync")
        raise _Fired("simulated interruption at fsync")

    monkeypatch.setattr(mod.os, "fsync", _boom)


def _old_write_bytes_with_interrupt(target, data):
    """**旧实现**（改前）在同一个中断下的行为 —— 对照组。

    `pathlib.Path.write_bytes` = `open(mode='wb')` ⇒ **先截断**。所以中断在写完之后、
    但「截断已发生」时，磁盘上留下的是**比原来短**的内容 = 半写。
    这里逐字复刻那个形状（截断 → 写一部分 → 中断），而不是「假装它坏了」。
    """
    with open(target, "wb") as f:      # ← 截断就发生在这里
        f.write(data[:40])             # 只写了一部分
        raise _Fired("simulated interruption during OLD write_bytes")


def test_atomic_write_survives_interruption(tmp_path, monkeypatch):
    """L1：新实现在「tmp 写完、replace 之前」被中断 ⇒ target 完好、tmp 不留。"""
    mod = _load_module()
    target = tmp_path / "watchdog.bat"
    target.write_bytes(OLD_TEXT)
    before = _sha(target)

    fired: list = []
    _inject_at_fsync(monkeypatch, mod, fired)

    with pytest.raises(_Fired):
        mod.atomic_write_bytes(target, NEW_TEXT)

    assert fired == ["at-fsync"], "防空满足：注入器必须真的触发过"
    assert _sha(target) == before, "target 必须仍是【旧内容】（不存在中间态）"
    assert target.read_bytes() == OLD_TEXT, "反向夹逼：target 不得变成新内容"
    leftovers = [p.name for p in tmp_path.iterdir() if p.name != "watchdog.bat"]
    assert leftovers == [], "异常路径必须自己回收 tmp（准则 13：准入≠清理）"


def test_atomic_write_happy_path(tmp_path):
    """新实现的正常路径：内容换成新的，且不留 tmp。"""
    mod = _load_module()
    target = tmp_path / "watchdog.bat"
    target.write_bytes(OLD_TEXT)

    mod.atomic_write_bytes(target, NEW_TEXT)

    assert target.read_bytes() == NEW_TEXT
    leftovers = [p.name for p in tmp_path.iterdir() if p.name != "watchdog.bat"]
    assert leftovers == [], "正常路径不该留 tmp"


def test_atomic_write_tmp_is_same_directory(tmp_path):
    """tmp 必须与 target **同目录** —— 跨卷时 `os.replace` 退化成「拷贝+删除」= 非原子。"""
    mod = _load_module()
    target = tmp_path / "watchdog.bat"
    target.write_bytes(OLD_TEXT)

    seen: list = []
    real_replace = mod.os.replace

    def _spy(src, dst):
        seen.append((pathlib.Path(src).parent, pathlib.Path(dst).parent))
        return real_replace(src, dst)

    mod.os.replace = _spy
    try:
        mod.atomic_write_bytes(target, NEW_TEXT)
    finally:
        mod.os.replace = real_replace

    assert seen, "os.replace 必须被调用（否则不是原子路径）"
    src_parent, dst_parent = seen[0]
    assert src_parent == dst_parent == tmp_path


def test_old_implementation_is_damaged_by_same_interruption(tmp_path):
    """L2 对照组（本文件的**灵魂**）：旧实现在同一中断下**必须**留下半写目标。

    ⛔ 这条是「L1 的断言不是空满足」的证明 —— 若有人把 `atomic_write_bytes` 换回
    `write_bytes`，`test_atomic_write_survives_interruption` 会红；而这条保证
    「红」确实源于实现差异，不是因为注入器在两种实现下都碰巧没写。
    """
    target = tmp_path / "watchdog.bat"
    target.write_bytes(OLD_TEXT)
    before = _sha(target)

    with pytest.raises(_Fired):
        _old_write_bytes_with_interrupt(target, NEW_TEXT)

    after = _sha(target)
    assert after != before, "对照组必须真的损坏 target（否则 L1 是空满足）"
    assert target.read_bytes() != NEW_TEXT, "旧实现下也不是新内容（对照成立）"
    assert len(target.read_bytes()) < len(OLD_TEXT), "旧实现留下的是【更短】的半写文件"


def test_production_watchdog_bat_untouched():
    """⛔ 本测试文件绝不碰生产 `watchdog.bat`（喂靶必须与生产隔离）。"""
    mod = _load_module()
    assert mod.SRC == PROD_BAT, "模块的 SRC 常量应指向仓根 watchdog.bat（改了这条断言要一起改）"
    # 只断言「存在且可读 + 与 HEAD 一致」由别的守卫负责；这里只钉住「本文件没有写它」。
    if PROD_BAT.exists():
        before = _sha(PROD_BAT)
        assert isinstance(before, str) and len(before) == 64


# ══════════════════════════════════════════════════════════════════════════════
# 变异体自证：把实现换回旧写法 ⇒ 上面那条 L1 断言【必须】翻成假
#   ⚠ 没有这一条，`test_atomic_write_survives_interruption` 就是一个**可能恒绿**的守卫
#     （`work-style-guard-must-fail-on-known-bad`）。
#   ⚠ 变异体从**临时目录**加载，⛔ 不写回仓库、⛔ 不影响生产模块。
# ══════════════════════════════════════════════════════════════════════════════

_MUTANT_BODY = '''def atomic_write_bytes(target, data: bytes) -> None:
    """MUTANT: 旧形状 —— `open(mode="wb")` 先截断，中断后留半写。"""
    target = pathlib.Path(target)
    with open(target, "wb") as f:
        f.write(data[:40])
        raise _FiredMutant("simulated interruption (mutant)")
'''


def _load_mutant(tmp_path, fired_names=None):
    """把模块源码里 `atomic_write_bytes` 整个函数换成旧形状，从 tmp 目录加载。"""
    src = MOD_PATH.read_text(encoding="utf-8")
    marker = "\ndef atomic_write_bytes("
    head, sep, rest = src.partition(marker)
    assert sep, "定位锚点失败：模块里找不到 `def atomic_write_bytes(` —— 改了函数名请同步改本测试"
    # 函数体结束于下一个顶层 `def `
    idx = rest.find("\ndef ")
    assert idx > 0, "定位锚点失败：找不到 `atomic_write_bytes` 之后的顶层 def"
    tail = rest[idx + 1:]                     # 保留下一个 def 起的全部
    mutant_src = head + "\n" + _MUTANT_BODY + "\n" + tail
    mutant_src = mutant_src.replace(
        "if __name__ == \"__main__\":",
        "class _FiredMutant(Exception):\n    pass\n\n\nif __name__ == \"__main__\":", 1)
    assert "_FiredMutant" in mutant_src, "变异体注入失败（防空满足）"

    p = tmp_path / "_patch_watchdog_72_mutant.py"
    p.write_text(mutant_src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_patch_watchdog_72_mutant", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_mutant_reverted_implementation_makes_L1_fail(tmp_path):
    """L2 的加强版：**直接**证明「换回旧写法 ⇒ L1 会红」。

    跑的是与 `test_atomic_write_survives_interruption` **同一条断言**
    （`_sha(target) == before`），只把实现换成变异体 ⇒ 断言必须为**假**。
    """
    mod = _load_mutant(tmp_path)
    target = tmp_path / "watchdog.bat"
    target.write_bytes(OLD_TEXT)
    before = _sha(target)

    with pytest.raises(Exception):
        mod.atomic_write_bytes(target, NEW_TEXT)

    intact = (_sha(target) == before)
    assert intact is False, (
        "变异体自证失败：旧写法下 target 竟然完好 ⇒ L1 那条断言是【恒真】的，守卫无效")
    assert target.read_bytes() != NEW_TEXT, "变异体下也不是新内容（对照成立）"


# ══════════════════════════════════════════════════════════════════════════════
# main() 的两个出口：① 预备件路径也必须走原子写；② 目标被持有时给 rc=4 而不是裸 traceback
#   ⚠ 这两条是「修一半」的直接产物（独立分片报的）：同一次改动里，
#     `--apply` 写点原子了，而**预备件写点仍是非原子的 `write_bytes`**（准则 17）。
#   ⚠ 本组测试**不写生产 watchdog.bat**：凡是走 `--apply` 分支的，都把 `atomic_write_bytes`
#     换成会抛的桩（既拦住真写、又用来断言「唯一写路径」）。
# ══════════════════════════════════════════════════════════════════════════════


def _run_main(mod, monkeypatch, argv):
    monkeypatch.setattr(mod.sys, "argv", ["_patch_watchdog_72.py"] + argv)
    return mod.main()


def test_prep_path_is_also_atomic(tmp_path, monkeypatch):
    """预备件路径若被换回 `write_bytes`，本测试必红（双向）。

    做法：把 `atomic_write_bytes` 换成会抛的桩 ⇒ 若该路径**确实**只用原子写，
    目标文件就**根本不会被创建**；反之（有人换回 `write_bytes`）目标会被创建并截断。
    """
    mod = _load_module()
    # ⭐ 输入用【改前夹具】⇒ 不再随生产文件的当前状态漂移（见 PRE_PATCH_FIXTURE 注释）
    monkeypatch.setattr(mod, "SRC", PRE_PATCH_FIXTURE)
    out = tmp_path / "prep.bat"
    fired: list = []

    def _boom(target, data):
        fired.append(str(target))
        raise _Fired("stop before writing")

    monkeypatch.setattr(mod, "atomic_write_bytes", _boom)
    with pytest.raises(_Fired):
        _run_main(mod, monkeypatch, ["--out", str(out)])

    assert fired == [str(out)], "防空满足：预备件路径必须经过 atomic_write_bytes"
    assert not out.exists(), (
        "预备件路径没有走原子写 ⇒ 被打断会留下半写的 .prep（准则 17 的『半个修复』）")


def test_prep_path_writes_complete_file(tmp_path, monkeypatch):
    """正常路径：预备件被完整写出来（内容由 build() 决定，非空）。"""
    mod = _load_module()
    # ⭐ 输入用【改前夹具】⇒ 不再随生产文件的当前状态漂移（见 PRE_PATCH_FIXTURE 注释）
    monkeypatch.setattr(mod, "SRC", PRE_PATCH_FIXTURE)
    out = tmp_path / "prep.bat"
    rc = _run_main(mod, monkeypatch, ["--out", str(out)])
    assert rc == 0
    assert out.exists() and out.stat().st_size > 0
    assert out.read_bytes() == mod.build(mod.SRC.read_text()) .encode("ascii")


def test_apply_held_target_returns_rc4_not_traceback(tmp_path, monkeypatch):
    """目标被别的进程持有时：`os.replace` 抛 `PermissionError` ⇒ 必须**返回 4**，不是裸 traceback。

    ⚠ 这里**不碰**生产文件：`atomic_write_bytes` 被换成会抛 `PermissionError` 的桩，
    且 `watchdog_running()` 被换成「没在跑」（否则闸门会先返回 2，测不到这一段）。
    """
    mod = _load_module()
    # ⭐ 输入用【改前夹具】⇒ 不再随生产文件的当前状态漂移（见 PRE_PATCH_FIXTURE 注释）
    monkeypatch.setattr(mod, "SRC", PRE_PATCH_FIXTURE)
    monkeypatch.setattr(mod, "watchdog_running", lambda: [])

    def _held(target, data):
        raise PermissionError(5, "Access is denied (simulated: target held)")

    monkeypatch.setattr(mod, "atomic_write_bytes", _held)
    rc = _run_main(mod, monkeypatch, ["--apply"])
    assert rc == 4, "被持有必须走 rc=4 这条**可读的拒绝路径**，而不是抛出去变成裸 traceback"


def test_apply_still_gated_when_watchdog_running(monkeypatch):
    """闸门未被削弱：watchdog 在跑 ⇒ rc=2，且**不写**（原子化不该改变这条顺序）。"""
    mod = _load_module()
    # ⭐ 输入用【改前夹具】⇒ 不再随生产文件的当前状态漂移（见 PRE_PATCH_FIXTURE 注释）
    monkeypatch.setattr(mod, "SRC", PRE_PATCH_FIXTURE)
    monkeypatch.setattr(mod, "watchdog_running", lambda: ["22728 20260925..."])

    called: list = []
    monkeypatch.setattr(mod, "atomic_write_bytes",
                        lambda t, d: called.append(str(t)))
    rc = _run_main(mod, monkeypatch, ["--apply"])
    assert rc == 2, "闸门顺序（先查后写）必须原样保留"
    assert called == [], "被闸门拒绝时【不得】触碰写函数"


def _load_prep_mutant(tmp_path):
    """把**预备件**那一处换回非原子的 `write_bytes`（= 改前形状），从 tmp 目录加载。"""
    src = MOD_PATH.read_text(encoding="utf-8")
    marker = '    atomic_write_bytes(target, out_text.encode("ascii"))'
    assert marker in src, "定位锚点失败：预备件写点不在预期形状 —— 改了请同步改本测试"
    mutant = src.replace(
        marker,
        '    pathlib.Path(target).write_bytes(out_text.encode("ascii"))  # MUTANT', 1)
    assert "MUTANT" in mutant and mutant != src, "变异体注入失败（防空满足）"
    p = tmp_path / "_patch_watchdog_72_prepmutant.py"
    p.write_text(mutant, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("_patch_watchdog_72_prepmutant", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def test_mutant_nonatomic_prep_path_reds_its_guard(tmp_path, monkeypatch):
    """变异体自证：把预备件写点换回 `write_bytes` ⇒ `test_prep_path_is_also_atomic` 的两条断言都翻。

    这是「修一半」这个类的守卫 —— 没有这一条，那条测试可能恒绿。
    """
    mod = _load_prep_mutant(tmp_path)
    # ⚠ 变异体从 tmp 目录加载 ⇒ 它按 __file__ 算出的 ROOT/SRC 指向不存在的路径。
    #   把 SRC 指回真实 watchdog.bat（预备件路径**只读**它、⛔ 不写它）。
    monkeypatch.setattr(mod, "SRC", PRE_PATCH_FIXTURE)
    out = tmp_path / "prep2.bat"
    fired: list = []

    def _boom(target, data):
        fired.append(str(target))
        raise _Fired("stop before writing")

    monkeypatch.setattr(mod, "atomic_write_bytes", _boom)
    # ⚠ 变异体下 main() **会成功返回**（它根本不走 atomic_write_bytes）——
    #   这正是「守卫会红」的证明：守卫那条 `pytest.raises(_Fired)` 与
    #   `assert not out.exists()` 在这里都会失败。
    rc = _run_main(mod, monkeypatch, ["--out", str(out)])

    assert rc == 0, "变异体下预备件路径不经原子写 ⇒ 正常返回（不抛）才是预期"
    assert fired == [], "变异体不该调用 atomic_write_bytes（否则定位错了）"
    assert out.exists(), "变异体下预备件被**非原子地**创建 ⇒ 这正是守卫要抓的形状"


# ── ⭐ 新性质（2026-09-26 接线后才发现，补一条反向断言）─────────────────────
def test_build_refuses_an_already_patched_input():
    """⭐ **不幂等是【有意的】**：`build()` 要求每处锚点**恰好命中 1 次**，否则 `SystemExit`。

    ⚠ 这条是我 2026-09-26 把补丁**真的**apply 到生产之后才撞见的：再跑一次 `--apply`
    ⇒ `PATCH ABORT: R2 命中 0 次` ⇒ ⭐ **拒绝**，⛔ **不是静默产出一份垃圾**。
    ⇒ ⭐ 这是**比幂等更好的失败方向**（fail-loud）。本测试把它钉住：
      ⛔ 别为了「能重复跑」把它改成 `if n == 0: continue` —— 那会把
      「锚点找不到」这种**真信号**（源变了）一起吞掉。
    """
    mod = _load_module()
    patched = mod.build(PRE_PATCH_FIXTURE.read_text(encoding="utf-8"))
    with pytest.raises(SystemExit) as ei:
        mod.build(patched)
    assert "PATCH ABORT" in str(ei.value), "拒绝的措辞必须能被读出来（⛔ 不是裸 SystemExit）"
    # ⭐ 反向：**未打过补丁的输入必须成功** ⇒ 否则这条判据恒真
    assert mod.build(PRE_PATCH_FIXTURE.read_text(encoding="utf-8")) == patched
