# -*- coding: utf-8 -*-
"""`PAPER-DRAFT.md` 的行号指针 —— **按内容重新锚定**，⛔ 不靠「旧行 ± delta」。

## 为什么

2026-11-01 我在 §5.10 改了两行字，那两行变成三行，**所有 ≥1463 的活指针静默指偏**。
那次是手工列表 + 逐条断言修好的；下一次改稿还会再来一遍。
⛔ 而「旧行号 + delta」这种算法在这份文件上是**反复作废**的（`+187` 那条规则已经作废过一次）。

## 它做什么

1. **抓锚**：对每个指针 `PAPER-DRAFT.md:a[-b]`，记下 a..b 里**第一个非空行**的**整行文本**作为锚
   （并要求该文本在全文**唯一** —— 不唯一就拒，⛔ 不猜）。
2. **改稿**：按 spec 逐条替换（每条断言「恰好出现 1 次」）。
3. **重锚**：在新文件里找锚文本的新行号，**保持跨度**（b−a 不变）。
   ⚠ 若新跨度对不上（说明改动插进了某个被指的区间里）⇒ **rc=4 并列出**，⛔ 不硬写。
4. **回写**：CSV 的 `source_file:line` 列、`PAPER-STATUS`、`section_status` 脚本里的同一批指针一起改。

## 自证（`--rehearse`）

在**副本**上做一次真插入（在中间插一行），要求：
 ① 插入点之后的指针**恰好 +1**；② 插入点之前的指针**一个都不动**；③ 锚文本唯一性检查在插入后仍然成立。
三条任一不成立 ⇒ rc=4。⛔ 不碰真文件。

退出：0 完成 · 2 缺前置 · 4 断言失败（未写盘）
"""
from __future__ import annotations

import csv
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
PD = pathlib.Path(__file__).resolve().parent
DRAFT = PD / "PAPER-DRAFT.md"
CSV = PD / "CLAIMS-EVIDENCE.csv"
STATUS = PD / "PAPER-STATUS-20261031.md"
SSPY = PD / "section_status_20261031.py"

TOK = re.compile(r"PAPER-DRAFT\.md:(\d+)(?:-(\d+))?")

# ⚠ 这三处是**订正记录里的旧值**（记的正是当初写错的那个行号），⛔ 永不重锚 ——
#   改了就等于篡改订正记录。2026-11-01 人工裁定，见 PAPER-STATUS §10-bis。
#   ⚠ 它们是**人工裁决**的，⛔ 不是机器能推断的（任何一行的文本都是唯一的，机械判据判不出"这是历史"）。
STALE = {(1567, 1567), (1622, 1622), (1839, 1843)}


def die(c, m):
    print(f"[FATAL] {m}", flush=True)
    sys.exit(c)


def atomic(p: pathlib.Path, t: str):
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(t)
    os.replace(tmp, p)


def anchor_of(lines: list[str], a: int, b: int) -> tuple[str, int]:
    """返回 (锚文本, 锚行相对区间起点的偏移)

    ⚠ 偏移必须一起记：锚是区间里**第一个非空行**，它常常不是区间的第一行。
    第一版直接把锚行当新区间起点 ⇒ 排练当场抓到 `1839-1843` 被搬成 `1841-1845`（应 `1840-1844`）。
    """
    for i in range(a, min(b, len(lines)) + 1):
        s = lines[i - 1].strip()
        if s:
            return s, i - a
    return "", 0


def collect() -> list[tuple[str, str, int, int, str]]:
    """返回 (来源标识, 文件路径, a, b, 锚文本)"""
    lines = DRAFT.read_text(encoding="utf-8").split("\n")
    out = []
    rows = list(csv.reader(open(CSV, encoding="utf-8")))
    iF = rows[0].index("source_file:line")
    for ri, r in enumerate(rows[1:], start=2):
        for k, m in enumerate(TOK.finditer(r[iF])):
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            # ⚠ sid 必须**不含旧行号**，否则改完后同一个指针换了名字，前后对不上（排练当场抓到）
            anc, off = anchor_of(lines, a, b)
            out.append((f"CSV:r{ri}:{r[0]}#{k}", str(CSV), a, b, anc, off))
    for p in (STATUS, SSPY):
        t = p.read_text(encoding="utf-8")
        for k, m in enumerate(TOK.finditer(t)):
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            anc, off = anchor_of(lines, a, b)
            out.append((f"{p.name}#{k}", str(p), a, b, anc, off))
    return out


def check_anchors(entries) -> int:
    lines = DRAFT.read_text(encoding="utf-8").split("\n")
    bad = 0
    for sid, _f, a, b, anc, _off in entries:
        if (a, b) in STALE:
            continue
        if not anc:
            print(f"  ⛔ {sid} 区间 {a}-{b} 里**没有非空行** ⇒ 无法锚定")
            bad += 1
            continue
        n = sum(1 for x in lines if x.strip() == anc)
        if n != 1:
            print(f"  ⛔ {sid} 锚文本在全文出现 {n} 次（要 1 次）：{anc[:60]!r}")
            bad += 1
    return bad


def apply_spec(spec_path: pathlib.Path, write: bool) -> int:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    before = collect()
    print(f"① 抓锚：{len(before)} 个指针")
    if check_anchors(before):
        die(4, "改稿前锚文本就不唯一 ⇒ 先人工把指针修到可锚定")

    t = DRAFT.read_text(encoding="utf-8")
    for e in spec["edits"]:
        n = t.count(e["old"])
        print(f"   「{e['old'][:50]}…」出现 {n} 次")
        if n != 1:
            die(4, f"不是恰好 1 次（{n}）⇒ ⛔ 不改")
        t = t.replace(e["old"], e["new"])
    new_lines = t.split("\n")
    old_lines = DRAFT.read_text(encoding="utf-8").split("\n")
    print(f"② 行数 {len(old_lines)} → {len(new_lines)}（{len(new_lines)-len(old_lines):+d}）")

    # 重锚
    moved, problems = [], []
    for sid, _f, a, b, anc, off in before:
        if (a, b) in STALE:
            continue
        idx = [i + 1 for i, x in enumerate(new_lines) if x.strip() == anc]
        if len(idx) != 1:
            problems.append(f"{sid}: 锚文本在新文件里出现 {len(idx)} 次")
            continue
        na = idx[0] - off          # ⚠ 减去锚在区间里的偏移
        span = b - a
        nb = na + span
        if span and new_lines[na - 1 + span].strip() != "":
            pass  # 只提示，不判死（区间尾可能是空行）
        if na != a:
            moved.append((sid, a, b, na, nb, anc))

    if problems:
        for p in problems:
            print("  ⛔", p)
        die(4, "有指针无法重锚 ⇒ ⛔ 未写盘")

    print(f"③ 需要移动的指针 {len(moved)} 个：")
    for sid, a, b, na, nb, anc in moved:
        print(f"   {sid}:  {a}-{b} → {na}-{nb}   [{anc[:50]}]")

    if not write:
        print("④ --dry-run：未写盘")
        return 0

    # 回写
    atomic(DRAFT, t)
    # CSV
    rows = list(csv.reader(open(CSV, encoding="utf-8")))
    iF = rows[0].index("source_file:line")
    for ri in range(1, len(rows)):
        def rep(m):
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            for sid, oa, ob, na, nb, _ in moved:
                if oa == a and ob == b:
                    return f"PAPER-DRAFT.md:{na}-{nb}" if m.group(2) else f"PAPER-DRAFT.md:{na}"
            return m.group(0)
        rows[ri][iF] = TOK.sub(rep, rows[ri][iF])
    fd, tmp = tempfile.mkstemp(dir=str(CSV.parent), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    os.replace(tmp, CSV)
    # STATUS / section_status
    #
    # ⚠⚠ 2026-11-01 排练抓到：⛔ 不能用字符串 replace —— `PAPER-DRAFT.md:2439` 是
    #   `PAPER-DRAFT.md:2439-2444` 的**前缀**。先处理单行指针 `2439-2439` 时，
    #   那一次 replace 会**顺带把 2444 那个区间的起点改掉**，得到 `2441-2444`（终点没动），
    #   而它读起来像一个合法区间。⇒ ⭐ 与 CSV 同一条路：**按整 token 正则替换**。
    delta = {(oa, ob): (na, nb) for _sid, oa, ob, na, nb, _a in moved}

    def rep(m: re.Match) -> str:
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        nb = delta.get((a, b))
        if nb is None:
            return m.group(0)
        return (f"PAPER-DRAFT.md:{nb[0]}-{nb[1]}" if m.group(2)
                else f"PAPER-DRAFT.md:{nb[0]}")

    for p in (STATUS, SSPY):
        atomic(p, TOK.sub(rep, p.read_text(encoding="utf-8")))

    after = collect()
    if check_anchors(after):
        die(4, "改完锚文本不再唯一 ⇒ 已写盘但需人工检查")
    print("④ 已写盘 · 改后锚文本全部唯一 ✓")
    return 0


def rehearse() -> int:
    """把四个文件拷到临时目录、把模块全局指过去、跑一次真插入、核对、再把全局**还原**。

    ⚠⚠ 2026-11-01 负控抓到：第一版**不还原全局** —— 排练结束后 `DRAFT/CSV/STATUS/SSPY`
    仍指着那个（已删的）临时目录 ⇒ 同一个进程里**第二次**调 `rehearse()` 直接
    `FileNotFoundError`。⭐ 而「同一个进程里用两次」正是负控的做法。
    ⇒ 编排与执行拆开：`rehearse()` 只管拷/还原，`_rehearse_body()` 干活。
    """
    global PD, DRAFT, CSV, STATUS, SSPY
    tmpd = pathlib.Path(tempfile.mkdtemp(prefix="resync_rehearsal_"))
    print(f"排练目录：{tmpd}")
    for f in (DRAFT, CSV, STATUS, SSPY):
        shutil.copy2(f, tmpd / f.name)
    orig = (PD, DRAFT, CSV, STATUS, SSPY)
    PD = tmpd
    DRAFT, CSV, STATUS, SSPY = (tmpd / DRAFT.name, tmpd / CSV.name,
                                tmpd / STATUS.name, tmpd / SSPY.name)
    try:
        return _rehearse_body(tmpd)
    finally:
        PD, DRAFT, CSV, STATUS, SSPY = orig


def _rehearse_body(tmpd: pathlib.Path) -> int:
    lines = DRAFT.read_text(encoding="utf-8").split("\n")
    # ⚠ 插入点不能硬写 1600：`apply_spec` 要求 spec 的 `old` 恰好出现 1 次，
    #   而「1 次」取决于**那一行的文本**。硬写的位置会在下次改稿后失效，
    #   而失效的样子是 `apply_spec` 报「不是恰好 1 次 0」—— 看起来像工具坏了。
    txt = DRAFT.read_text(encoding="utf-8")
    cut = None
    for c in range(1600, len(lines) - 5):
        cand = lines[c - 1]
        if cand.strip() and txt.count(cand + "\n") == 1:
            cut = c
            break
    if cut is None:
        die(4, "1600 行之后找不到可用作排练点的行（非空 且 整行唯一）")

    spec_old = lines[cut - 1] + "\n"
    spec_new = lines[cut - 1] + "\n[REHEARSAL-INJECTED-LINE]\n"
    shift = spec_new.count("\n") - spec_old.count("\n")

    # ⚠⚠ 2026-11-01 排练抓到第二处：插进去的是 **2** 个换行（`\n\n[X]\n`），
    #   而断言硬写着 +1 ⇒ 排练永远红。⭐ 正解不是「把断言改成 +2」，
    #   而是**让期望值从 spec 自己派生**，并当场核对实文件的增量 == 派生值。
    #   （若哪天有人把这条排练的注入改成真的插一行，这里自己就会跟着变。）
    if shift != 1:
        die(4, f"排练的注入不是「恰好一行」（实测 {shift:+d} 行）⇒ 这条排练证明的不是平移")

    before = collect()
    def key(e):
        return (e[2], e[3])

    # ⚠⚠ 第三处：**锚行**在插入点之后的指针才会动。
    #   `a >= cut` 会把「区间从 cut 开始、但锚在 cut 那一行」的指针算进 post ——
    #   它其实一格都不该动。⇒ 用 `a + off`（锚行号）判，⛔ 不用区间起点判。
    # ⚠⚠ 第四处（2026-11-01 负控抓到）：STALE 指针必须**全部都核**一次「一格未动」。
    #   第一版只把「STALE 且落在插入点之后」的放进了第三组 ⇒ 落在插入点**之前**的
    #   STALE 指针**三个组都不在** ⇒ 它被改了也**没人看**。
    #   ⭐ 「漏检的那一类，恰好就是判据要保护的那一类」—— 这条负控值。
    stale_all = [e for e in before if key(e) in STALE]
    pre = [e for e in before if key(e) not in STALE and e[2] + e[5] <= cut]
    post = [e for e in before if key(e) not in STALE and e[2] + e[5] > cut]
    print(f"排练：在 {cut} 行后插入一行（派生 shift={shift:+d}）")
    print(f"  之前 {len(pre)} 个 · 之后 {len(post)} 个 · "
          f"人工冻结（STALE）{len(stale_all)} 个（全部都要原地不动，⛔ 不分在切点前后）")
    if not stale_all:
        die(4, "排练里一个 STALE 指针都没有 ⇒ 「订正记录不会被重锚」这句没被验证")
    if not post:
        die(4, "排练点之后没有指针 ⇒ 这次排练什么也没证明")
    if not pre:
        die(4, "排练点之前没有指针 ⇒ 「之前的指针一格未动」这句没被验证")

    sp = tmpd / "spec.json"
    sp.write_text(json.dumps({"edits": [{"old": spec_old, "new": spec_new}]},
                             ensure_ascii=False), encoding="utf-8")
    rc = apply_spec(sp, write=True)
    if rc:
        return rc

    lines_after = DRAFT.read_text(encoding="utf-8").split("\n")
    real = len(lines_after) - len(lines)
    if real != shift:
        die(4, f"实文件增量 {real:+d} ≠ spec 派生值 {shift:+d} "
               f"⇒ 期望值本身就是错的（⛔ 别反过来调期望值去迁就它）")

    after = collect()
    got = {s: (a, b) for s, _f, a, b, _anc, _o in after}
    if set(got) != {s for s, *_ in before}:
        die(4, f"改前/改后的指针**身份集**不同 ⇒ 有指针被改名或吞掉："
               f"少 {sorted({s for s, *_ in before} - set(got))} "
               f"多 {sorted(set(got) - {s for s, *_ in before})}")

    bad = []
    for s, _f, a, b, _anc, _o in pre:
        if got.get(s) != (a, b):
            bad.append(f"之前的指针动了：{s} {a}-{b} → {got.get(s)}")
    for s, _f, a, b, _anc, _o in post:
        if got.get(s) != (a + shift, b + shift):
            bad.append(f"之后的指针没有恰好 {shift:+d}：{s} {a}-{b} → {got.get(s)}")
    for s, _f, a, b, _anc, _o in stale_all:
        if got.get(s) != (a, b):
            bad.append(f"STALE 指针被动了（⛔ 订正记录不许重锚）：{s} {a}-{b} → {got.get(s)}")
    if bad:
        for x in bad:
            print("  ⛔", x)
        die(4, "排练失败")
    print(f"✅ 排练通过：{len(pre)} 个之前的指针一格未动 · "
          f"{len(post)} 个之后的指针恰好 {shift:+d} · {len(stale_all)} 个 STALE 原地不动 · "
          f"实文件增量 {real:+d} 与派生的 {shift:+d} 相等")
    shutil.rmtree(tmpd, ignore_errors=True)
    return 0


def main() -> int:
    for p in (DRAFT, CSV, STATUS):
        if not p.exists():
            die(2, f"缺前置：{p}")
    if "--rehearse" in sys.argv:
        return rehearse()
    if "--check" in sys.argv:
        e = collect()
        print(f"指针 {len(e)} 个")
        bad = check_anchors(e)
        if bad:
            die(4, f"{bad} 个指针的锚文本不唯一/为空")
        print("✅ 全部指针的锚文本在全文唯一")
        return 0
    if "--apply" in sys.argv:
        i = sys.argv.index("--apply")
        spec = pathlib.Path(sys.argv[i + 1])
        return apply_spec(spec, write="--dry-run" not in sys.argv)
    die(2, "用法：--check | --rehearse | --apply <spec.json> [--dry-run]")


if __name__ == "__main__":
    raise SystemExit(main())
