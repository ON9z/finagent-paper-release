# -*- coding: utf-8 -*-
r"""账本 `W56` 的普查：**首格是【散文】而非 id 的表行有多少**（只读，⛔ 不改任何文件）。

## 为什么有它

`W56` 的判据①逐字：「普查**首格不以 id 形状开头的表行**有多少（按节分组）」。
⚠ 本行原文还标着「⛔ 未普查、不下结论」，且**未核**两件：**这类行有多少** · **是不是有意为之**。
⭐ 所以**本脚本只做①**（数出来），⛔ **不判②③**（该不该有编号 / 补还是降级）—— 那是人读的活。

## ⚠ 它必须排除什么（⛔ 否则会数出一堆假阳性）

| 要排除的 | 为什么 |
|---|---|
| 围栏代码块内的行 | ⚠ 本仓有判据说「命中 ≠ 代码存在」（`work-style-grep-hit-may-be-a-comment`） |
| 表格**分隔行** `\|---\|` | ⛔ 不是数据行 |
| 块引用 `>` / 列表 `-` 里的表格 | ⚠ 那不是 `parse()` 会扫的行 |
| **表头行**（首格恰是 `ID` / `id`） | ⚠ ⭐ 这是最容易被算成「散文首格」的一类 |

## ⭐ 自证（准则 10）

`--selftest` 喂**合成的已知好/坏样本**：坏样本（散文首格）**必须被捞出**、
好样本（id 首格 / 表头 / 分隔线 / 围栏内）**必须不被误报**。⚠ 不跑这一步，「0 条」与「扫描器坏了」不可区分。
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"

# id 形状：`12` · `#12` · `A12` · `W12` · `U12` · `T10` · `N1` …（⚠ 含 `#` 前缀与单字母前缀）
_ID = re.compile(r"^#?[A-Za-z]{0,2}\d+$")
_SEP = re.compile(r"^\|[\s:\-|]+\|$")
_HEADER_FIRST = {"id", "ID", "Id", "编号", "行", "#"}
# ⚠⚠ **必须先剥掉 markdown 强调**（2026-09-27，我第一版没剥 ⇒ **假阳性 870 条**）：
#   实测账本首格大量是 `**A12**`（加粗）与 `~~**A1**~~`（删除线）—— ⭐ **id 就在里面**；
#   ⛔ 而我的正则只认裸 `A12` ⇒ ⚠ 把**每一条 A 系列行**都算成了「散文首格」。
#   ⭐ 根因不是正则写错，是**我的「好样本」是【我自己想出来的】（裸 `A12`）**，
#     ⛔ 不是从真实语料里取的 ⇒ ⚠ 自证只证明了「对我想到的形状有效」。
#   ⭐ 这正是本仓那条「**差分测试只证明被喂到的那批输入**」的 **parser 版**。
_EMPH = re.compile(r"[*_~`'\"]+")


def _norm(first: str) -> str:
    """剥掉 markdown 强调与外层空白 —— ⭐ 判「是不是 id」要用【剥后的】那个值。"""
    return _EMPH.sub("", first).strip()


def _rows(text: str):
    """产出 `(行号, 首格, 是否在围栏内)` —— ⚠ 围栏要**成对**计。"""
    in_fence = False
    for i, ln in enumerate(text.splitlines(), 1):
        s = ln.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not s.startswith("|"):
            continue
        yield i, s, in_fence


def census(text: str) -> list[tuple[int, str]]:
    """返回 `(行号, 首格)` —— 即**首格不是 id 形状、也不是分隔线/表头**的表行。"""
    out = []
    for i, s, _ in _rows(text):
        if _SEP.match(s):
            continue
        first = s.split("|")[1].strip() if s.count("|") >= 2 else ""
        n = _norm(first)          # ⚠⚠ 判形状要用【剥掉强调后】的值 —— 见 `_norm` 上方那段
        if n in _HEADER_FIRST:
            continue
        if _ID.match(n):
            continue
        out.append((i, first[:60]))
    return out


_BAD = """
## 某节
| 表头 | b |
|---|---|
| macro_data 那行叙述 | 2 |
| A12 | 24 |
"""
_GOOD = """
## 某节
| ID | b |
|---|---|
| A12 | 24 |
| W5 | 6 |
| **A12** | 24 |
| ~~**A1**~~ | 已闭 |
| **1** | 24 |
| `A7` | 24 |
| **W39** | 24 |
```
| 这段在围栏里，首格是散文 | 也不该被算 |
```
"""
# ⚠⚠ 上面那几条强调形状（`**A12**` / `~~**A1**~~` / `**1**` / 反引号）是
#   ⭐ **从真实账本里取来的**，⛔ 不是我编的 —— ⚠ 我第一版只放裸 `A12`/`W5`，
#   于是自证「通过」，而真实语料里**每一条 A 系列行**都被算成了散文首格（**870 条假阳性**）。
#   ⇒ ⭐ **自证样本必须来自真实语料**；⛔ 用自己想到的样本自证 = 只证明了「对我想到的形状有效」。


def _selftest() -> int:
    bad = census(_BAD)
    good = census(_GOOD)
    ok = True
    if not any("macro_data" in f for _, f in bad):
        print("⛔ 已知坏样本【没被捞出】⇒ 本普查器对散文首格失明"); ok = False
    else:
        print(f"✅ 已知坏样本被捞出: {bad}")
    if good:
        print(f"⛔ 已知好样本被误报 {good} ⇒ 会数出一堆假阳性"); ok = False
    else:
        print("✅ 已知好样本零误报（id 首格 / 表头 / 分隔线 / 围栏内 都不算）")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ledger", default=str(LEDGER))
    a = ap.parse_args()
    if a.selftest:
        return _selftest()
    t = pathlib.Path(a.ledger).read_text(encoding="utf-8", errors="replace")
    rows = census(t)

    # ⭐ **按节分组**（`W56` 判据① 逐字要求「按节分组」）—— 节 = 最近一个更靠前的 `## ` 标题。
    #   ⚠ 这一步把「报告表格」与「条目行」分开看：报告表格里首格写「查询」「机制」是**正常的**；
    #     ⚠ 而**条目区**里出现散文首格才是 `W56` 说的那种「隐形行」。
    sec_of: dict[int, str] = {}
    cur = "(文件开头)"
    for i, ln in enumerate(t.splitlines(), 1):
        if ln.startswith("## "):
            cur = ln[3:].strip()[:60]
        sec_of[i] = cur

    print(f"账本: {a.ledger}")
    print(f"首格【非 id 形状】的表行 = {len(rows)} 条  ⚠ 其中大量是**报告表格**（⛔ 非条目行）")
    print()
    by: dict[str, list] = {}
    for i, f in rows:
        by.setdefault(sec_of.get(i, "?"), []).append((i, f))
    for sec, lst in sorted(by.items(), key=lambda kv: -len(kv[1])):
        print(f"== {sec}  ({len(lst)} 条)")
        for i, f in lst[:6]:
            print(f"   :{i:<6} {f}")
        if len(lst) > 6:
            print(f"   … 另 {len(lst)-6} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
