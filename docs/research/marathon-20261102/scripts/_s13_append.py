# -*- coding: utf-8 -*-
"""把 §13 块追加到 EVAL-VALIDITY-20261102.md（追加前先量，追加后逐字节核尾）。"""
from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

R = pathlib.Path(r"C:/Users/<USER>/finagent")
DOC = R / "docs/research/marathon-20261102/EVAL-VALIDITY-20261102.md"
BLK = R / "docs/research/marathon-20261102/scripts/_s13_block.md"


def stat(b: bytes) -> str:
    return (f"{len(b)} B / {len(b.splitlines())} 行 / "
            f"sha256前16 {hashlib.sha256(b).hexdigest()[:16]} / CRLF {b.count(bytes([13, 10]))}")


def main() -> int:
    ts = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S"], capture_output=True, text=True, check=True).stdout.strip()
    before = DOC.read_bytes()
    block = BLK.read_text(encoding="utf-8").replace("{TS}", ts)
    if "\r" in block:
        print("⛔ 块内含 CR")
        return 2
    if "{TS}" in block:
        print("⛔ {TS} 未被替换")
        return 2
    bb = block.encode("utf-8")
    with open(DOC, "a", encoding="utf-8", newline="") as f:
        f.write(block)
    after = DOC.read_bytes()
    print(f"TS {ts}")
    print(f"追加前 {stat(before)}")
    print(f"追加后 {stat(after)}")
    print(f"增量 {len(after)-len(before)} B / 块 {len(bb)} B / 差 {len(after)-len(before)-len(bb)}")
    print(f"尾部逐字节等于块：{after.endswith(bb)}")
    print(f"追加后 CRLF 数：{after.count(bytes([13, 10]))}")
    return 0 if after.endswith(bb) else 3


if __name__ == "__main__":
    raise SystemExit(main())
