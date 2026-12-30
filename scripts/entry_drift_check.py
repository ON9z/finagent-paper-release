# -*- coding: utf-8 -*-
r"""⭐ 总账「入口」漂移检查器 —— 账本 `A39` 修法 **①**（= 该行自陈的**推荐**方案）。

## 它治的病（`A39` 逐字）

> 「🔴🔴 **总账入口是【文档首版时的快照】—— 文档后来长了，入口没长**
>   （这是用户问「**MiMo 为什么被丢了**」的**机制答案**，不是"我忘了"）」

⭐ 即：一份外部文档**新建时**挂进总账入口表，此后**文档还会长**（新增 X7/X8… · 新的待裁段），
   ⛔ 而**入口那一格不会跟着长** ⇒ ⚠ **后加的内容永远不进总账视野**。

## 它做什么（⚠ 只报，⛔ 不判、⛔ 不改任何文件）

逐行比对同两个数，**并排打印**：
- **声明数** = 入口行【末格】里列出的项（`**X\d+**` / `**K\d+**` 记号；无记号时退回「`·` 分段数」）
- **实际数** = 该文档里【标记词】出现的处数

⇒ ⭐ **`声明数 < 实际数` 的行 = 入口落后于文档**（= `A39` 那个病）⇒ 打上 `⬅ 落后`。

## ⛔⛔ 为什么它【不是】一条「零容忍」闸（⚠ 这是本文件最重要的设计约束）

⚠ 本仓 `A39` 把「入口」定性为**快照**（逐字：「**本节是快照，不是索引**」）⇒
   ⭐ **漂移是【预期】的**，⛔ 不是每次都该红 ⇒ ⚠ 若把它做成「不相等就失败」的闸，
   它会**永远红**，而**永远红的闸 = 没有闸**（本仓已反复吃过这个）。
⇒ ⭐ 所以：**本器只报告**，`rc=2` 表示「**有落后行**」（⚠ ⛔ 不是「检查失败」），
   `rc=3` 才是「**本器自己算不出来**」（⚠ 入口表都没解析到 ⇒ 那 **≠ 通过**）。

## ⚠ 标记词表的出处（⛔ 不另造第二张）

⭐ 并集，两处都写明：
- `backlog_status.OPEN_MARKS`（**直接 import，⛔ 不复制**）
- `A39` 自己在 desc 里点名的 6 个词：**待裁 / 未核 / 待办 / 待评估 / 需用户 / 下一步**
  （⚠ 其中只有 `待办` 落在 `OPEN_MARKS` 里，其余 5 个**不在** ⇒ ⭐ 这正是本仓那条
   「**两张表各缺不同的词 ⇒ 改一处 ≠ 治好一类**」的现场）

⚠ 计数是**子串粗计**（一份文档里出现「待办」二字就算一处，⛔ 不判它是不是真的待办）
  ⇒ ⭐ **它是上界**。本器的用途是「**让落后可见**」，⛔ 不是「给出精确待办数」。
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
# ⚠ `ROOT` 同时被 `_load_bs()` 用来找 `scripts/backlog_status.py` ⇒ ⛔ 测试里**不许** patch 它
#   （patch 了就会连带把 import 路径改掉）。⭐ 需要一个「可注入的文档根」时用**这一个**。
DOCS_ROOT = ROOT

# ⚠ 下界：入口行少于这个数 ⇒ 只可能是解析坏了（⛔ 「没跑」不等于「通过」）。
MIN_ROWS = 3

# A39 desc 自己点名的 6 个词（⚠ 逐字取自它的复算命令那一行）
A39_WORDS = ("待裁", "未核", "待办", "待评估", "需用户", "下一步")

_TOKEN = re.compile(r"\*\*([XK]\d+)\*\*")
_ROW = re.compile(r"^\|\s*`([^`]+\.md)`\s*\|(.*)\|\s*$")


def _load_bs():
    spec = importlib.util.spec_from_file_location("_bs", ROOT / "scripts" / "backlog_status.py")
    m = importlib.util.module_from_spec(spec)
    argv = sys.argv
    sys.argv = ["_bs"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m


def markers() -> tuple:
    """⭐ 并集：`OPEN_MARKS`（import，⛔ 不复制）+ `A39` 点名的 6 词。"""
    return tuple(sorted(set(_load_bs().OPEN_MARKS) | set(A39_WORDS)))


def declared_of(cell: str) -> tuple:
    """返回 `(声明数, 口径)` —— ⚠ `口径` 要打出来，否则读者不知道这个数是怎么来的。"""
    toks = _TOKEN.findall(cell)
    if toks:
        return len(toks), "记号 %s" % "/".join(toks)
    segs = [s for s in cell.split("·") if s.strip()]
    if len(segs) > 1:
        return len(segs), "「·」分段"
    return 0, "无记号（指针行/散文）"


def rows(ledger_text: str) -> list:
    """从账本里挑「入口行」：⭐ 首格是一个 `` `docs/*.md` `` 路径。"""
    out = []
    for i, line in enumerate(ledger_text.split("\n"), 1):
        m = _ROW.match(line.rstrip())
        if not m:
            continue
        path, rest = m.group(1), m.group(2)
        if not path.startswith("docs/"):
            continue
        cells = rest.split("|")
        # ⚠ 2026-09-30 实伤（本器第一次跑就中了）：正则 `(.*)\|\s*$` **已经吃掉了尾竖线**
        #   ⇒ 这里若照抄本仓别处的 `cells[-2]`（那是【含尾竖线】的口径）就会取到**中间格**
        #   ⇒ ⭐ 症状 = 每一行都「声明 0」而**下界断言照样过**（它只数行数，不校格对不对）。
        #   ⭐ 判据：**取格前先问「我这个 split 的口径里，末格是第几个」**。
        last = cells[-1] if cells else ""
        out.append({"line": i, "path": path, "last": last})
    return out


def analyze(ledger_text: str, docs_root: pathlib.Path) -> list:
    ms = markers()
    res = []
    for r in rows(ledger_text):
        doc = docs_root / r["path"]
        if not doc.exists():
            res.append(dict(r, state="doc_missing", declared=None, actual=None, n_marks=0))
            continue
        text = doc.read_text(encoding="utf-8", errors="replace")
        n_marks = sum(text.count(w) for w in ms)
        d, how = declared_of(r["last"])
        if d == 0:
            res.append(dict(r, state="pointer", declared=0, actual=n_marks, n_marks=n_marks, how=how))
        elif d < n_marks:
            res.append(dict(r, state="behind", declared=d, actual=n_marks, n_marks=n_marks, how=how))
        elif d > n_marks:
            res.append(dict(r, state="ahead", declared=d, actual=n_marks, n_marks=n_marks, how=how))
        else:
            res.append(dict(r, state="ok", declared=d, actual=n_marks, n_marks=n_marks, how=how))
    return res


def main() -> int:
    if not LEDGER.exists():
        print("⛔ 读不到账本 %s —— ⚠ 这不是「通过」" % LEDGER)
        return 3
    text = LEDGER.read_text(encoding="utf-8")
    res = analyze(text, DOCS_ROOT)
    print("⭐ 总账入口漂移检查（`A39` 修法①）—— ⚠ **只报**，⛔ 不判、⛔ 不改文件")
    print("   标记词表 = %s（⭐ 并集：OPEN_MARKS ∪ A39 点名的 6 词）" % "·".join(markers()))
    print("   入口行 = %d 行" % len(res))
    if len(res) < MIN_ROWS:
        print("⛔ 只解析出 %d 行（下界 %d）⇒ ⚠ **本器自己坏了**，⛔ 别读成「没有漂移」"
              % (len(res), MIN_ROWS))
        return 3
    behind = 0
    ahead = 0
    for r in res:
        tag = {"behind": "⬅ 落后", "ahead": "⬅ 多列", "ok": "   ",
               "pointer": "⛔指针", "doc_missing": "⛔缺文件"}[r["state"]]
        print("  %s :%-5d 声明 %-3s / 文档标记 %-4s  %s"
              % (tag, r["line"], r["declared"], r["n_marks"], r["path"]))
        # ⭐ 口径也打出来（⚠ 上面那个「取错格」的实伤就是靠这一步才看得见）
        print("        口径：%s" % r.get("how", "—"))
        if r["state"] == "behind":
            behind += 1
        elif r["state"] == "ahead":
            ahead += 1
    print()
    # ⚠⚠ 双向（准则 05）：⭐ 这一条是**审计预登记**的落地约束 —— `AUDIT-S2` 的 D9 逐字
    #   「它自荐的 ① 在**放松**方向会失明（**条目被挂上又关掉时计数仍不变**）⇒ 若将来落地，
    #     该判据须**双向**」。⚠ 我第一版**只做了 `declared < actual` 一个方向** ⇒ ⭐ 正是它预警的盲区。
    print("   ⭐ 落后行（声明 < 文档标记）= %d / %d" % (behind, len(res)))
    print("   ⭐ 多列行（声明 > 文档标记 · ⚠ 条目可能已被关掉）= %d / %d" % (ahead, len(res)))
    print("   ⚠ 口径提醒：文档标记是**子串粗计**（上界）；入口是**快照**（本仓定性）"
          "⇒ ⭐ 「落后」是**预期形状**，本器只让它**可见**，⛔ 不是「不合格」")
    return 2 if (behind or ahead) else 0


if __name__ == "__main__":
    raise SystemExit(main())
