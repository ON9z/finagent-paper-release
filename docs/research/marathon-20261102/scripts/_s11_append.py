# -*- coding: utf-8 -*-
"""把 §11 块追加到 EVAL-VALIDITY-20261102.md（追加前先量，追加后逐字节核尾）。

⛔ 只读审计件 / 冻结件；本脚本只写目标草稿文件。
写入方式：open(..., 'a', encoding='utf-8', newline='') ⇒ 不归一换行。
"""
from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
DOC = REPO / "docs/research/marathon-20261102/EVAL-VALIDITY-20261102.md"
BLK = REPO / "docs/research/marathon-20261102/scripts/_s11_block.md"


def stat_line(p: pathlib.Path) -> str:
    b = p.read_bytes()
    return f"{len(b)} B / {b.count(b'\\n')} 行 / sha256前16 {hashlib.sha256(b).hexdigest()[:16]} / CRLF {b.count(b'\\r\\n')}"


def main() -> int:
    ts = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True, check=True).stdout.strip()
    before = DOC.read_bytes()
    before_line = stat_line(DOC)
    if before.count(b"\r\n") != 0:
        print(f"⛔ 目标件不是 LF-only：{before_line}")
        return 2

    block = BLK.read_text(encoding="utf-8")
    if "\r" in block:
        print("⛔ 块内含 CR")
        return 2
    block = (block
             .replace("{TS}", ts)
             .replace("{SZ}", str(len(before)))
             .replace("{LN}", str(before.count(b"\n")))
             .replace("{SHA16}", hashlib.sha256(before).hexdigest()[:16]))
    bb = block.encode("utf-8")

    with open(DOC, "a", encoding="utf-8", newline="") as f:
        f.write(block)
        f.flush()

    after = DOC.read_bytes()
    ok_tail = after.endswith(bb)
    print(f"追加前 {before_line}")
    print(f"追加后 {stat_line(DOC)}")
    print(f"增量 = {len(after) - len(before)} B / 块 = {len(bb)} B / 差值 = {len(after)-len(before)-len(bb)}")
    print(f"尾部逐字节等于块：{ok_tail}")
    print(f"追加后 CRLF 数 = {after.count(b'\\r\\n')}")
    if not ok_tail:
        print("⛔ 尾部不等于块")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
