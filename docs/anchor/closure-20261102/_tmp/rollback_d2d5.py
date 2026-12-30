# -*- coding: utf-8 -*-
"""D2/D5 五笔账本 append 的【逐笔】回滚（⚠ 默认 dry-run；加 --apply 才写）。

为什么不是「还原整份快照」：快照 `backlog-before-D2D5-20261102-010052.md` 拍下后，
**别人**在同一文件上追加了 `W29`（行 4775，2026-11-02 01:0x）⇒ 整份还原会**静默删掉别人的在飞改动**。
⇒ 回滚只认「本笔追加的那一段文本」，按行锚点 + 逐字字串定位，⛔ 不碰其它行。

用法：
  python -X utf8 rollback_d2d5.py            # dry-run：只报「找到几笔 / 会减多少字节」
  python -X utf8 rollback_d2d5.py --apply    # 真的删
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"

JOBS = [
    ("| **A62** |", "ap_A62.txt"),
    ("| **A56** |", "ap_A56.txt"),
    ("| **A131** |", "ap_A131.txt"),
    ("| 52 |", "ap_52.txt"),
    ("| #202 |", "ap_202.txt"),
    # 第二轮（2026-11-02 01:07）
    ("| 24 |", "ap6_24.txt"),
    ("| 45 |", "ap6_45.txt"),
    ("| **#201** |", "ap6_n201.txt"),
    ("| **W59** |", "ap6_W59.txt"),
    ("| U8 |", "ap6_U8.txt"),
    ("| **W72** |", "ap6_W72.txt"),
]


def main() -> int:
    apply = "--apply" in sys.argv
    lines = LEDGER.read_text(encoding="utf-8").split("\n")
    total = 0
    found = 0
    for anchor, name in JOBS:
        txt = (TMP / name).read_text(encoding="utf-8").strip("\n")
        hits = [i for i, ln in enumerate(lines) if ln.startswith(anchor)]
        if len(hits) != 1:
            print(f"✗ {anchor}: 命中 {len(hits)} 行（要求 1）⇒ 不猜")
            return 2
        i = hits[0]
        needle = " " + txt + " |"
        if lines[i].count(needle) == 1:
            cut = len(needle.encode()) - len(" |".encode())
            new = lines[i].replace(needle, " |", 1)
        else:
            # ⭐ 2026-11-02 01:19 team-lead：本笔之后【又有人往同一格追加】⇒ 本笔的块
            # 不再位于行尾，`… + " |"` 就匹配不上了（实测：账本 52 被我补了 ⑦ 之后，
            # 本脚本报「找不到本笔追加段」）。回退到「块 + 其后仍有文本」的形状：
            # 只删本笔这一段，⛔ 不动后来追加的字。
            needle = " " + txt
            pos = lines[i].find(needle)
            # ⚠ 必须要求块后面**紧跟一个空格**（= 后来者也是按同一入口追加的）。
            #   否则「块被人在中间/尾部塞了一个字符」也会被当成「后面还有追加」而静默删掉一段
            #   —— 2026-11-02 01:19 实测：把块尾改成 `…进程X` 时，不带这条判据会 rc=0 并删掉
            #   前半段，留下一个孤零零的 `X`（负控抓到的就是这个）。
            if pos < 0 or lines[i].count(needle) != 1 or lines[i][pos + len(needle):pos + len(needle) + 1] != " ":
                print(f"✗ {anchor}: 锚点行里找不到本笔追加段（可能已被回滚或被人改写）")
                return 2
            cut = len(needle.encode())
            new = lines[i][:pos] + lines[i][pos + len(needle):]
        found += 1
        total += cut
        lines[i] = new
        print(f"OK {anchor} L{i+1}: 将删除 {cut} 字节")
    print(f"--- 命中 {found}/{len(JOBS)} 笔 · 预计减少 {total} 字节")
    if not apply:
        print("（dry-run：未写盘。加 --apply 才写）")
        return 0
    assert found == len(JOBS)
    LEDGER.open("w", encoding="utf-8", newline="").write("\n".join(lines))
    print("已写盘。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
