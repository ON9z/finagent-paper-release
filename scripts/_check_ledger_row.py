# -*- coding: utf-8 -*-
r"""写账本行【之前】的裸竖线检查 —— 一条可复用的机制。

## 为什么有它
`scripts/backlog_status.py` 的 `_cells(line)` = `line.strip("|").split("|")` —— **裸 `split`，不认 `\|` 转义**。
⇒ **内容里任何一个裸 `|`（含 `\|` 里的那个）都会重新分栏** ⇒ 该行的 `status = cells[-1]` 取到【行中间的碎片】。
⚠ 实测代价：2026-09-24 我**同一天坏了三次**（A68 的 `|r|` · A69 的 `grep -cE "frozen\|hung\|down"` 等），
   而 `work-style-cell-split-redefines-status-column` **早就有这条记忆**、账本 `A64` 那行还逐字写着那个坑。
   ⇒ ⭐ **"下次注意"已经失败三次 ⇒ 做成命令。**
⚠ 更坏的形态：碎片**恰好**就是真状态格 ⇒ **看起来对** ⇒ 比报错更危险（A69 就是这样）。

## ⚠⚠ 2026-09-26 修：原版的判据 `n != 4` 在**两个方向**都错（账本 `A100`，同侪先发现假红）

⚠ 原版把期望格数**写死在常量 `4`** 里，而**账本的表格有多种宽度** ——
⭐ 实测普查（2026-09-26，`docs/backlog-master-20260917.md`）：
   按行分布 `{2:137, 3:576, 4:356, 5:164, 7:50}` · 按**分隔行**（= 每张表的权威宽度）`{2:21, 3:76, 4:34, 5:6, 7:1}`
   ⇒ ⭐ **只有 356 / 1283 行是 4 格** ⇒ ⚠ **原版对约 72% 的行会【假红】**。

⭐⭐ **更坏的一半（原版没有意识到的）**：判据**只看格数**，而格数**可以恰好不变**。
⚠ 实测（同一轮）：
    · `| A | B | C | D |`     → n=4 ✅ 正常
    · `| A | B|C | D |`       → **n=4** ⇒ ⛔ **漏报**（内容里有一个裸 `|`，而格数没变！）
    · `| A | B | C |`（合法 3 格）→ n=3 ⇒ ⛔ **假红**
    · `| A | B|C | D |`（3 格 + 一个裸 `|`）→ **n=4** ⇒ ⛔ **漏报**
⇒ ⭐ 所以「靠数格数」**在结构上**分不开「4 个合法格」与「3 个格 + 1 个裸 `|`」。

## ⛔⛔ KNOWN LIMIT（⚠ 明写，别假装能抓）
**内容【中间】位置的裸 `|`，若它正好让格数保持不变，本工具【看不见】。**
⭐ 要判它需要**与已知正确的参照比对**（或做语义解析），⛔ 不是数格数能做到的。
⇒ ⭐ 本工具**只保证**：① 格数与**该行所属表的宽度**不符时出声 ② ⛔ 不把「判不了」说成「通过」。

## ⚠⚠ 第三态**必须被消费**（2026-09-26 补，⚠ 外部意见点出的一条我没想的）

⭐ 外部意见逐字：「**第三态必须强制传播、告警、阻断，否则会被上游当通过**」。

⚠ 本工具是**手动**的（⛔ 不在 `pre-commit` 里）⇒ ⭐ **它没有任何机制强制这一点** ——
⚠ 所以**这条写在这里就是它的全部执行力度**，⛔ 别指望工具自己能保证。
⇒ ⭐ **用的人要自己守**：⭐ 见 `rc = 2` ⇒ **当作「没检查过」**，⛔ 不是「没问题」
（⚠ 这与本仓最忌的那件事同类：**把判不了写成结论**）。

## 用法
    # ① 最准：让它从账本里的**分隔行**推宽度（⭐ 推荐）
    python -X utf8 scripts/_check_ledger_row.py <候选行.txt> --ledger docs/backlog-master-20260917.md --find "| **A100**"

    # ② 你自己知道那张表几列
    python -X utf8 scripts/_check_ledger_row.py <候选行.txt> --expect 3

    # ③ 都不给 ⇒ 它【报格数但不下判决】（⛔ 退出码 2，≠ 通过）
    python -X utf8 scripts/_check_ledger_row.py <候选行.txt>

退出码：**0 = 通过（宽度已核对）** · **1 = 与期望不符**（分清「多格」/「少格」）· **2 = 判不了**（⚠ ⛔ 不是通过）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backlog_status import _cells, _is_done, DONE_MARKS   # noqa: E402

EXIT_OK = 0
EXIT_MISMATCH = 1
#: ⚠ **「判不了」≠「通过」** —— 原版只有 0/1，于是「期望写死 4」这件事在 3 格行上被读成「报红」、
#: 在另一些行上被读成「通过」⭐ 两种都错。单列一个码，⛔ 不让它冒充任何一个。
EXIT_UNDECIDABLE = 2


def table_width_of(ledger_text: str, needle: str) -> int | None:
    """⭐ 从账本文本里推【该行所属表】的宽度（= 该行**上方最近的**分隔行 `|---|---|` 的格数）。

    ⚠ 为什么用**分隔行**而不是表头行：分隔行**只由 `-` `:` `|` 和空格组成** ⇒
    它可以被**无歧义地识别**（⭐ 而表头行是自由文本，认它要猜）。
    """
    lines = ledger_text.split("\n")
    idx = None
    for i, l in enumerate(lines):
        if needle and needle in l:
            idx = i
            break
    if idx is None:
        return None
    for j in range(idx - 1, -1, -1):
        s = lines[j].strip()
        if not s.startswith("|"):
            continue
        if set(s.replace("|", "").replace("-", "").replace(" ", "").replace(":", "")) == set():
            return len(_cells(lines[j]))
    return None


def check(text: str, expect: int | None = None, *, source: str = "") -> int:
    """⭐ 返回**三态**退出码（见模块 docstring 的 KNOWN LIMIT）。

    `expect=None` ⇒ ⭐ **不下判决**（返回 `EXIT_UNDECIDABLE`）——
    ⛔ 因为「我不知道那张表几列」**不是**「它没问题」（⚠ 本仓最忌把判不了写成通过）。
    """
    text = text.strip()
    if not text:
        print("⛔ 空输入 —— 这不是「通过」")
        return EXIT_MISMATCH
    cells = _cells(text)
    n = len(cells)
    where = f"（宽度来自 {source}）" if source else ""
    print(f"  格数 = {n}" + (f" · 期望 {expect}（{source}）" if expect is not None else f"（⚠ 未给期望宽度{where}）"))

    if expect is None:
        print("  ⚠ **判不了** —— 没给这张表的宽度（`--expect N` 或 `--ledger FILE --find <该行>）")
        print("     ⛔ 这【不是】通过；⭐ 下面只报出它看到的东西，供人工核对：")
        for i, c in enumerate(cells):
            print(f"    [{i}] {c[:70]!r}")
        st = cells[-1]
        print(f"     末格 = {st[:50]!r} · _is_done = {_is_done(st)}")
        return EXIT_UNDECIDABLE

    if n != expect:
        if n > expect:
            print(f"  ⛔ **多格**（{n} > {expect}）—— ⭐ 疑似内容里有裸 `|`（每次多一个）")
        else:
            print(f"  ⚠ **少格**（{n} < {expect}）—— ⚠ 这与「裸 `|`」**不是同一个缺陷**"
                  f"（裸 `|` 只会**多**格）；⭐ 这更可能是**漏写了一格**（⚠ 后果同样严重：状态格会取错）")
        for i, c in enumerate(cells):
            print(f"    [{i}] {c[:70]!r}")
        print("  ⇒ 若确是多格：把内容里的裸 `|` 换成 `·`（或 `/`）；"
              "⛔ 换成 `\\|` **不行** —— `_cells` 不认转义。")
        return EXIT_MISMATCH

    st = cells[-1]
    hit = [m for m in DONE_MARKS if m in st]
    print(f"  ✅ 通过（格数已与该表宽度核对）· status = {st[:50]!r}")
    print(f"     _is_done = {_is_done(st)}   误中 DONE_MARKS = {hit or '无'}")
    print("  ⚠ 提醒（KNOWN LIMIT）：内容**中间**的裸 `|` 若恰好保持格数，本工具看不见（见 docstring）。")
    return EXIT_OK


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="写账本行【之前】的裸竖线检查")
    ap.add_argument("row_file", nargs="?", help="候选行所在文件（⛔ 不给则读 stdin）")
    ap.add_argument("--expect", type=int, default=None, help="这张表的格数（⭐ 与 --ledger 二选一）")
    ap.add_argument("--ledger", default=None, help="账本文件：从它推该行的表宽度（⭐ 推荐）")
    ap.add_argument("--find", default=None, help="在 --ledger 里定位该行用的子串（如 '| **A100**'）")
    a = ap.parse_args(argv[1:])

    txt = Path(a.row_file).read_text(encoding="utf-8") if a.row_file else sys.stdin.read()

    expect, source = a.expect, ""
    if expect is None and a.ledger:
        # ⚠ `--find` 缺省时用候选行自己去找（⚠ 行首 40 字符）
        needle = a.find or txt.strip()[:40]
        try:
            w = table_width_of(Path(a.ledger).read_text(encoding="utf-8"), needle)
        except OSError as e:
            print(f"  ⚠ 读不到 ledger：{e}")
            w = None
        if w is None:
            print("  ⚠ **在 ledger 里找不到该行（或它上方没有分隔行）** —— 宽度推不出来")
        else:
            expect, source = w, f"{a.ledger} 的分隔行"
    return check(txt, expect, source=source)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
