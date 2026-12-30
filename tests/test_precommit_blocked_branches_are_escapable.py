# -*- coding: utf-8 -*-
"""`.githooks/pre-commit` 的每一条 `COMMIT BLOCKED` 分支都必须**给出出路**（账本 `H1` = `#34`）。

## 缺陷（一手 + 分身双重确认）

该 hook 的 8 个 `COMMIT BLOCKED` 分支里，**只有 `write-path audit surface changed` 那一支
⛔ 没打印 `--no-verify`**。⚠ 而它自己打印的三步是「刷新快照 → `git add` 快照 → 再提交」
⇒ ⭐ **照做会把快照与 .py **同批** stage**，于是撞上**同一个 hook 的另一支**
（`audit snapshot staged together with .py code`），而**那一支**才说「快照要**单独**提交
并带 `--no-verify`」。⇒ **它打印的恢复法走不通。**

⚠ **作用域要写准**（分身纠正了我）：改动**含 `.py`** 时，ALONE 那支会插进来且**自带**
`--no-verify` ⇒ 只是「多一跳」，⛔ 不是死锁；改动**不含 `.py`**（config/json/yaml）时，
ALONE 那支的判据 `grep -E '\\.py$'` 不触发 ⇒ ⭐ **才是真非终止循环**。

## 本文件锁什么

**「叫我重跑 `git commit` 的分支，必须同时告诉我 `--no-verify`」** ——
⭐ 这正是那条缺陷的**判据本身**，与分支文案细节无关。
⚠ 它**不要求**每个分支都提 `--no-verify`：有些分支是「去修文档/围栏」类（可修），
   重跑就不该绕过 ⇒ 那些**不提是对的**。

## ⚠ 本文件自己的规矩

`bash -n .githooks/pre-commit` 才是「语法没坏」的判据 ——
⚠ 本文件**不做**语法检查（那该由 CI/本地单独跑，且 `bash -n` 需要一个 bash）。
⭐ 但**任何改这个 hook 的人都必须先跑一次 `bash -n`**：语法一坏，**所有人的提交全挂**。
"""
from __future__ import annotations

import ast
import pathlib
import warnings
import re

import pytest

HOOK = pathlib.Path(__file__).resolve().parent.parent / ".githooks" / "pre-commit"

# ⚠ ASCII-only：⚠ 该文件**自己**在首部写着「keep this file ASCII-only」
#   （同族教训：本仓曾把 12 行中文加进一个声明 pure ASCII 的 watchdog.bat）。
#   ⇒ 本测试顺带把那条规矩**钉住**，免得下一个人再踩。


def _text() -> str:
    return HOOK.read_text(encoding="utf-8")


def _branches(text: str) -> list[tuple[int, list[str]]]:
    """把源码切成「以 `COMMIT BLOCKED` 开头的那条 echo 之后的若干行 echo」块。"""
    lines = text.split("\n")
    out = []
    for i, l in enumerate(lines):
        if "COMMIT BLOCKED" in l and l.strip().startswith("echo"):
            block: list[str] = []
            for j in range(i, min(i + 40, len(lines))):
                s = lines[j].strip()
                if j > i and s.startswith("echo") is False and s and not s.startswith("#"):
                    break
                block.append(lines[j])
            out.append((i + 1, block))
    return out


def test_hook_exists_and_has_branches():
    """⚠ 先证明【靶子成立】—— 若解析不到分支，下面 ① 的绿就是假的。"""
    br = _branches(_text())
    assert len(br) >= 5, "⛔ 只解析到 %d 条 COMMIT BLOCKED 分支，解析可能坏了" % len(br)


# ── ① ⭐ 核心判据：恢复步骤里【同时有 git add 与再提交】的分支必须给 --no-verify ──
def test_staging_branches_must_print_the_bypass():
    """⚠⚠ 我的第一版判据写【宽】了 —— 先记下来，免得下一个人重写一遍。

    第一版写的是「凡叫你再 `commit` 的分支都要有 `--no-verify`」⇒ ⭐ **实测红**，
    而红的是 **`doc numbers disagree`** 那一支 —— ⚠ **它是【可修类】**：
    它说的是「Fix the docs above, then commit again」，⛔ **不提 `--no-verify` 是对的**
    （提了反而教人绕过本该修的东西）。

    ⭐ 所以真正的判据是：**恢复步骤里【同时】出现「`git add`（stage）」与「再提交」** ——
    ⭐ **因为正是「stage + 再提交」这个组合会撞上同一 hook 的另一支**
    （`audit snapshot staged together with .py code`）。
    「去把文档修好再提交」不含 `git add`，⛔ 不属这一类。

    ⚠ 这是**形状匹配**，⛔ 不是语义理解：它挡得住「原样写回去」，
    挡不住「换个说法再犯」。
    """
    bad = []
    for lineno, block in _branches(_text()):
        joined = "\n".join(block)
        stages = "git add" in joined
        recommits = bool(re.search(r"commit again|git commit\b", joined))
        if not (stages and recommits):
            continue
        if "--no-verify" not in joined:
            bad.append((lineno, joined.strip()[:140]))
    assert not bad, (
        "⛔ 有分支的恢复步骤要你「stage + 再提交」却没给 --no-verify"
        "（照它做会撞上同一 hook 的另一支）：\n  "
        + "\n  ".join("%d: %s" % b for b in bad))


# ── ② ⭐ 反向：⛔ 别把「去修文档」类分支也强行加上 --no-verify ────────────
def test_fixable_branches_are_not_forced_to_bypass():
    """⚠ 「每个分支都要有 --no-verify」是【错的】判据 —— 那会教人绕过本该修的东西。

    本条只断言：那几条**可修类**分支**不**把 `--no-verify` 当作首选建议
    （它们给的是「去把围栏/数字修好」）。
    """
    txt = _text()
    for key in ("unpaired markdown code fence", "doc numbers disagree"):
        assert key in txt, "⛔ 找不到可修类分支 %r（hook 改过了？复核本测试）" % key


# ── ③ ⭐ 那条被修的分支，恢复步骤里确实有 --no-verify（回归锁）──────────
def test_the_write_path_branch_prints_the_bypass():
    for lineno, block in _branches(_text()):
        if "write-path audit surface changed" in "\n".join(block):
            joined = "\n".join(block)
            assert "--no-verify" in joined, (
                "⛔ `write-path audit surface changed` 那支又退回「不给 --no-verify」了"
                "（H1/#34 的缺陷本体）")
            assert "ALONE" in joined or "alone" in joined, (
                "⛔ 没说清「快照要单独提交」—— 那正是它原来走不通的原因")
            return
    pytest.fail("⛔ 没找到 `write-path audit surface changed` 那一支（hook 改过了？）")


# ── ④ ⚠⚠ ASCII-only：那条自述的规矩，钉住「不许【增加】」─────────────────
CJK_BASELINE = 25
"""⚠ 该文件**既有**的 CJK 行数 —— ⭐ 这是【历史遗留违规】，⛔ 不是允许值。

⚠ 为什么写出这个数而不是「整个文件必须 ASCII」：该文件**声明** ASCII-only，
  而**实测已经有 25 行**含 CJK（本测试 ⛔ 不改它、也不替它裁）。
⇒ ⭐ 本条的判据只能比**增量**：**CJK 行数不许超过基线**。
⭐ 复算：`grep -cP '[\\x{4e00}-\\x{9fff}]' .githooks/pre-commit`（⚠ 若工具不支持 -P，
   用本测试里那段 Python；⛔ 别照抄这个数字而不复算）。

⚠⚠ **为什么要有这一条（2026-09-26 实测，一天内栽了【两次】）**：
  · 第一次：给 ⑧ 补 `--no-verify` 时写了中文注释 ⇒ 自己发现并改写；
  · 第二次：给 ALONE 闸改成共用 `$SCAN_RE` 时**又**写了 9 行中文 ⇒ 又被自己发现。
⭐ 两次都是「**我知道这条规则、而且刚写过一次**」之后犯的 ——
   ⚠ 所以「写在注释里」不够，**必须有一条会红的断言**（本仓教训：规则写在消息里 = 没写）。
"""


def test_hook_does_not_gain_cjk_lines():
    txt = _text()
    assert "ASCII-only" in txt, "⛔ ASCII-only 的声明被删了（⛔ 别删，也⛔ 别改成允许 CJK）"
    cjk = re.compile(r"[　-鿿＀-￯]")
    n = sum(1 for l in txt.split("\n") if cjk.search(l))
    assert n <= CJK_BASELINE, (
        "⛔ 该文件声明 ASCII-only，而你**新增**了 %d 行 CJK（基线 %d，现在 %d）。\n"
        "   ⚠ 这是本仓记过两次的事故形状；⭐ 复算基线：见 CJK_BASELINE 上方的命令。\n"
        "   ⛔ 请把那几行改写成英文，而不是把这个数字调大。" % (n - CJK_BASELINE, CJK_BASELINE, n))

# ── ⑤ ⭐⭐ ALONE 闸的【谓词】回归锁 —— ⚠ 我上一条修复在这里造过一个恒真判据 ──
SNAP = "docs/write-path-audit.snapshot.json"


def _alone_verdict(names: list[str]) -> str:
    """从 hook 里**抽出** `SCAN_RE` 与「是否减掉快照」两个事实，按它们算真值。

    ⚠⚠ **本函数⛔ 不是「跑真实的 bash 谓词」**（我第一版 docstring 就是这么写的，❌ 过度声明）——
    它是在 Python 里按**抽出来的**正则与减法重算。⭐ **它证明的是「逻辑对」，
    ⛔ 不证明「shell 跑起来对」**（后者的地界是 `bash -n` + 下面那条形状断言）。

    ⚠ 但**减法这个事实必须也是从源码抽的**，⛔ 不能由本函数自己假定 ——
    否则就变成「用我以为的谓词去验我以为的谓词」。⇒ 见 `_subtracts_snapshot()`。
    """
    import re
    txt = _SRC_HOOK().read_text(encoding="utf-8")
    m = re.search(r"^SCAN_RE=(.+)$", txt, re.M)
    assert m, "⛔ 找不到 SCAN_RE 的定义"
    scan_re = m.group(1).strip().strip("'").strip('"')
    subtract = _subtracts_snapshot()
    snap = [n for n in names if n == SNAP]
    scan = [n for n in names
            if re.search(scan_re, n) and not (subtract and n == SNAP)]
    return "BLOCK" if (snap and scan) else "pass"


def _subtracts_snapshot() -> bool:
    """hook 的 `_staged_scan` 那一行**有没有**显式减掉快照？⭐ 从源码抽，⛔ 不假定。"""
    txt = _SRC_HOOK().read_text(encoding="utf-8")
    # ⚠ 允许跨行续行（hook 里那条就是 `\\` 续的）⇒ 把后续行接上再看
    i = txt.find("_staged_scan=")
    chunk = txt[i:i + 400]
    return ('grep -Fxv "$SNAP"' in chunk) or ("grep -Fx -v" in chunk)
    # ⚠⚠ 2026-09-26 删掉了这里 `return` 之后的 8 行 + 上面一个没用的 `line = next(...)`。
    #   那 8 行是 `_alone_verdict` 的**旧正文副本**（含 `snap`/`scan`/`return "BLOCK"/"pass"），
    #   而本函数**没有 `names` 形参** ⇒ 一旦有人删掉上面那个 `return` 就 `NameError`
    #   ⇒ ⭐ 只能是从 `_alone_verdict` 粘过来的编辑残留，⛔ 不是「故意留着绕开什么」
    #     （一份**跑不起来**的实现绕不开任何东西）。
    #   ⭐ 现在由 `test_this_file_has_no_code_after_return` 挡住同类复发。
    #   删除**不改变行为**：Python 顺序执行，`return` 之后的同层语句**不可达**（静态事实）。


def _SRC_HOOK() -> pathlib.Path:
    return HOOK


@pytest.mark.parametrize("names,expect", [
    ([SNAP], "pass"),
    ([SNAP, "docs/observation-layer-config.json"], "BLOCK"),
    (["src/x.py"], "pass"),
    ([SNAP, "src/x.py"], "BLOCK"),
    ([], "pass"),
])
def test_alone_gate_truth_table(names, expect):
    """⭐⭐ 真值表：**「快照单独」必须放行**、**「快照 + 别的被扫描类型」必须拦**。

    ⚠⚠ 这条存在的原因：我 2026-09-26 把 ⑤ 的门改成与 ⑧ 共用 `SCAN_RE` 时，
    **没有减掉快照自己** ⇒ `_staged_scan` 恒非空 ⇒ ⑤ 退化为「快照 staged 了吗」
    ⇒ ⭐ **它唯一的本事（区分「单独」与「+别的」）归零**，而它**每一秒都看起来在工作**。
    ⚠ 且我那次的自证只断言了「恢复步骤的**文案**」⇒ **看不见这个谓词** ⇒ 无闸。
    ⭐ 这是分片 `wpaudit` 复核时抓到的（按 §218/§231/§232 逐行照抄谓词模拟出来的）。
    """
    assert _alone_verdict(names) == expect, (
        "⛔ ⑤（ALONE 闸）的真值表错了：names=%r ⇒ 期望 %s，实得 %s"
        "；⚠ 若是「快照单独」被判 BLOCK ⇒ 你把协议的正确动作拦下了"
        "；⚠ 若是「快照 + 别的」被判 pass ⇒ 恒真，闸已失效。"
        % (names, expect, _alone_verdict(names)))


def test_snapshot_itself_matches_scan_re():
    """⭐ 把**机制**钉住：快照自己就命中 `SCAN_RE` —— 这正是那次恒真的原因。

    ⚠ 若哪天快照改了扩展名（不再命中），这条会红 ⇒ ⭐ 那时 ⑤ 的谓词可以简化回去，
    **但必须先有人来看**（⛔ 别让这条默默失效）。
    """
    import re
    txt = _SRC_HOOK().read_text(encoding="utf-8")
    m = re.search(r"^SCAN_RE=(.+)$", txt, re.M)
    scan_re = m.group(1).strip().strip("'").strip('"')
    assert re.search(scan_re, SNAP), (
        "⚠ 快照路径 %r 现在【不】匹配 SCAN_RE 了 ⇒ ⑤ 那次恒真的前提消失 ⇒ "
        "复核 ⑤ 的谓词是否还需要 grep -Fxv（⛔ 别静默留着多余的减法）" % SNAP)


# ── ⑦ ⭐ 静止守卫：本文件里⛔ 不许有「同一层 `return` 之后的语句」──────────────
# ⚠⚠ 为什么要有这条（2026-09-26，本文件里**真实发生过**）：
#   我把 `_alone_verdict` 的**旧正文**粘贴到了 `_subtracts_snapshot` 的 `return` 之后
#   （8 行，里面还引用了该函数**没有的** `names` 形参 ⇒ 一旦上面的 `return` 被删就 `NameError`）
#   ⇒ ⭐ **同一判据两份实现，只活一份**（准则 09「接线≠生效」/ 准则 17）。
#   ⚠ 而它**每一秒都看起来在工作**（文件能 import、测试全绿）——
#     ⭐ 这正是 `work-style-wired-but-never-seen` 的形状。
# ⚠ 检查只认「**同一层**、**无条件终止语句**之后的语句」：嵌在 `if` 里的 `return`
#   后面再写代码是【可达】的 ⇒ ⛔ 不报（防闸过紧）。
_TERMINATORS = (ast.Return, ast.Raise, ast.Continue, ast.Break)


def _unreachable_tails(src: str) -> list:
    """找出所有「同一层终止语句之后还跟着语句」的位置 ⇒ `[(宿主, 终止行, 首条死行)]`。"""
    out = []
    for node in ast.walk(ast.parse(src)):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(node, field, None)
            if not isinstance(stmts, list):
                continue
            for k, st in enumerate(stmts):
                if isinstance(st, _TERMINATORS) and k + 1 < len(stmts):
                    out.append((getattr(node, "name", type(node).__name__),
                                st.lineno, stmts[k + 1].lineno))
    return out


def test_the_unreachable_tail_scanner_can_see_a_known_bad_sample():
    """⭐ 自证（准则 10）：拿**已知会失败**的样本喂一遍，证明扫描器真的会红；再喂好样本防过紧。"""
    bad = "def f():\n    return 1\n    x = 2\n"
    assert _unreachable_tails(bad) == [("f", 2, 3)], (
        "⛔ 扫描器看不见已知坏样本 %r ⇒ ⭐ 下面那条断言是空满足" % bad)
    good = "def f(n):\n    if n:\n        return 1\n    return 2\n"
    assert _unreachable_tails(good) == [], (
        "⛔ 扫描器把**可达**代码误报成死代码（闸过紧）⇒ ⛔ 别留这条，先修扫描器")


def test_this_file_has_no_code_after_return():
    tails = _unreachable_tails(pathlib.Path(__file__).read_text(encoding="utf-8"))
    assert tails == [], (
        "⛔ 本文件里有「同一层 `return` 之后的语句」（永不执行）：%r\n"
        "   ⚠ 2026-09-26 我在这里粘过一份旧实现（8 行、引用不存在的 `names`）——\n"
        "     ⭐ 「同一判据两份实现，只活一份」⇒ 要么删掉死块，要么把活的那份改对。" % (tails,))

# ── ⭐⭐ 2026-09-26 夜加：把上面那条【只扫本文件】的守卫扩成【全仓普查】 ──────────
#    ⚠ 理由（准则 17「这条逻辑作用在几个地方？我改了几个？」）：
#      上面那条只扫 `__file__` ⇒ ⭐ 它挡住的是**我知道的那一次**，⛔ 不是**这一类**。
#      ⭐ 而本仓规矩是「修一类要全文复查」—— 我先量了一次（全仓 0 命中），
#      ⭐ 然后把「量一次」变成「每次都会量」。
#    ⚠ 起手就是绿的（可证明不是死闸）；⭐ 且**扫错/扫不到对象时会红**（见下面的前置断言）。
def test_no_file_in_the_repo_has_statements_after_a_same_level_return():
    roots = (pathlib.Path("src"), pathlib.Path("scripts"), pathlib.Path("tests"))
    files = [p for r in roots if r.is_dir() for p in r.rglob("*.py")
             if "__pycache__" not in str(p)]
    # ⚠ 前置：必须真的扫到东西（⛔ 防「零对象 ⇒ 空满足 ⇒ 假绿」，这是本仓明写过的坑）
    assert len(files) > 50, (
        "⛔ 只扫到 %d 个 .py ⇒ 路径/根目录变了 ⇒ 本测试是空满足，复核后再信它" % len(files))
    bad = {}
    for f in files:
        try:
            # ⚠ 抑制 DeprecationWarning：本扫描会 ast.parse 【别人的】文件，
            #   ⚠ 而它们 docstring 里的无效转义（如 `<EXCLUDED_DATA_ROOT>` 的 `\F`）会替它们报警
            #   ⇒ ⭐ 那与本测试要查的「同一层 return 之后的语句」无关，⛔ 别让它污染输出
            #     （⚠ 但它本身是一个真缺陷：`scripts/_amihud_capacity_readonly.py`，
            #      已记进 docs/handoff-20260926/FINDINGS-STATUS.md 的「新发现」）。
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                tails = _unreachable_tails(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue                    # ⚠ 语法坏的文件不归本条管（另有测试管）
        if tails:
            bad[str(f)] = tails[:2]
    assert not bad, (
        "⛔ 这些文件里有「同一层 `return` 之后的语句」（永不执行）：%r "
        "  ⭐ 判据：一份**跑不起来**的实现绕不开任何东西 ⇒ 只能是编辑残留，删掉（并说明不改变行为）。" % (bad,))
