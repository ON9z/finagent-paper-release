# -*- coding: utf-8 -*-
"""把「回滚点已不够用」这一条追加进 PROGRESS.md，并把 date 与写入放在同一条命令里。"""
from __future__ import annotations

import pathlib
import subprocess

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
PROG = ROOT / "docs" / "anchor" / "closure-20261102" / "PROGRESS.md"

BLOCK = """
### 回滚点订正（写入时刻 __NOW__）

⚠ 上文写的回滚点 `_tmp/backlog-before-D2D5-20261102-010052.md` **只能用于「整份还原 · 且此后无别人写入」**——
实测：该快照之后 **W29 行（L4775）被别人追加了一段**（D1 回填速度结论：947 只 267 s / 0.282 s/只 / 82.5× / +929 行），
**不是本笔写的**（两条通路核过：① 我的五份 `ap_*.txt` 里没有「补两条」「完整性闸」任一字串；
② L4775 尾部是 W29 的回填内容，且行内没有我 01:01 的戳）。

⇒ ⭐ **真正的回滚点 = 逐笔**：`_tmp/rollback_d2d5.py`（默认 dry-run）。
它按行锚点 + 逐字字串删掉**本笔追加的那一段**，⛔ 不碰任何别的行。
dry-run 实测（__NOW__）：命中 **5/5 笔**，预计减少 **4,221 字节** = 787+820+876+1,152+586，与五笔 delta 逐一对上。
⛔ **不要整份还原快照** —— 那会静默删掉 W29 那一笔别人的在飞改动。
"""


def main() -> int:
    ts = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True)
    assert ts.returncode == 0, ts.stderr
    stamp = ts.stdout.strip()
    block = BLOCK.replace("__NOW__", stamp)
    before = PROG.read_bytes()
    assert b"__NOW__" not in PROG.read_bytes()
    data = block.encode("utf-8")
    with PROG.open("ab") as f:
        f.write(data)
    after = PROG.read_bytes()
    print(f"STAMP {stamp}")
    print(f"before={len(before)} after={len(after)} delta={len(after)-len(before)} block={len(data)}")
    print(f"delta==block: {len(after)-len(before) == len(data)}")
    print(f"CR_in_block: {data.count(bytes([13]))}")
    print(f"placeholder_left: {b'__NOW__' in after}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
