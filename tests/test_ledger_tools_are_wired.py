# -*- coding: utf-8 -*-
r"""把两个【只写在文本里】的工具接上测试 —— 让它们的自证**会红**。

## 缺陷（`docs/handoff-20260926/audit-dropped.md` 命中 9，我 2026-09-26 复核确认）

`scripts/_ledger_edit.py`（账本编辑的唯一合法工具）与 `scripts/negation_precheck.py`
（下断言前的反向关键词预检）**都没有任何自动接线**：

```
$ grep -rln "_ledger_edit\|negation_precheck\|状态中性\|allow-status-flip" tests/   → 零命中
$ ls tests/ | grep -iE "negation|ledger_edit"                                        → 空
```

⚠⚠ **而这两个工具【本身有自证】**（`_ledger_edit selftest` 拿已知坏样本喂自己、
`negation_precheck` 有两道闸）⇒ ⭐ **缺的不是「验证」，是【强制力】**：
⛔ **手写脚本即完全绕过；删掉这两个工具，测试一个都不会红。**

⭐ 这正是本仓自己写下的那条：**「规则写在消息里 = 没写」**（HANDOFF §5.9 H1 行逐字）
—— ⚠ **同一句话对这两个工具也成立**，📌 而我只是把它写进了文档。

## 本文件钉三件（⚠ 都要求**双向**，⛔ 不只看「它跑通了」）

① `_ledger_edit selftest` 必须**报出它的坏样本全部变红**（⭐ 且报出**几条** —— 少一条就红）；
② `negation_precheck` 对**含否定词**的文本**必须命中**、对**干净的**文本**必须不命中**；
③ ⭐ **`selftest` 自己不能变成空跑**：它的每条坏样本都要在输出里**点名**（⛔ 只数总数不够 ——
   一条坏样本被换成好样本、而总行数不变时，只数总数会漏）。

## ⚠ 本文件【不碰】真实账本

两个工具都用**它们自己的**自证/只读通路（`selftest` · `--text`/`--file 只读`）。
⛔ 我不对 `docs/backlog-master-20260917.md` 做任何写操作 —— ⭐ 那要经 `_ledger_edit.py` 且需单独裁决。
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_LEDGER_EDIT = _ROOT / "scripts" / "_ledger_edit.py"
_NEGATION = _ROOT / "scripts" / "negation_precheck.py"


def _run(script: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    """跑子进程并**按 UTF-8 解码**。

    ⚠⚠ **必须显式 `encoding`**（2026-09-26 修，本文件当天新加时就是坏的）：
    子进程被强制 `-X utf8` ⇒ 它吐的是 **UTF-8** 字节；而 `text=True` 不带 `encoding`
    时父进程按 **locale** 解 —— 本机 locale = `cp936`（GBK）⇒ 中文输出直接
    `UnicodeDecodeError`（在 `subprocess` 的 reader 线程里抛）⇒ `stdout` 变成 **None**
    ⇒ 下游 `r.stdout + r.stderr` 报 `TypeError: unsupported operand type(s) for +:
    'NoneType' and 'str'`。
    ⭐ 后果不是「红得难看」，是**这三条守卫在任何人都能复现的环境里根本没在判**
    （本仓自己的话：**一条常红会让所有人对红色脱敏**）。
    ⚠ 复现它的最小形状**不需要本仓任何代码**：
    `subprocess.run([sys.executable, "-X", "utf8", <任何含中文的脚本>], text=True)`
    在 locale=cp936 的父进程里就会 None。

    ⛔ **不是**生产脚本的问题（`py_compile` OK、直接跑正常）—— 是**测试的**解码口径。
    """
    return subprocess.run([sys.executable, "-X", "utf8", str(script), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=str(_ROOT), timeout=120)


def _out(r: subprocess.CompletedProcess, script: pathlib.Path) -> str:
    """`stdout + stderr`，但**先证明解码成功**。

    ⭐ 判据（准则 10：「**没跑**」不等于「**通过**」）：`stdout is None` ⇒
    **解码失败** ⇒ ⛔ 不许让它以 `NoneType + str` 的形态糊过去（那会把
    「工具没跑」伪装成「工具报了个奇怪的错」）；本条点名**是解码失败**。
    """
    assert r.stdout is not None and r.stderr is not None, (
        "⛔ 子进程输出**解码失败**（stdout/stderr = None）—— 这不代表工具失败，"
        "而是本测试的 `_run` 解码口径坏了（见 `_run` docstring；"
        "父进程 locale 非 UTF-8 而子进程被强制 -X utf8）。\n"
        "实际脚本：%s" % script)
    return r.stdout + r.stderr


def test_run_helper_decodes_non_ascii_intact():
    """**本文件自己的入口条件守卫**（准则 10）。

    `_run` 一旦退回「不带 encoding」的写法，上面三条核心断言就会在下游以
    `NoneType + str` 崩掉 —— 红是红的，但**看不出根因**。本测试直接喂一段
    **已知含非 ASCII 的脚本**，断言它**原样解回来** ⇒ 解码口径坏了会**当场具名变红**。

    ## ✅ 喂靶实测（2026-09-26，⛔ 不是推理）

    在**本机默认环境**（父进程 `utf8_mode=0`、locale=cp936 —— 也就是 `pytest` 的跑法）：
    - 现版 `_run`（带 `encoding="utf-8"`）⇒ 本条 **PASS**
    - 把 `_run` 换回今天上线的那版（不带 `encoding`）⇒ 本条 **RED**，且报的是
      「子进程输出**解码失败**（stdout/stderr = None）」—— 正是 `_out` 要给的具名理由 ✓

    ## ⚠ 诚实的射程边界（本轮实测出来的，⛔ 别当成万能）

    ⚠ **若父进程跑在 UTF-8 模式**（`pytest -X utf8` 或 `PYTHONUTF8=1`），
    那么「不带 encoding」的 `_run` **也能正常解码** ⇒ ⭐ **本条的喂靶会假绿**
    （我第一版自证就是这么被骗的：我在 `-X utf8` 的父进程里跑 B 步，它 PASS 了）。
    ⇒ 所以下一条 `test_run_helper_passes_explicit_encoding` 用**参数级**判据补这个盲区
    —— 它与父进程编码模式**无关**，任何模式下都能红。
    """
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "_probe.py"
        p.write_text("# -*- coding: utf-8 -*-\nprint('探针：非 ASCII 往返')\n",
                     encoding="utf-8")
        got = _out(_run(p), p)
    assert "探针：非 ASCII 往返" in got, (
        "⛔ `_run` 没能原样解回非 ASCII 输出 ⇒ 解码口径退化（本文件的核心断言会跟着失明）：\n%r" % got)


def test_run_helper_passes_explicit_encoding(monkeypatch):
    """上一条的**环境无关**补丁：`_run` 必须**显式**把 `encoding` 交给 `subprocess.run`。

    ## 为什么需要它（上一条的边界我实测过）

    上一条是**行为级**判据，但它的可见性**取决于父进程的编码模式**：
    父进程一旦跑在 UTF-8 模式，退化的 `_run` 也能解码 ⇒ 它会假绿。
    本条只看「`subprocess.run` 的 kwargs 里有没有 `encoding` 这项」
    ⇒ ⭐ **任何编码模式下都能红**，补住那个盲区。

    ⚠ 它是**参数级**判据，⛔ 不是行为级 —— 它能发现「encoding 被删了」，
    发现不了「encoding 被改成别的值」；上一条负责后者。两条**互补**，都留着。
    """
    seen: dict = {}
    _real = subprocess.run

    def _spy(cmd, *a, **kw):
        seen.update(kw)
        return _real(cmd, *a, **kw)

    monkeypatch.setattr(subprocess, "run", _spy)
    _run(_LEDGER_EDIT, "--help")
    assert "encoding" in seen, (
        "⛔ `_run` 没有显式传 encoding ⇒ 父进程按 locale(cp936) 解子进程的 UTF-8 输出 "
        "⇒ 本文件的核心断言会以 NoneType+str 的形态失明（今天就是这么坏的）")
    assert str(seen["encoding"]).lower().replace("-", "") == "utf8", (
        "⛔ encoding 不是 utf-8：%r" % (seen["encoding"],))


# ── ⓪ ⚠ 前置：两个工具得真的在（⛔ 防「零对象 ⇒ 空满足 ⇒ 假绿」）────────────
def test_both_tools_exist():
    assert _LEDGER_EDIT.is_file(), "⛔ 找不到 `scripts/_ledger_edit.py` ⇒ 本文件全部空满足"
    assert _NEGATION.is_file(), "⛔ 找不到 `scripts/negation_precheck.py` ⇒ 本文件全部空满足"


# ── ① ⭐⭐ `_ledger_edit.py selftest` 必须报出【坏样本全部变红】，且逐条点名 ──
#    ⚠ 这条就是「强制力」：工具的自证一旦失效（或某个坏样本被换成好样本），这里会红。
_SELFTEST_CASES = ("裸竖线", "状态翻转", "格数变化")


def test_ledger_edit_selftest_reports_every_known_bad_case_as_red():
    r = _run(_LEDGER_EDIT, "selftest")
    out = _out(r, _LEDGER_EDIT)
    assert r.returncode == 0, (
        "⛔ `_ledger_edit.py selftest` 退出码非 0 —— 工具自己的坏样本没有如期变红：\n%s" % out[-1500:])

    # ⚠⚠ 2026-09-28 更新 —— **这是【测试过时】，⛔ 不是生产错**（准则：改绿前先问是哪一侧错）：
    #   工具**故意**不再打印写死的分母，`scripts/_ledger_edit.py:646-650` 逐字：
    #   「原来这一行写死『%d/3』（`3` 是当年只有 3 个检查点时的分母）…⭐ **分母在说谎**：
    #     新加的那几项若失败，它会印『**3/3 如期变红**』**而退出码是 1**
    #     ⇒ ⛔ **打印说全好、退出码说失败**（准则 06 的形状）。⭐ 修法：⛔ 不再打印分母」
    #   ⇒ ⭐ 但正解**不是「不报分母」**，而是**报【实跑数】** —— 就是输出里那一串 `✓` 行的条数
    #      （⚠ 实测，⛔ 不是声称）⇒ 下面**用它当下界**（⭐ 本仓铁律：数出来的闸必须断言下界）。
    m = re.search(r"selftest:\s*未如期\s*(\d+)\s*项", out)
    assert m, "⛔ selftest 没报出 `selftest: 未如期 N 项` 那行 ⇒ 格式又变了（复核本测试）：\n%s" % out[-800:]
    fails = int(m.group(1))
    assert fails == 0, (
        "⛔⛔ selftest 报了 %d 项【未如期变红】⇒ 有守卫没生效（本仓准则 10：机制要能自证）" % fails)

    # ⭐ 下界用【实跑计数】（⛔ 不用写死的分母 —— 那正是工具删掉它的理由）
    #   ⚠ 取 10 而**不是** `len(_SELFTEST_CASES)`（= 3）：⭐ 3 是**零余量** ——
    #     实测实跑 **14** 项，塌到 3 还能过 ⇒ 那道下界抓不到「坏样本被删了一批」
    #     （本仓教训：**阈值与理论下界留余量**）。⚠ 2026-09-28 实测 **14**。
    _RAN_FLOOR = 10
    ran = out.count("  ✓ ")
    assert ran >= _RAN_FLOOR, (
        "⚠ selftest 实跑 %d 项 < 下界 %d ⇒ 复核：是不是有坏样本被删了？"
        "（⚠ 下界是【实跑计数】，因工具已声明『分母不再写死』；2026-09-28 实测 14）\n%s"
        % (ran, _RAN_FLOOR, out[-900:]))

    # ⭐ 逐条点名（⛔ 只数总数不够 —— 换掉一条而总数不变时会漏）
    missing = [c for c in _SELFTEST_CASES if c not in out]
    assert not missing, (
        "⛔ selftest 没点名这些坏样本 %r ⇒ 它们可能已被删/被换成好样本：\n%s" % (missing, out[-900:]))


# ── ② ⭐⭐ `negation_precheck` 双向：坏的必须命中，干净的必须不命中 ──────────
_BAD_TEXT = "这段里写着：本项目**没有** ETF 数据源，**从不**消费该字段，⛔ 不合并。"
_CLEAN_TEXT = "本仓的 ETF 数据源有四条通路；该字段被下游分析消费；建议合并。"


def test_negation_precheck_finds_negations_in_a_bad_sample():
    r = _run(_NEGATION, "--text", _BAD_TEXT)
    out = _out(r, _NEGATION)
    assert r.returncode == 0, "⚠ 工具本身没跑起来（⛔ 别把这读成「没命中」）：\n%s" % out[-800:]
    n = re.search(r"命中\s*(\d+)\s*处", out)
    assert n and int(n.group(1)) > 0, (
        "⛔ 已知含否定词的样本【零命中】⇒ 预检失效了（或输出格式变了）：\n%s" % out[-800:])


def test_negation_precheck_stays_quiet_on_a_clean_sample():
    """⚠ **双向的另一半**：只断言「坏的会命中」是单向的 ——
    ⭐ 一个「永远报满屏」的实现也能通过，而那正是最贵的形态（**把噪声当信号** ⇒ 人会忽略它）。

    ⚠⚠ **我第一版这条写错了，记下来**：我按「命中 N 处」解析，而**零命中时工具打的是
    「零命中。」**（⛔ 不是「命中 0 处」）⇒ 断言拿到 `None` 而红。
    ⭐ 那是**我的仪器口径太窄**，⛔ 不是工具的问题。⇒ 两种格式都认，
    ⚠ 且**两种都不认时报错**（⛔ 不许把「解析不到」当成「0 命中」—— 那会把格式变化读成通过）。
    """
    r = _run(_NEGATION, "--text", _CLEAN_TEXT)
    out = _out(r, _NEGATION)
    assert r.returncode == 0, "⚠ 工具本身没跑起来：\n%s" % out[-800:]
    if "零命中" in out:
        return                      # ✅ 干净的样本 ⇒ 零命中（工具给的正是这个形态）
    n = re.search(r"命中\s*(\d+)\s*处", out)
    assert n, ("⛔ 输出格式变了：既没有「零命中」也没有「命中 N 处」"
               "⇒ ⛔ 别把这读成「0 命中」，那是把解析失败当成通过：\n%s" % out[-800:])
    assert int(n.group(1)) == 0, (
        "⛔ 干净样本被报了 %s 处命中 ⇒ 这个预检会把噪声当信号，人会开始忽略它" % n.group(1))


# ── ③ ⚠ 边界锁：本文件钉的那两个工具名必须真的是【测试会调】的 ─────────────
def test_this_file_really_invokes_the_tools_it_guards():
    """⚠ 防本文件自己退化成「读了名字但没跑」—— ⭐ 那正是它要治的那个病（规则写在文本里）。"""
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    assert "_run(_LEDGER_EDIT" in src and "_run(_NEGATION" in src, (
        "⛔ 本文件不再实际调用这两个工具 ⇒ 它变成了一条【只写在文本里的规则】")
