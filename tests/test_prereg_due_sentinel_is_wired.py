# -*- coding: utf-8 -*-
"""`prereg_due_sentinel` 必须**真接进每会话体检**，且**自己会响**。

## 为什么立这道闸

⭐ `scripts/prereg_flow_chase_correction.py:55` 逐字写着「未来交易日 <466(main) **只记录不判定**；
满 466 一次性判定(a)」，而那个到期点是 **≈2028-08**。
⚠ **实测**：全仓搜 `data_insufficiency_threshold` = **1 处**（就在定义它的文件里）
⇒ ⭐ **那条规则是【声明】，没有消费者，也没有任何东西会提醒「还差多少」** ——
⭐ 同族于本仓「**接了线但从未被看见**」，⚠ 而它连"线"都还没有。

⇒ ⭐ 所以本闸守两件，**两件都不能少**：
  ① **哨兵真的在体检输出里**（⚠ 「接线 ≠ 生效」：进去看**输出**，⛔ 不看它写没写）
  ② **哨兵自己会响**（日历打不开 ⇒ 必须**大声**说「没跑成」，⛔ 不许静默 0 条）

⚠ 只读；⛔ 不跑 `check_pending.py` 本体（那会连库，太重）——
  ⭐ 本闸用**源码级**判「接线」+ **进程级**判「会响」。
"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SENTINEL = ROOT / "scripts" / "prereg_due_sentinel.py"
ENTRY = ROOT / "scripts" / "check_pending.py"
PY = sys.executable

NAME = "prereg_due_sentinel"
NAME_VAR = "_ps"          # ⭐ 本块在 check_pending.py 里的局部变量名（⚠ 判据钉在它上面）
# ⚠ 下界：入口文件的行数（⛔ 防「文件被清空 ⇒ 找不到 ≠ 没接线」）
MIN_ENTRY_LINES = 500


def _real_invocations(path: pathlib.Path, name: str) -> list[int]:
    """返回**非注释行**里提到 name 的行号（⚠ 与本仓 `A76` 那条闸同一判据）。"""
    out = []
    for i, ln in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if name not in ln:
            continue
        if ln.lstrip().startswith("#"):
            continue
        out.append(i)
    return out


def test_entry_is_not_vacuous():
    """⭐ 下界：入口文件必须找得到且够大 —— ⛔「没找到」不等于「没接线」。"""
    assert ENTRY.is_file(), "⛔ 入口 %s 不存在" % ENTRY.name
    assert SENTINEL.is_file(), "⛔ 哨兵 %s 不存在" % SENTINEL.name
    n = len(ENTRY.read_text(encoding="utf-8", errors="replace").splitlines())
    assert n >= MIN_ENTRY_LINES, (
        "⛔ 入口只有 %d 行（下界 %d）⇒ ⭐ 文件被清空或读错了" % (n, MIN_ENTRY_LINES))


def test_sentinel_is_really_wired_into_the_entry():
    """⭐ 核心断言①：哨兵在体检入口里**有真调用**（⚠ 注释里提到 ⛔ 不算）。

    ⚠⚠ **本判据被我自己的一次喂靶【加强】过**（2026-09-27）：第一版只看
      「非注释行里出现 `prereg_due_sentinel` 这个词」——
      ⭐ 那次喂靶（注释掉加载那两行）**没红**，而我一查才发现：**带这个名字的那行没被注释**
      （名字在 `os.path.join(ROOT, "scripts", "prereg_due_sentinel.py")` 这个**路径实参**里）
      ⇒ ⛔ **只要路径字符串还在，第一版就会一直绿** —— 而模块可以**根本没被加载**。
    ⇒ ⭐ 所以判据加一条：**必须能在非注释行上看到它的 `report(` 被调用**。
      ⭐ 两个条件都满足才算「接线」—— 加载 + 调用。
    """
    hits = _real_invocations(ENTRY, NAME)
    assert hits, (
        "⛔ `" + NAME + "` 在 " + ENTRY.name + " 里**一处真调用都没有**（⚠ 只看非注释行）\n"
        "⇒ ⭐ 后果：那个 ≈2028-08 的到期点**又只剩一个 .py 里的字符串常量** ⇒\n"
        "   没有人会被告知「还差多少个交易日」，⚠ 而这正是本条要治的那件事。\n"
        "⇒ ⭐ 修：照 `freshness_sentinel` / `longrun_sentinel` 那块的样子接一份进 `main()` ✓")
    # ⭐ 判据加强：**光有路径串不算** —— 必须看到**本块自己的变量**真的被调。
    #   ⚠ 为什么钉 `_ps.` 而不是笼统的 `report(`：仓里别的哨兵块也有 `evaluate(`/`report(`，
    #   ⚠ 若判据写成「任意一处 report(」⇒ ⭐ **我这块被摘掉它照样绿**（= 还是空满足）。
    #   ⇒ 判据必须钉在**本块独有的标识**上。
    var = NAME_VAR
    calls = [i for i, ln in enumerate(
        ENTRY.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
        if (var + ".") in ln and not ln.lstrip().startswith("#")]
    assert calls, (
        "⛔ `" + NAME + "` 的名字在入口里（第 " + str(hits) + " 行），"
        "⚠ **但一处 `" + var + ".` 调用都找不到** ⇒\n"
        "⭐ 那说明它**只是被当成路径字符串提到**，⛔ 模块可能根本没被加载（更没被执行）。\n"
        "⇒ ⭐ 判据：**名字 + 本块自己的变量被调用，两条都要** —— 「接线 ≠ 生效」（本仓准则 09）。")


def test_selftest_passes():
    """⭐ 核心断言②：哨兵**自己的**双向喂靶必须过（⚠ 真跑，⛔ 不假设）。"""
    r = subprocess.run([PY, "-X", "utf8", str(SENTINEL), "--selftest"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120)
    assert r.returncode == 0, (
        "⛔ 哨兵自证失败（rc=%d）：\n%s\n%s" % (r.returncode, r.stdout[-800:], r.stderr[-400:]))
    assert "自证通过" in r.stdout, (
        "⛔ rc=0 但**没看到「自证通过」** —— ⚠ rc 与「它真的自证了」是两件事：\n%s"
        % r.stdout[-400:])


def test_selftest_fails_on_known_bad():
    """⭐⭐ 自证：把喂靶里的**断言**弄坏 ⇒ 必须真的红（⚠ 证明它⛔ 不是恒绿）。"""
    src = SENTINEL.read_text(encoding="utf-8")
    # ⭐ 已知坏样本：把自证里那条「分类器只该判 BAD_DUE 到期」的断言反过来
    bad = src.replace('assert due == {"BAD_DUE"}', 'assert due == {"__NEVER__"}')
    assert bad != src, "⛔ 没找到要改的那一行 ⇒ 本自证无效（⚠ 换了措辞就该改这里）"
    tmp = ROOT / "scripts" / "_tmp_bad_sentinel_selftest.py"
    tmp.write_text(bad, encoding="utf-8")
    try:
        r = subprocess.run([PY, "-X", "utf8", str(tmp), "--selftest"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        assert r.returncode != 0, (
            "⛔⛔ 喂了已知坏样本却 rc=0 = 那道自证是恒绿的：\n%s" % r.stdout[-500:])
    finally:
        tmp.unlink(missing_ok=True)


def test_report_shouts_when_the_calendar_is_broken():
    """⭐⭐ 自证：日历打不开时**必须大声**（⛔ 不许静默 0 条）—— 「失败不静默」那条铁律。"""
    probe = ROOT / "scripts" / "_tmp_probe_loud.py"
    # ⚠ 用**拼接**造这段源码：⛔ 不用 `%` 格式化 —— 里面那个 print('RC=%d' % rc) 的 `%d`
    #   会被外层格式化吃掉（⚠ 同族于我早先在 test_sql_bj_filter_coverage_census 踩的 `%` 坑）。
    probe.write_text(
        "import importlib.util as u, sys\n"
        "sys.path.insert(0, " + repr(str(ROOT)) + ")\n"
        "spec = u.spec_from_file_location('s', " + repr(str(SENTINEL)) + ")\n"
        "m = u.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "class Bad:\n"
        "    def ok(self): return False\n"
        "    err = 'FAKE: calendar exploded'\n"
        "rc = m.report(m.evaluate(Bad(), __import__('datetime').date.today()))\n"
        "print('RC=' + str(rc))\n",
        encoding="utf-8")
    try:
        r = subprocess.run([PY, "-X", "utf8", str(probe)], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120)
        assert "没跑成" in r.stdout, (
            "⛔⛔ 日历坏了却没大声说 ⇒ 静默失败：\n%s" % r.stdout[-500:])
        assert "RC=2" in r.stdout, "⛔ 没有报出 rc=2：\n%s" % r.stdout[-300:]
    finally:
        probe.unlink(missing_ok=True)
