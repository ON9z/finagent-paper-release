# -*- coding: utf-8 -*-
r"""S19 · 修回一条记忆文件里被中间层吃掉的 Windows 路径反斜杠（准则 28）

症状：用 bash heredoc + python 写记忆时，`\\t` / `\\a` / `\\_` 在到达 Python 之前已被折成单反斜杠
⇒ 落盘成了 TAB / BEL / `\_`。本脚本按**逐行重建**修回，只改那两行，其余字节不动。

用法：python -X utf8 docs/research/marathon-20261102/scripts/s19_fix_memory_backslashes.py [--check]
返回：0 = 已修 / --check 下已是正确形态；2 = 目标行没找到
"""
from __future__ import annotations

import pathlib
import sys

P = pathlib.Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory" / "work-style-lookup-miss-masquerades-as-false.md"
BS = chr(92)
TAB = chr(9)
BEL = chr(7)

GOOD_CMD = (
    'cmd //c "dir /AL logs' + BS + 'tmp' + BS + '_mc4"                       '
    '# → <JUNCTION> arms_L0_rat [D:' + BS + 'FinAgentData' + BS + '_mc4_archive_20261101'
    + BS + 'arms_L0_rat]'
)


def main() -> int:
    check = "--check" in sys.argv
    text = P.read_text(encoding="utf-8")
    lines = text.split("\n")
    hits = [i for i, l in enumerate(lines) if l.startswith("cmd //c ") and "dir /AL" in l]
    if not hits:
        print("⛔ 没找到目标行")
        return 2
    i = hits[0]
    old = lines[i]
    print(f"第 {i+1} 行")
    print(f"  旧（repr）：{old!r}")
    print(f"  新         ：{GOOD_CMD}")
    if old == GOOD_CMD:
        print("✅ 已是正确形态，无需修改")
        return 0
    bad = [c for c in (TAB, BEL, chr(13)) if c in old]
    print(f"  检测到坏字符：{[(hex(ord(c))) for c in bad]}")
    if check:
        return 0
    lines[i] = GOOD_CMD
    P.write_text("\n".join(lines), encoding="utf-8")
    after = P.read_text(encoding="utf-8")
    ok = GOOD_CMD in after and TAB not in after and BEL not in after
    print(f"✅ 已写回 {P.stat().st_size} B · 复核 {'通过' if ok else '⛔ 失败'}")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
