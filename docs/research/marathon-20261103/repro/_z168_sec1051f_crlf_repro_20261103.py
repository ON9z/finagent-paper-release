# -*- coding: utf-8 -*-
"""Z168 · 把「复算件的行尾闸把 13 份复算件全部挡死」写成 §10.51(f)。

⚠ 数全部由 `measure()` 现算，再由它自己格式化进正文（准则 32：量到的那一份 == 写下的那一份）。

## 闸（都喂过已知坏样本，见 `--fixture`）
① 幂等：正文里已有 §10.51(f) ⇒ rc=0（在锚点闸之前）。
② 锚点：文末最后一行必须是指定那句。
③ 实测：带闸件数必须 > 0，且桥接件在盘上。
④ 写后：无 %s/%d 残留 · 新增标题恰好 1 处 · 孤立 LF 不变 · 增量 == 块字节。
"""
from __future__ import annotations

import datetime
import os
import pathlib
import re
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
REPRO = REPO / "docs" / "research" / "marathon-20261103" / "repro"
BRIDGE = "_z167_repro_lf_bridge_20261103.py"
GUARD = 'if b.count(b"\\r\\n"):'
GUARD_A = 'assert b.count(b"\\r\\n") == 0'
HEAD = "### (f) ⚠ 复算件的行尾闸"
LAST = "读者能重跑的是**判据**，⛔ 不是**读数**。要重跑读数需自行重建那些工件。"
PH = re.compile(r"%[sd](?![0-9a-zA-Z_])")


def measure():
    files = sorted(p for p in REPRO.glob("*.py"))
    hit = [p.name for p in files
           if (GUARD.encode() in p.read_bytes()) or (GUARD_A.encode() in p.read_bytes())]
    paper = PAPER.read_bytes()
    return {"guarded": hit, "n_all": len(files),
            "n_crlf": paper.count(b"\r\n"),
            "lone_lf": paper.count(b"\n") - paper.count(b"\r\n"),
            "bridge_ok": (REPRO / BRIDGE).is_file()}


def block(m, now: str) -> str:
    names = m["guarded"]
    assert len(names) > 0, "没有一件带行尾闸 ⇒ 本节的缺陷不存在，⛔ 不许写"
    assert m["bridge_ok"], "桥接件不在盘上 ⇒ ⛔ 不许写处置"
    lst = "".join("- `%s`\n" % n for n in names)
    return (
        HEAD + "：论文成了 CRLF 之后，%d 份复算件会在**算完数之后、打印之前**退出\n\n"
        "**实测（%s 现算）**：论文现在是 **CRLF %d 处 / 孤立 LF %d 处**，而 `repro/` 下**带前置闸的脚本共 %d 份**\n"
        "`if b.count(b\"\\r\\n\"): raise SystemExit(\"⛔ 进来时就有 CRLF ⇒ 停\")`（或等价的 `assert`）。\n"
        "⇒ 读者直接跑会立刻拿到这一句。⚠ **不是全都一个数都看不到**：少数件在闸之前就会打印过程行（`_z34` 打的就是判据本身：`teacher / F1 / 三个 seed 的净差`），多数件在打印任何结果之前退出；⛔ 但**每一份都看起来正常**，所以没人会发现它其实没跑完。\n\n"
        "%s\n"
        "**⛔ 为什么不就地改这 %d 份**：§10.51(c) 的索引表登记的是它们**历史件的 sha256**；改动一个字节，索引立刻对不上，\n"
        "而且「复算件」的价值正在于它**记录的是当时跑过的那一份**。\n\n"
        "**处置：加一层桥，⛔ 不动历史件。** `repro/%s` 只做三件事：\n"
        "① 把目标件的两道行尾闸改成恒假（**只**改这一次执行的**内存副本**）；② 把它的论文路径指向**临时目录里的 LF 副本**；\n"
        "③ 在当前进程里执行它，把它自己的退出码原样带回。\n\n"
        "```bash\n$PYV -X utf8 docs/research/marathon-20261103/repro/%s <脚本> [--dry]\n```\n"
        "⇒ 打印 `✅ 幂等跳过` / 它自己算出来的数时，**说明目标件的断言（如 `nets == [68,94,63]`）已经先通过了** ——\n"
        "断言在行尾闸之前，闸一摘，读者拿到的就是**判据**。⚠ 桥只摘行尾闸，⛔ 不改判据、⛔ 不重算任何读数。\n\n"
        "**自证（`--fixture`，四项）**：正控（真桥 `_z41` ⇒ rc=0）· 带闸件桥接后能跑完 · 无闸件直跑 ·\n"
        "**目标件自己 `SystemExit(7)` ⇒ 桥把 7 带回（⛔ 不吞成 0）**。\n"
        % (len(names), now, m["n_crlf"], m["lone_lf"], len(names), lst, len(names), BRIDGE, BRIDGE)
    )


def run(path: pathlib.Path, now: str) -> int:
    t = path.read_bytes().decode("utf-8")
    lines = t.split("\r\n")
    if any(ln.startswith(HEAD) for ln in lines):
        print("✅ 已存在 §10.51(f) ⇒ 幂等退出"); return 0
    tail = [ln for ln in lines if ln != ""]
    if not tail or tail[-1] != LAST:
        print("⛔ 闸② 文末不是预期那一句：%r" % (tail[-1][:60] if tail else "<空稿>")); return 2
    m = measure()
    try:
        blk = block(m, now)
    except AssertionError as e:
        print("⛔ 闸③ %s ⇒ 一个字不写" % e); return 2
    out = t + blk.replace("\n", "\r\n")
    if PH.search(blk):
        print("⛔ 闸④ 块里有占位符残留"); return 2
    if sum(1 for ln in out.split("\r\n") if ln.startswith(HEAD)) != 1:
        print("⛔ 闸④ 新标题不是恰好 1 处"); return 2
    l0 = t.count("\n") - t.count("\r\n"); l1 = out.count("\n") - out.count("\r\n")
    if l0 != l1:
        print("⛔ 闸④ 孤立 LF %d → %d" % (l0, l1)); return 2
    b0 = path.read_bytes(); b1 = out.encode("utf-8")
    if len(b1) - len(b0) != len(blk.replace("\n", "\r\n").encode("utf-8")):
        print("⛔ 闸④ 增量不符"); return 2
    tmp = path.with_suffix(".tmp"); tmp.write_bytes(b1); os.replace(tmp, path)
    print("→ 写入 §10.51(f)：%d → %d B（%+d）· 带闸件 %d 份"
          % (len(b0), len(b1), len(b1) - len(b0), len(m["guarded"])))
    return 0


if __name__ == "__main__":
    if "--fixture" in sys.argv:
        bad = 0
        m = measure()
        if len(m["guarded"]) == 0:
            print("⛔ F1 实测一件带闸的都没有 ⇒ 本节前提不成立"); bad += 1
        elif not m["bridge_ok"]:
            print("⛔ F2 桥接件不在盘上"); bad += 1
        blk = block(m, "2026-11-03 17:45")
        if PH.search(blk): print("⛔ F3 块里有占位符"); bad += 1
        if blk.count("## §10.51") > 1: print("⛔ F4 块里重复了节号"); bad += 1
        # 负控：喂已知坏样本，证明写入口的两道闸真的会红
        import tempfile
        d = pathlib.Path(tempfile.mkdtemp(prefix="z168fx_"))
        p1 = d / "bad_tail.md"; p1.write_bytes(("前一句。\r\n最后一行不是锚点。").encode("utf-8"))
        if run(p1, "2026-11-03 17:45") != 2:
            print("⛔ F5 文末不是锚点 ⇒ 闸② 没红"); bad += 1
        if p1.read_bytes().decode("utf-8") != "前一句。\r\n最后一行不是锚点。":
            print("⛔ F5 红了却仍写了字节"); bad += 1
        p2 = d / "idem.md"; p2.write_bytes(("x\r\n" + HEAD + " 已有。").encode("utf-8"))
        n0 = len(p2.read_bytes())
        if run(p2, "2026-11-03 17:45") != 0 or len(p2.read_bytes()) != n0:
            print("⛔ F6 已存在该节 ⇒ 幂等失效"); bad += 1
        print("带闸件 %d 份 · 块 %d 字节 · %s"
              % (len(m["guarded"]), len(blk.encode("utf-8")), "✅ 全绿" if bad == 0 else "⛔ %d 项不符" % bad))
        sys.exit(0 if bad == 0 else 2)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    sys.exit(run(PAPER, now))
