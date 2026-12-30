"""列出全表 `≥5 格` 的行（看 21→22 是什么）—— 2026-09-24。

⚠ 为什么要查：我的判据写「全表 ≥5 格行**不变** = 21」，实测 **22**。
  而 **我这次只改了常量 `OPEN_MARKS`，`_cells` 是纯函数、不读它** ⇒ 结构上不可能由我造成。
   ⇒ 两种可能：(a) 我早先那个「21」的口径与今天不同（**我的旧数不可复跑**）
              (b) 账本文件本身在这期间被动过
   ⇒ 判据必须是**直接量**，⛔ 不是拿两个不同口径的数相减。
"""
import io, sys, hashlib, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import backlog_status as bs  # noqa: E402

raw = bs.BACKLOG.read_bytes()
out = io.StringIO()
P = lambda *a: print(*a, file=out)  # noqa: E731

P(f"账本 = {bs.BACKLOG}")
P(f"大小 = {len(raw)} B   sha256 = {hashlib.sha256(raw).hexdigest()[:16]}")
P(f"mtime = {datetime.datetime.fromtimestamp(bs.BACKLOG.stat().st_mtime)}")
P("")

lines = bs.BACKLOG.read_text(encoding="utf-8", errors="replace").splitlines()
rows = [(i + 1, ln) for i, ln in enumerate(lines) if len(bs._cells(ln)) >= 5]
P(f"≥5 格行 = {len(rows)}")
P("")

def kind(ln):
    c = bs._cells(ln)
    if all(set(x) <= set("-: ") for x in c):
        return "SEP 分隔"
    if c[0] in ("ID", "#", "优先级", "陷阱"):
        return "HDR 表头"
    return "ITEM"

for ln_no, ln in rows:
    c = bs._cells(ln)
    P(f":{ln_no:<5} n={len(c):<3} {kind(ln):<9} | {bs._clean(c[0])[:14]:<14} | "
      f"{bs._clean(c[-1])[:60]}")
    if kind(ln) != "ITEM":
        P(f"       └ 原文: {ln[:150]}")

Path(Path(__file__).resolve().parent / "_dump_ge5_rows.out.txt").write_text(
    out.getvalue(), encoding="utf-8")
print("written")
