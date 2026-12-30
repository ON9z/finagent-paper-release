# -*- coding: utf-8 -*-
r"""账本【新增行】的首格必须是 id 形状 —— 守 `A86`（决定单 `DEC-2` 的④）。

## 缺陷（本仓已发生两次，条目自己记着）

`scripts/backlog_status.py::parse()` 只收首格匹配 `^#?[A-Z]?\d+$` 的行。
⇒ ⭐ **首格带后缀**（`#7-a` · `T10-b` · `A2′`）的行 **永远不进任何未收口清单**
—— 而被丢掉的看起来**完全正常**（同族 `A89` · `A98` · `W56`「隐形行」：
`A98` 逐字「12 条【真未收口】被解析器静默丢弃，从未出现在任何未收口清单里」）。

⇒ 本判据在 **pre-commit** 上拦：`docs/backlog-master-20260917.md` 里
**本次提交【新增】的行**，首格**恰好**是一个「id 带后缀」的形状 ⇒ 红。

## ⛔ 只拦「恰好」那个形状，⛔ 不拦别的

判据要求**整个首格**就是 `#7-a` / `T10-b` / `A2′` 这类「id + 后缀」的形状。
⭐ 为什么加「恰好」：否则 `| 2026-09-26 |` 这类**日期首格的数据表行**会被误判
⇒ 那是**一条常红**，会让所有人对红色脱敏。

## ⭐ 2026-10-06 修的两个「实现 ≠ 声明」（本闸自己声明的后果没被兑现）

### ① 面 ≠ 类：**存量行被改内容**时也出 `+` 行，而那不是「新增行」

`.githooks/pre-commit:694` 逐字声明本闸的作用域与后果：
`SCOPE: ADDED LINES ONLY (per A86's own design) => zero false positives on existing rows.`
⚠ 但旧实现取的是 `git diff --cached -U0` 的**全部 `+` 行** ⇒ 一条**存量行**只要被
**追加内容**（git 记成 `-`/`+` 一对），就会进判据。

**实测（2026-10-06，本闸在真提交上红了一次）**：`| P1-4 |` 在 `HEAD` 版账本里出现
**1 次**、在索引里也出现 **1 次**，首格逐字未动 —— 只是**内容被 append** 了
（1432 → 2629 字）⇒ 旧实现把它当「新增行」，判红，而它**是存量行**。
⭐ 这正是**声明里说不该发生的那件事**（`zero false positives on existing rows`）。

⇒ 修法：只取**首格在 `HEAD` 版账本里没有出现过**的行。

### ② `\d+-\w+` 这个分支同时命中**两位数字的日期**首格

旧正则的 `#?\d+-\w+` 里，`08-25`（`\d+`=`08`、`-`、`\w+`=`25`）**整体**匹配 ⇒ 判红；
而 `2026-09-26` 因**四位数年份**退不出 `\w+` 才侥幸躲过。⚠ 即本文件上面那句
「日期首格的数据表行 ⇒ 不许误判」**只对四位年份成立**（准则 18：照见过的那一次
失败造的守卫，只在那个方向上有效）。
**实测**：账本 `:1568-1570` 就是三行 `| 08-25 |` / `| 09-21 |` / `| 09-22 |` 的
**事故注释表**数据行 —— 真数据行，⛔ 不是 id。
⇒ 修法：裸 `\d+-\d+` 不再算 id；`#7-a`（带 `#`）与 `7-a`（后缀以字母/下划线开头）仍然算。

## ⛔ 我**没有**实现 `A86` 规格里的「也拦重号」那一半，理由写在这里

`A86` 原文要求「双向（既拦形状非法、**也拦重号**）」。⚠ 但本仓**已文档化**：
`parse()` 的 uid 段逐字记着「**44 个 id 重号（涉 138 条）**」⇒ 重号**是已知且被接受的状态**
⇒ 拦它 = 立刻常红。⇒ ⭐ 本判据**只做形状那一半**，并把这条裁定写进格内。

⚠ **本笔两处修都在这条裁定之内**：① ② 都不改变「拦什么形状」，只让**作用域**回到
`ADDED LINES ONLY`、让**日期排除**在两个数位宽度上都成立。⇒ **不移动任何计数**
（`parse()` 的输出逐字不变；`DECISIONS.md:14` 的 P4 判定选的是 **(B) 只改会移动计数的那条
并事先量 delta** ⇒ 本条**不在 (B) 的管辖内**）。

## 为什么挂在 pre-commit（而不是只做测试）

`A86` 给的全机制形状就是「**只看新增行**」⇒ 挂在提交闸上**当场**拦住，
而纯测试要等有人跑全量才会红（本仓准则：**闸要在伤害发生的那一刻响**）。

⚠ 本判据在**没有暂存差异**时（例如 `pytest tests/` 全量跑）**跳过**，
并由 `test_predicate_rejects_known_bad_shapes` **喂靶**证明它**不是恒绿**（准则 10）。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_LEDGER = "docs/backlog-master-20260917.md"
sys.path.insert(0, str(_ROOT / "scripts"))

import backlog_status as BS  # noqa: E402

# 首格【恰好】是一个带后缀的 id 形状 ⇒ parse() 必丢。
# ⚠ `\d+-\d+`（如 `08-25`）**刻意排除**：那是日期，不是 id（见上面 ② 的实测）。
_MALFORMED_FIRST_CELL = re.compile(
    r"^\|\s*\*{0,2}(#\d+-\w+|\d+-[A-Za-z_]\w*|[A-Z]\d+-\w+|[A-Z]?\d+[′'’])\*{0,2}\s*\|"
)


def _first_cell(line: str) -> str:
    """与 `parse()` **同一把尺子**取首格（⛔ 不另写一份切分逻辑）。"""
    cells = BS._cells(line)
    return cells[0] if cells else ""


def _head_first_cells() -> set[str] | None:
    """`HEAD` 版账本里出现过的首格集合。

    `None` = **读不到**（例如仓里还没有 HEAD，或账本尚未入库）⇒ 调用方按
    「**全部都是新增**」处理 —— ⭐ 那是**保守**方向：无 HEAD 时每一行按定义都是新增。
    """
    r = subprocess.run(["git", "show", f"HEAD:{_LEDGER}"],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None
    return {_first_cell(l) for l in (r.stdout or "").splitlines()
            if l.startswith("|")}


def _new_rows(plus_lines: list[str], head_cells: set[str] | None) -> list[str]:
    """纯函数：从 `+` 行里挑出**首格在 HEAD 里没出现过**的（= 真新增行）。

    ⚠ 已知边界：若一条**真新增**行**重用了**一个已在 HEAD 里的后缀 id，它会被跳过 ——
    那属 `A86` **刻意未实现**的「重号」那一半（见模块 docstring），⛔ 不是本条的洞。
    """
    if head_cells is None:
        return list(plus_lines)
    return [l for l in plus_lines if _first_cell(l) not in head_cells]


def _added_ledger_lines() -> list[str]:
    """本次【真正新增】的账本行（⛔ 见上面 ① —— 不是 diff 里的全部 `+` 行）。"""
    r = subprocess.run(["git", "diff", "--cached", "-U0", "--", _LEDGER],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    plus = [l[1:] for l in (r.stdout or "").splitlines()
            if l.startswith("+") and not l.startswith("+++")]
    return _new_rows(plus, _head_first_cells())


def test_new_ledger_rows_have_id_shaped_first_cell():
    lines = _added_ledger_lines()
    if not lines:
        pytest.skip("本次没有暂存对账本的新增行 ⇒ 本判据不适用"
                    "（⚠ 已由 test_predicate_rejects_known_bad_shapes 喂靶证明非恒绿）")
    bad = [l for l in lines if _MALFORMED_FIRST_CELL.match(l)]
    assert not bad, (
        "⛔ 新增的账本行首格是【带后缀的 id 形状】⇒ `parse()` 的 "
        "`^#?[A-Z]?\\d+$` **收不到它** ⇒ 这行**永远不进任何未收口清单**，"
        "而被丢掉的看起来完全正常（本仓已发生两次：`#7-a` / `T10-b`）。\n"
        "  前几行：\n    " + "\n    ".join(x[:120] for x in bad[:5]) + "\n"
        "  ⇒ 修法：改成 `^#?[A-Z]?\\d+$` 能收的形状（后缀去掉、或另起一行登记）。")
    # ⭐ 下界断言（准则：数出来的闸必须断言下界，否则塌到 0 也全绿）
    assert lines, "⛔ 判据的输入塌成了 0 行 ⇒ 本条会永远绿（分母已消失）"


# ─────────────────────────── 喂靶：证明判据不是恒绿（准则 10） ───────────────────────────

BAD_SHAPES = [
    "| #7-a | x | y |",            # 用户自己踩过的第一次
    "| **T10-b** | x | y |",       # 第二次
    "| A2′ | x | y |",             # A98 里的那一类（撇号后缀）
    "| D1' | x | y |",             # 直引号变体
    "| 7-a | x | y |",             # 裸数字 + 字母后缀（无 #）
]
GOOD_SHAPES = [
    "| **A21** | x | y |",         # 正常条目
    "| 125 | x | y |",             # 裸数字 id
    "| **W36** | x | y |",         # 正常 W 条目
    "| 2026-09-26 | 数据 | 表行 |",  # ⭐ 日期首格的普通数据表行 —— ⛔ 不许误判
    "| 08-25 | （事故注释） | 表行 |",  # ⭐ 实测在账本 :1568 —— 两位数字日期，⛔ 不许误判
    "| 09-21 | 378ba53 | 表行 |",    # ⭐ 实测在账本 :1569 —— 同上
    "| `macro_data` 从不消费 | … |",  # W56 记的那类散文首格 —— ⛔ 不许误判
    "| id | 描述 | 状态 |",         # 表头
]


def test_predicate_rejects_known_bad_shapes():
    """⭐ 双向：坏形状必须命中，**好形状一个都不许命中**（⛔ 防常红）。"""
    for s in BAD_SHAPES:
        assert _MALFORMED_FIRST_CELL.match(s), "⛔ 判据对已知坏形状 %r 失明" % s
    for s in GOOD_SHAPES:
        assert not _MALFORMED_FIRST_CELL.match(s), "⛔ 判据对 %r 误报（会造成常红）" % s


# ──────────────── 喂靶 ②：证明「只取真新增」这道过滤器真的在起作用（准则 10） ────────────────

def test_new_rows_filter_drops_modified_existing_rows():
    """⭐ 2026-10-06 那一伤的**回归锁**：存量行被改内容 ⇒ ⛔ 不算新增行。"""
    head = {"P1-4", "A21"}
    plus = [
        "| P1-4 | **tqsdk 09-29 到期** | （内容被 append 过） |",   # 存量行被改 ⇒ 跳过
        "| P9-9 | 全新一行 | x |",                                  # 真新增 ⇒ 保留
    ]
    got = _new_rows(plus, head)
    assert got == [plus[1]], "⛔ 存量行没被滤掉（正是 2026-10-06 的那次假红）"
    assert _MALFORMED_FIRST_CELL.match(got[0]), "⛔ 真新增的坏形状没被抓到"
    # ⭐ 反喂靶：head=None 时它必须【又】把存量行算进来 ⇒ 证明上面那条不是恒真
    assert len(_new_rows(plus, None)) == 2
    # ⭐ 反喂靶：把 P1-4 从 head 里拿掉 ⇒ 它必须被判红 ⇒ 证明过滤器按【首格】判、不按别的
    assert _new_rows(plus, {"A21"}) == plus


def test_predicate_is_not_vacuous_without_a_diff():
    """⭐ 入口条件守卫（准则 10）：**没有暂存差异时它也会红吗？**

    本条证明：判据主体（正则）**与暂存差异无关**，所以在「无差异 ⇒ skip」的路径上，
    它**不是**因为「跑了但没东西可查」而绿 —— 已由上面的喂靶独立证明有效。
    """
    assert _MALFORMED_FIRST_CELL.match(BAD_SHAPES[0]), (
        "⛔ 判据在无差异场景下也无法独立自证 ⇒ 那条 skip 会掩盖它坏掉")


# ═══════════════ A177 (c)(d)：同节撞号 ⇒ 红，除非是「追加行」 ═══════════════
#
# ## 用户 2026-11-05 裁决（逐字）
# 「追加行 = 描述首词 ∈ 固定白名单；⛔ 禁止按时间戳判追加行。」
#
# ## 白名单的字，取自账本 `A177` 自己那一格（⛔ 不是我创的）
# `A177` (c) 逐字：「同节内同号只允许『追加行』一种形态，**描述须以「追加/复核/回执」
# 类字样开头**」⇒ 白名单 = 这三个词。准则 19：先读对象自己声明的规矩再下断言。
#
# ## ⚠ 一条实测的反例，写在这里以免下一个人以为「存量都符合」
# （2026-11-08 03:0x 实测，`bs.parse()` + 原始表格行全格打印）
# 账本现存 **5 个同节重号组 / 10 条**，全部 ten 行的 `desc`（第 2 格）首词是
# `🔴🔴` / `*（P0-1` / `researcher` / `:811` / `DSR` / `factor_backtester.py:150` /
# `migrate_357_bridge.py:147` / `三分映射已在` / `换成派生` / `⚠` ——
# **一个都不是** 追加/复核/回执；且这 10 行的**全部格子**里以这三个词开头的 = **0 格**。
# ⇒ `A177` (c) 那句「今天 5 例全部符合 ⇒ 存量需改 = 0 例」**在它自己给的判据下不成立**。
# ⇒ 本闸只能作用在**新增行**（`ADDED LINES ONLY` 的原有作用域）⇒ 存量仍不动（0 例），
#    但这 5 例**不能拿来当正控** —— 正控在下面 `BAD_SHAPES`/`APPEND_SHAPES` 里自造。
#
# ## 判「新增」还是「改内容」的口径：同一个 hunk 里出现过【首格相同】的 `-` 行 ⇒ 改内容
# 这正是 2026-10-06 那一伤（存量行被 append ⇒ 出 `+` 行 ⇒ 旧实现误判成新增）的同一件事。
# ⚠ 用 hunk 而不是「首格在 HEAD 里没有」：后者**恰好会把真新增的重号行滤掉**
# （本文件 `_new_rows` 的 docstring 已自认这个边界）⇒ ⛔ 重号闸不能建在那个过滤器之上。

_APPEND_DESC_PREFIXES = BS.APPEND_ROW_DESC_PREFIXES   # ⭐ 唯一来源在 `backlog_status`（⛔ 不抄一份）
_ID_SHAPED = re.compile(r"^#?[A-Z]?\d+$")          # 与 parse() 同一把尺子（:518）
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _id_of(line: str) -> str:
    cells = BS._cells(line)
    return BS._clean(cells[0]) if cells else ""


def _desc_is_append(line: str) -> bool:
    cells = BS._cells(line)
    return len(cells) >= 2 and BS._clean(cells[1]).startswith(_APPEND_DESC_PREFIXES)


def _sections_of(text: str) -> list[str | None]:
    """每一行属于哪一节 —— 与 `parse()` 的重置规则逐条相同（`## 🚧` / `## ` / `### `）。"""
    out: list[str | None] = []
    cur: str | None = None
    for s in text.splitlines():
        s = s.rstrip()
        if s.startswith("## 🚧 活动挂起项"):
            cur = "🚧 活动挂起项"
        elif s.startswith("## ") and not s.startswith("## 🚧"):
            cur = BS._clean(s[3:])
        elif s.startswith("### "):
            cur = BS._clean(s[4:])
        out.append(cur)
    return out


def _keys_by_section(text: str) -> dict[tuple[str | None, str], int]:
    """(节, id) ⇒ 出现次数。只收 `parse()` 会收的行（同一把尺子）。"""
    lines = text.splitlines()
    secs = _sections_of(text)
    cnt: dict[tuple[str | None, str], int] = {}
    for ln, sec in zip(lines, secs):
        if not ln.startswith("|"):
            continue
        cells = BS._cells(ln)
        if not cells or BS._is_sep(cells):
            continue
        _id = BS._clean(cells[0])
        if not _ID_SHAPED.match(_id):
            continue
        cnt[(sec, _id)] = cnt.get((sec, _id), 0) + 1
    return cnt


def _added_with_pos(diff_text: str) -> list[tuple[int, str]]:
    """从 `-U0` 差异里取**真新增**行 + 它在新文件里的行号（1 起）。

    「改内容」的判据 = 同一个 hunk 里出现过**首格相同**的 `-` 行 ⇒ 跳过。
    """
    out: list[tuple[int, str]] = []
    buf: list[tuple[int, str]] = []      # 本 hunk 的 `+` 行，hunk 结束时才定夺
    cur_new, minus_ids = 0, set()

    def _flush() -> None:
        for ln, txt in buf:
            if _id_of(txt) not in minus_ids:   # 同 hunk 有同首格的 `-` ⇒ 改内容，不是新增
                out.append((ln, txt))

    for raw in diff_text.splitlines():
        m = _HUNK.match(raw)
        if m:
            _flush()
            buf = []
            cur_new, minus_ids = int(m.group(1)), set()
            continue
        if raw.startswith("+++") or raw.startswith("---"):
            continue
        if raw.startswith("-"):
            minus_ids.add(_id_of(raw[1:]))
            continue
        if raw.startswith("+"):
            buf.append((cur_new, raw[1:]))
            cur_new += 1
    _flush()
    return out


def duplicate_id_violations(diff_text: str, head_text: str,
                            index_text: str) -> list[tuple[int, str, str, str]]:
    """纯函数：本笔**新增**的行里，同节撞号且不是追加行的。

    返回 `[(新文件行号, 节, id, 描述原文)]`；空列表 = 无违规。
    """
    head_cnt = _keys_by_section(head_text)
    secs = _sections_of(index_text)
    bad: list[tuple[int, str, str, str]] = []
    for lineno, line in _added_with_pos(diff_text):
        _id = _id_of(line)
        if not _ID_SHAPED.match(_id):
            continue                      # 形状那一半由 `_MALFORMED_FIRST_CELL` 管
        if not 0 < lineno <= len(secs):
            continue
        sec = secs[lineno - 1]
        if (sec, _id) not in head_cnt:    # 同节新号 ⇒ 不是撞号
            continue
        if not _desc_is_append(line):
            cells = BS._cells(line)
            bad.append((lineno, sec or "", _id,
                        BS._clean(cells[1]) if len(cells) > 1 else ""))
    return bad


def _git_show(ref: str) -> str:
    r = subprocess.run(["git", "show", ref], cwd=str(_ROOT),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.stdout if r.returncode == 0 else ""


def _staged_ledger_diff() -> str:
    r = subprocess.run(["git", "diff", "--cached", "-U0", "--", _LEDGER],
                       cwd=str(_ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout or ""


def test_staged_ledger_has_no_unmarked_duplicate_id():
    """⭐ 真闸：本笔新增的账本行，若**同节撞号**且描述不以 追加/复核/回执 开头 ⇒ 红。"""
    diff = _staged_ledger_diff()
    if not diff.strip():
        pytest.skip("本次没有暂存账本差异 ⇒ 本判据不适用"
                    "（⚠ 已由 test_duplicate_id_predicate_is_not_vacuous 喂靶证明非恒绿）")
    bad = duplicate_id_violations(diff, _git_show(f"HEAD:{_LEDGER}"),
                                  _git_show(f":{_LEDGER}"))
    assert not bad, (
        "⛔ 新增行与【同一节】里已有的 id 撞号，而描述不以 追加/复核/回执 开头"
        "（用户 2026-11-05 裁决）⇒ 这不是「追加行」，是一条会被 `parse()` 与原文条目"
        "混在一起、却没有任何标记的重号行。\n  " +
        "\n  ".join("行 %d · 节[%s] · id=%s · 描述=%s" % b for b in bad[:5]) +
        "\n  ⇒ 修法：① 换个 id；或 ② 描述以「追加：」「复核：」「回执：」开头。")


def test_duplicate_id_predicate_is_not_vacuous():
    """⭐ 双向喂靶：撞号必须红，追加行/跨节/改内容必须绿（⛔ 防常红，准则 10）。"""
    head = ("### S\n"
            "| ID | 项 | 状态 |\n"
            "| --- | --- | --- |\n"
            "| **A177** | 原有条目 | ✅ |\n")

    def _idx(extra: str, sec2: str = "") -> str:
        return head + sec2 + extra

    # ① 真撞号、描述是散文 ⇒ 必须红（这条形状就是账本里那 5 例的真实形状）
    dup = "| **A177** | researcher CLI 写裸 rejected | ✅ |\n"
    d1 = "@@ -4,0 +5,1 @@\n+" + dup
    v = duplicate_id_violations(d1, head, _idx(dup))
    assert len(v) == 1 and v[0][2] == "A177", "⛔ 同节撞号没被抓到：%r" % (v,)

    # ② 同一撞号，但描述以「追加：」开头 ⇒ 必须绿
    app = "| **A177** | 追加：复核结论同前 | ✅ |\n"
    assert duplicate_id_violations("@@ -4,0 +5,1 @@\n+" + app, head, _idx(app)) == []

    # ③ 同号但在**另一节** ⇒ 必须绿（`A177` (b) 跨节复用豁免）
    xsec = "| **A177** | 另一节的独立条目 | ✅ |\n"
    idx3 = _idx(xsec, sec2="### S2\n")
    assert duplicate_id_violations("@@ -6,0 +6,1 @@\n+" + xsec, head, idx3) == []

    # ④ 存量行被改内容（同 hunk 有 `-` 且首格相同）⇒ 必须绿（2026-10-06 那一伤）
    d4 = ("@@ -4,1 +4,1 @@\n"
          "-| **A177** | 原有条目 | ✅ |\n"
          "+| **A177** | 原有条目 + 追加了一大段 | ✅ |\n")
    assert duplicate_id_violations(d4, head, head) == []

    # ⑤ 同节**新号** ⇒ 必须绿
    new = "| **A178** | 全新条目 | ⏳ |\n"
    assert duplicate_id_violations("@@ -4,0 +5,1 @@\n+" + new, head, _idx(new)) == []

    # ⑥ 反喂靶：证明 ② 的绿不是因为「所有行都绿」—— 把词换成 ⚠ 必须又变红
    warn = "| **A177** | ⚠ 2026-09-22 当晚已答掉 | ✅ |\n"
    assert len(duplicate_id_violations("@@ -4,0 +5,1 @@\n+" + warn, head,
                                       _idx(warn))) == 1


def test_real_ledger_duplicate_row_fires():
    """⭐ 用**账本自己那一条真实的同节重号行**喂靶（⛔ 不是自造 fixture）。

    这一条同时是 `A177` (c)「今天 5 例全部符合」的反证：把 09-19 那半张追加表里的
    真行原样插一遍 ⇒ 判据**红**（因为它的描述首词是 `` `:811` `` / `DSR` / … 而不是
    追加/复核/回执）；只有把描述换成「追加：…」才绿。
    """
    text = (_ROOT / _LEDGER).read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    ln, real = 0, ""
    for i, l in enumerate(lines):
        if l.startswith("| **7** |") and ":811" in l:
            ln, real = i + 1, l          # 1 起
            break
    if not ln:
        pytest.skip("账本里没有那条实测重号行 `| **7** | …:811…` ⇒ 本控的锚点"
                    "依赖本仓数据，⛔ 不是判据失效（判据已由 test_duplicate_id_predicate_is_not_vacuous 独立喂靶）")

    idx = "\n".join(lines[:ln] + [real] + lines[ln:]) + "\n"
    v = duplicate_id_violations("@@ -%d,0 +%d,1 @@\n+%s" % (ln, ln + 1, real),
                                text, idx)
    assert len(v) == 1 and v[0][2] == "7", (
        "⛔ 判据对账本**真实的**同节重号行失明：%r" % (v,))

    # 反喂靶：同一条真行，只把描述换成「追加：」⇒ 必须绿
    cells = BS._cells(real)
    app = "| %s | 追加：复核结论同前 | %s |" % (cells[0], cells[-1])
    idx2 = "\n".join(lines[:ln] + [app] + lines[ln:]) + "\n"
    assert duplicate_id_violations("@@ -%d,0 +%d,1 @@\n+%s" % (ln, ln + 1, app),
                                   text, idx2) == []
